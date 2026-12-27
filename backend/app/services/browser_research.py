"""
Separate Playwright + Google Chrome Browser Web Research Tool.
Performs live web lookups using headless Google Chrome via Playwright (with DDGS and
Wikipedia REST fallback when offline/sandboxed) whenever an unfamiliar skill, job posting,
or company requires fresh external data before generating resume content.
"""

import asyncio
import json
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Literal, Optional, Type

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field


class BrowserResearchInput(BaseModel):
    query: str = Field(description="Skill, company, or job topic to research on the web.")
    mode: Literal["skill", "job", "company", "url"] = Field(
        default="skill",
        description="Research focus: skill, job, company, or url.",
    )
    role: str = Field(default="", description="Optional target role context.")
    company: str = Field(default="", description="Optional company context.")
    url: Optional[str] = Field(default=None, description="Optional direct URL to inspect in headless Chrome.")


class BrowserWebResearchTool(BaseTool):
    """LangChain BaseTool powered by Playwright + Chrome for live skill, job, and company web research."""

    name: str = "browser_web_research_tool"
    description: str = (
        "Uses a headless Google Chrome browser via Playwright (with DuckDuckGo/Wikipedia fallback) "
        "to research unfamiliar technical skills, frameworks, companies, or job URLs and return "
        "grounded snippets, technical hints, and source references."
    )
    args_schema: Type[BaseModel] = BrowserResearchInput

    @staticmethod
    def _find_chrome_executable() -> Optional[str]:
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            shutil.which("chromium-browser"),
        ]
        for path in candidates:
            if path and os.path.exists(path):
                return path
        return None

    @staticmethod
    def _extract_technical_hints(skill_or_query: str, text: str) -> List[str]:
        """Dynamically extracts technical capability phrases, acronyms, and compounds from live web text."""
        if not text:
            return []
        query_low = (skill_or_query or "").strip().lower()
        noise_words = {
            "the", "this", "that", "with", "what", "how", "when", "where", "which", "your",
            "from", "into", "about", "more", "most", "using", "used", "uses", "also",
            "we", "you", "they", "it", "in", "on", "at", "by", "for", "of", "to", "and",
            "part", "now", "here", "there", "then", "written", "built", "modern",
            "official", "documentation", "docs", "tutorial", "guide", "overview", "learn",
            "getting", "started", "introduction", "home", "page", "free", "open", "source",
            "january", "february", "march", "april", "may", "june", "july", "august",
            "september", "october", "november", "december",
        }
        found: List[str] = []
        seen_low: set = set()

        def _push(term: str) -> None:
            t = re.sub(r"\s+", " ", term).strip(" .,;:()[]{}\"'")
            t_low = t.lower()
            if (
                not t
                or len(t) < 2
                or len(t) > 36
                or t_low == query_low
                or t_low in noise_words
                or t_low in seen_low
            ):
                return
            words = t_low.split()
            if any(w in {"http", "https", "www", "com", "org", "io"} for w in words):
                return
            if words[0] in noise_words or (len(words) > 1 and words[-1] in noise_words):
                return
            seen_low.add(t_low)
            found.append(t)

        # 1. Extract hyphenated technical terms (e.g., server-side rendering, code-splitting, lazy-loading)
        for m in re.findall(r"\b([a-zA-Z0-9]+-[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)?)\b", text):
            if not m.isdigit() and len(m) >= 5:
                _push(m.replace("-", " ").title() if m.islower() else m)
                if len(found) >= 12:
                    break

        # 2. Extract capitalized compound feature/architecture phrases (e.g. Standalone Components, App Router)
        for m in re.findall(r"\b([A-Z][a-zA-Z0-9.+/-]{1,}(?:\s+[A-Z][a-zA-Z0-9.+/-]{1,}){1,2})\b", text):
            _push(m)
            if len(found) >= 14:
                break

        # 3. Extract camel/PascalCase technical identifiers (e.g. RxJS, NgRx, TypeScript, GraphQL, NextJS)
        for m in re.findall(r"\b([A-Z][a-z0-9]+[A-Z][a-zA-Z0-9.+/-]*)\b", text):
            _push(m)
            if len(found) >= 16:
                break

        # 4. Extract standalone technical acronyms/tokens in uppercase (e.g. SSR, RAG, SSE, RPC, JSX, DOM, CI/CD)
        for m in re.findall(r"\b([A-Z]{2,6}(?:/[A-Z]{2,5})?)\b", text):
            _push(m)
            if len(found) >= 18:
                break

        return found[:10]

    @staticmethod
    def _normalize_result_url(raw_url: str) -> str:
        """Unwraps DuckDuckGo redirect links into clean direct HTTPS URLs."""
        url = (raw_url or "").strip()
        if url.startswith("//"):
            url = f"https:{url}"
        if "duckduckgo.com/l/" in url:
            try:
                parsed = urllib.parse.urlparse(url)
                uddg = urllib.parse.parse_qs(parsed.query).get("uddg", [None])[0]
                if uddg:
                    return urllib.parse.unquote(uddg)
            except Exception:
                pass
        return url

    @staticmethod
    def _screen_and_trace_web_output(
        operation: str,
        input_payload: Dict[str, Any],
        raw_payload: Dict[str, Any],
        duration_ms: int,
    ) -> Dict[str, Any]:
        """Screens web output for profanity/explicit content and records exact input/output telemetry."""
        from backend.app.services.content_screening import content_screening_agent
        from backend.app.services.token_observability import token_observability

        target_label = str(
            input_payload.get("company")
            or input_payload.get("query")
            or input_payload.get("url")
            or "Web Lookup"
        )
        screened, safety_report = content_screening_agent.screen_browser_result(
            raw_payload,
            target=target_label,
        )
        trace = token_observability.record_web_trace(
            operation=operation,
            engine=str(screened.get("engine_used") or "offline"),
            input_payload=input_payload,
            output_payload=screened,
            duration_ms=duration_ms,
            content_safety=safety_report,
        )
        screened["web_trace"] = trace
        return screened

    async def _search_via_playwright_chrome(
        self,
        query: str,
        target_url: Optional[str] = None,
        max_results: int = 4,
    ) -> Optional[Dict[str, Any]]:
        """Runs a fast headless Google Chrome lookup via Playwright."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return None

        chrome_path = self._find_chrome_executable()
        try:
            async with async_playwright() as p:
                launch_kwargs: Dict[str, Any] = {
                    "headless": True,
                    "args": ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
                }
                if chrome_path:
                    launch_kwargs["executable_path"] = chrome_path
                else:
                    launch_kwargs["channel"] = "chrome"

                browser = await p.chromium.launch(**launch_kwargs)
                try:
                    context = await browser.new_context(
                        user_agent=(
                            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                        )
                    )
                    page = await context.new_page()
                    page.set_default_timeout(5500)

                    if target_url and re.match(r"^https?://", target_url, re.IGNORECASE):
                        await page.goto(target_url, wait_until="domcontentloaded")
                        data = await page.evaluate(
                            """() => {
                                const title = document.title || '';
                                const metaDesc = document.querySelector('meta[name="description"]')?.getAttribute('content') || '';
                                const text = (document.body?.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 2400);
                                return { title, metaDesc, text };
                            }"""
                        )
                        text = (data.get("text") or "").strip()
                        snippet = (data.get("metaDesc") or text[:400]).strip()
                        if snippet:
                            return {
                                "engine_used": "playwright_chrome",
                                "sources": [{"title": data.get("title") or target_url, "url": target_url, "snippet": snippet}],
                                "summary": text[:900],
                            }
                        return None

                    search_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
                    await page.goto(search_url, wait_until="domcontentloaded")
                    results = await page.evaluate(
                        """(limit) => {
                            const items = [];
                            document.querySelectorAll('.result').forEach((el) => {
                                if (items.length >= limit) return;
                                const a = el.querySelector('a.result__a');
                                const sn = el.querySelector('.result__snippet');
                                const title = a ? a.textContent.trim() : '';
                                const url = a ? (a.getAttribute('href') || '') : '';
                                const snippet = sn ? sn.textContent.trim() : '';
                                if (title && snippet) {
                                    items.push({ title, url, snippet });
                                }
                            });
                            return items;
                        }""",
                        max_results,
                    )
                    if results:
                        for item in results:
                            item["url"] = self._normalize_result_url(item.get("url", ""))
                        summary = " ".join(r["snippet"] for r in results[:3])
                        return {
                            "engine_used": "playwright_chrome",
                            "sources": results,
                            "summary": summary[:1000],
                        }
                finally:
                    await browser.close()
        except Exception:
            return None
        return None

    @staticmethod
    def _search_via_ddgs(query: str, max_results: int = 4) -> Optional[Dict[str, Any]]:
        """Fallback search via DDGS when Chrome browser search is blocked or unavailable."""
        try:
            from ddgs import DDGS

            sources: List[Dict[str, str]] = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    title = (r.get("title") or "").strip()
                    href = (r.get("href") or r.get("url") or "").strip()
                    body = (r.get("body") or "").strip()
                    if title and body:
                        sources.append({"title": title, "url": href, "snippet": body})
            if sources:
                return {
                    "engine_used": "ddgs",
                    "sources": sources,
                    "summary": " ".join(s["snippet"] for s in sources[:3])[:1000],
                }
        except Exception:
            pass
        return None

    @staticmethod
    def _search_wikipedia(topic: str) -> Optional[Dict[str, Any]]:
        """Fast Wikipedia REST API fallback for well-known frameworks or companies."""
        try:
            encoded = urllib.parse.quote(topic.strip().replace(" ", "_"))
            url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded}"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "ResumeArchitectBrowserTool/1.0"},
            )
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                extract = (data.get("extract") or "").strip()
                page_url = (data.get("content_urls", {}).get("desktop", {}).get("page") or url).strip()
                title = (data.get("title") or topic).strip()
                if extract and len(extract) > 35:
                    return {
                        "engine_used": "wikipedia",
                        "sources": [{"title": title, "url": page_url, "snippet": extract[:360]}],
                        "summary": extract[:900],
                    }
        except Exception:
            pass
        return None

    async def research_skill(
        self,
        skill: str,
        role: str = "",
        company: str = "",
        max_timeout: float = 6.5,
    ) -> Dict[str, Any]:
        """Researches an unfamiliar skill using Playwright Chrome -> DDGS -> Wikipedia fallback."""
        clean_skill = re.sub(r"\s+", " ", (skill or "").strip())
        if not clean_skill:
            return {"success": False, "error": "Skill query is required.", "sources": [], "technical_hints": []}

        t0 = time.perf_counter()
        role_ctx = f" {role}" if role else " software engineering"
        query = f"{clean_skill} core features technical architecture capabilities{role_ctx}"
        input_payload = {
            "mode": "skill",
            "query": query,
            "skill": clean_skill,
            "role": role,
            "company": company,
            "url": "",
        }

        result = None
        try:
            result = await asyncio.wait_for(
                self._search_via_playwright_chrome(query),
                timeout=max_timeout,
            )
        except Exception:
            result = None

        if not result:
            result = await asyncio.to_thread(self._search_via_ddgs, query)
        if not result:
            result = await asyncio.to_thread(self._search_wikipedia, clean_skill)

        if not result:
            raw_out = {
                "success": True,
                "query": query,
                "engine_used": "offline",
                "sources": [],
                "summary": "",
                "technical_hints": [],
            }
            return self._screen_and_trace_web_output(
                "skill_research",
                input_payload,
                raw_out,
                int((time.perf_counter() - t0) * 1000),
            )

        summary = result.get("summary", "")
        hints = self._extract_technical_hints(clean_skill, summary)
        raw_out = {
            "success": True,
            "query": query,
            "engine_used": result["engine_used"],
            "sources": result.get("sources", []),
            "summary": summary,
            "technical_hints": hints,
        }
        return self._screen_and_trace_web_output(
            "skill_research",
            input_payload,
            raw_out,
            int((time.perf_counter() - t0) * 1000),
        )

    async def research_job_or_company(
        self,
        query: str = "",
        company: str = "",
        role: str = "",
        url: Optional[str] = None,
        max_timeout: float = 7.0,
    ) -> Dict[str, Any]:
        """Researches a job URL, company tech stack, or role context via Playwright Chrome + search fallbacks."""
        search_query = (query or f"{company} {role} engineering tech stack products").strip()
        if not search_query and not url:
            return {"success": False, "error": "Search query or URL is required.", "sources": []}

        t0 = time.perf_counter()
        input_payload = {
            "mode": "url" if url else ("company" if company else "job"),
            "query": search_query,
            "url": url or "",
            "role": role,
            "company": company,
        }

        result = None
        try:
            result = await asyncio.wait_for(
                self._search_via_playwright_chrome(search_query, target_url=url),
                timeout=max_timeout,
            )
        except Exception:
            result = None

        if not result and search_query:
            result = await asyncio.to_thread(self._search_via_ddgs, search_query)
        if not result and company:
            result = await asyncio.to_thread(self._search_wikipedia, company)

        if not result:
            raw_out = {
                "success": True,
                "query": search_query,
                "engine_used": "offline",
                "sources": [],
                "summary": "",
                "technical_hints": [],
            }
            return self._screen_and_trace_web_output(
                "job_company_research",
                input_payload,
                raw_out,
                int((time.perf_counter() - t0) * 1000),
            )

        summary = result.get("summary", "")
        raw_out = {
            "success": True,
            "query": search_query,
            "engine_used": result["engine_used"],
            "sources": result.get("sources", []),
            "summary": summary,
            "technical_hints": self._extract_technical_hints(company or search_query, summary),
        }
        return self._screen_and_trace_web_output(
            "job_company_research",
            input_payload,
            raw_out,
            int((time.perf_counter() - t0) * 1000),
        )

    def _run(
        self,
        query: str,
        mode: Literal["skill", "job", "company", "url"] = "skill",
        role: str = "",
        company: str = "",
        url: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # Fallback synchronous path if called inside an existing event loop
            t0 = time.perf_counter()
            if mode == "skill":
                res = self._search_via_ddgs(f"{query} software engineering architecture") or self._search_wikipedia(query)
            else:
                res = self._search_via_ddgs(query) or (self._search_wikipedia(company) if company else None)
            if not res:
                raw_out = {"success": True, "query": query, "engine_used": "offline", "sources": [], "summary": "", "technical_hints": []}
            else:
                raw_out = {
                    "success": True,
                    "query": query,
                    "engine_used": res["engine_used"],
                    "sources": res.get("sources", []),
                    "summary": res.get("summary", ""),
                    "technical_hints": self._extract_technical_hints(query, res.get("summary", "")),
                }
            return self._screen_and_trace_web_output(
                f"{mode}_research",
                {"mode": mode, "query": query, "role": role, "company": company, "url": url or ""},
                raw_out,
                int((time.perf_counter() - t0) * 1000),
            )

        if mode == "skill":
            return asyncio.run(self.research_skill(query, role=role, company=company))
        return asyncio.run(self.research_job_or_company(query=query, company=company, role=role, url=url))

    async def _arun(
        self,
        query: str,
        mode: Literal["skill", "job", "company", "url"] = "skill",
        role: str = "",
        company: str = "",
        url: Optional[str] = None,
    ) -> Dict[str, Any]:
        if mode == "skill":
            return await self.research_skill(query, role=role, company=company)
        return await self.research_job_or_company(query=query, company=company, role=role, url=url)


browser_research_tool = BrowserWebResearchTool()
