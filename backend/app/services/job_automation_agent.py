"""
Pluggable AI Job Discovery, UI Navigator & Quick-Apply Preparation Agent.
Identifies page UI elements (search inputs, job listings, login forms, job descriptions)
dynamically using Playwright + active LLM reasoning, enforces strict security & anti-bypass
guardrails, screens all extracted content via ContentScreeningAgent, and prepares full
job specifications for 1-click Tailored Resume Generation.
"""

import asyncio
import json
import os
import re
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.app.models.resume import LLMConfig, ResumeData
from backend.app.services.browser_research import browser_research_tool
from backend.app.services.content_screening import content_screening_agent
from backend.app.services.credential_vault import credential_vault, validate_public_https_url
from backend.app.services.job_sources import (
    DiscoveredJob,
    JobSearchRequirements,
    JobSourcePlugin,
    job_source_registry,
)
from backend.app.services.linkedin_extractor import linkedin_extractor
from backend.app.services.token_observability import token_observability


# Guardrail constants
MAX_SOURCES_PER_SEARCH = 5
MAX_JOBS_PER_SOURCE = 12
NAV_TIMEOUT_MS = 9000


class JobAutomationAgent:
    """Autonomous UI-aware job discovery and extraction agent with strict guardrails."""

    _CHALLENGE_PATTERNS = [
        r"\bcaptcha\b",
        r"\brecaptcha\b",
        r"\bhcaptcha\b",
        r"cloudflare\s+turnstile",
        r"verify\s+you\s+are\s+(?:a\s+)?human",
        r"are\s+you\s+a\s+robot",
        r"security\s+verification",
        r"two[- ]factor\s+authentication",
        r"enter\s+(?:the\s+)?(?:verification|security|one[- ]time)\s+code",
        r"\b2fa\b",
        r"unusual\s+activity\s+detected",
    ]

    _LOGIN_WALL_INDICATORS = [
        "authwall",
        "/login",
        "/signin",
        "/uas/login",
        "checkpoint/lg",
    ]

    @classmethod
    def _detect_challenge(cls, url: str, page_text: str) -> Optional[str]:
        """Never bypasses CAPTCHA, 2FA, or human verification; detects and reports immediately."""
        hay = f"{url or ''} {(page_text or '')[:3500]}".lower()
        for pat in cls._CHALLENGE_PATTERNS:
            if re.search(pat, hay, re.IGNORECASE):
                return (
                    "Security verification (CAPTCHA, 2FA, or human check) detected by automation guardrails. "
                    "Automation stopped automatically — please verify in your browser or use another source."
                )
        return None

    @classmethod
    def _is_login_wall(cls, url: str, ui_snapshot: Dict[str, Any]) -> bool:
        url_low = (url or "").lower()
        if any(ind in url_low for ind in cls._LOGIN_WALL_INDICATORS):
            return True
        inputs = ui_snapshot.get("inputs") or []
        has_pw = any(str(inp.get("type") or "").lower() == "password" for inp in inputs)
        # Only treat as blocking authwall if a password input exists AND no job listings are visible
        cards = ui_snapshot.get("job_cards") or []
        return has_pw and len(cards) == 0

    @staticmethod
    async def _capture_ui_snapshot(page: Any) -> Dict[str, Any]:
        """Extracts a compact structured map of interactive UI elements, job cards, and visible copy."""
        try:
            snapshot = await page.evaluate(
                """() => {
                    const vis = (el) => {
                        if (!el) return false;
                        const st = window.getComputedStyle(el);
                        if (!st || st.display === 'none' || st.visibility === 'hidden') return false;
                        const r = el.getBoundingClientRect();
                        return r.width > 0 && r.height > 0;
                    };
                    const buildSel = (el, idx) => {
                        if (el.id) return '#' + CSS.escape(el.id);
                        const name = el.getAttribute('name');
                        const tag = el.tagName.toLowerCase();
                        if (name) return `${tag}[name="${name.replace(/"/g, '\\"')}"]`;
                        const tp = el.getAttribute('type');
                        if (tp) return `${tag}[type="${tp}"]`;
                        return `${tag}:nth-of-type(${idx + 1})`;
                    };
                    const inputs = Array.from(document.querySelectorAll('input, textarea'))
                        .filter(vis)
                        .slice(0, 14)
                        .map((el, idx) => ({
                            tag: el.tagName.toLowerCase(),
                            type: el.getAttribute('type') || 'text',
                            name: el.getAttribute('name') || '',
                            id: el.id || '',
                            placeholder: el.getAttribute('placeholder') || '',
                            aria_label: el.getAttribute('aria-label') || '',
                            selector: buildSel(el, idx),
                        }));
                    const buttons = Array.from(document.querySelectorAll('button, input[type="submit"], a[role="button"]'))
                        .filter(vis)
                        .slice(0, 14)
                        .map((el, idx) => ({
                            text: (el.innerText || el.getAttribute('value') || el.getAttribute('aria-label') || '').trim().slice(0, 60),
                            type: el.getAttribute('type') || '',
                            selector: buildSel(el, idx),
                        }))
                        .filter(b => b.text);

                    // Job cards & structured job links across common ATS / LinkedIn / custom boards
                    const cardSelectors = [
                        'li.jobs-search-results__list-item',
                        '.base-card',
                        '.job-search-card',
                        'article',
                        '[data-job-id]',
                        'a[href*="/jobs/"]',
                        'a[href*="/job/"]',
                        'a[href*="careers"]',
                        'tr.athing'
                    ];
                    const seenUrls = new Set();
                    const jobCards = [];
                    for (const sel of cardSelectors) {
                        document.querySelectorAll(sel).forEach((el) => {
                            if (jobCards.length >= 25) return;
                            const a = el.tagName.toLowerCase() === 'a'
                                ? el
                                : (el.querySelector('a[href*="/jobs/"], a[href*="/job/"], a[href*="greenhouse"], a[href*="lever"], a[href]') || null);
                            const href = a ? (a.href || a.getAttribute('href') || '') : '';
                            if (!href || !href.startsWith('http') || seenUrls.has(href)) return;
                            const rawText = (el.innerText || a.innerText || '').replace(/\\s+/g, ' ').trim();
                            if (rawText.length < 6) return;
                            const titleEl = el.querySelector('h1, h2, h3, h4, .base-search-card__title, .job-card-list__title') || a;
                            const compEl = el.querySelector('.base-search-card__subtitle, .job-card-container__company-name, [class*="company"]');
                            const locEl = el.querySelector('.job-search-card__location, .job-card-container__metadata-item, [class*="location"]');
                            seenUrls.add(href);
                            jobCards.push({
                                title: (titleEl?.innerText || rawText).replace(/\\s+/g, ' ').trim().slice(0, 120),
                                company: (compEl?.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 80),
                                location: (locEl?.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 80),
                                url: href,
                                snippet: rawText.slice(0, 260),
                                easy_apply: /easy\\s*apply/i.test(rawText),
                            });
                        });
                    }

                    // Structured JSON-LD if available
                    let jsonLdJob = null;
                    document.querySelectorAll('script[type="application/ld+json"]').forEach((sc) => {
                        if (jsonLdJob) return;
                        try {
                            const parsed = JSON.parse(sc.textContent || '');
                            const items = Array.isArray(parsed) ? parsed : [parsed];
                            for (const obj of items) {
                                if (obj && obj['@type'] === 'JobPosting') {
                                    jsonLdJob = {
                                        title: obj.title || '',
                                        company: obj.hiringOrganization?.name || '',
                                        description: obj.description || '',
                                        location: obj.jobLocation?.address?.addressLocality || '',
                                    };
                                    break;
                                }
                            }
                        } catch (_) {}
                    });

                    // Main job description container text
                    const descSelectors = [
                        '.show-more-less-html__markup',
                        '.jobs-description__content',
                        '.jobs-box__html-content',
                        '[class*="job-description"]',
                        '[id*="job-description"]',
                        'main',
                        'article'
                    ];
                    let bestDesc = '';
                    for (const ds of descSelectors) {
                        const node = document.querySelector(ds);
                        if (node) {
                            const txt = (node.innerText || '').replace(/\\n{3,}/g, '\\n\\n').trim();
                            if (txt.length > bestDesc.length) {
                                bestDesc = txt;
                            }
                        }
                    }

                    return {
                        url: window.location.href,
                        title: document.title || '',
                        inputs,
                        buttons,
                        job_cards: jobCards,
                        json_ld: jsonLdJob,
                        main_description: bestDesc.slice(0, 14000),
                        page_text_excerpt: (document.body?.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 3500),
                    };
                }"""
            )
            return snapshot if isinstance(snapshot, dict) else {}
        except Exception:
            return {}

    async def _identify_ui_with_agent(
        self,
        ui_snapshot: Dict[str, Any],
        llm: Any = None,
    ) -> Dict[str, Any]:
        """
        Identifies interactive UI controls (login inputs, search box, submit button) cleanly.
        Uses active LLM when available with deterministic UI-attribute fallback.
        """
        inputs = ui_snapshot.get("inputs") or []
        buttons = ui_snapshot.get("buttons") or []

        # Deterministic UI heuristic mapping
        user_sel = ""
        pw_sel = ""
        search_sel = ""
        loc_sel = ""
        submit_sel = ""

        for inp in inputs:
            meta = f"{inp.get('type', '')} {inp.get('name', '')} {inp.get('id', '')} {inp.get('placeholder', '')} {inp.get('aria_label', '')}".lower()
            sel = inp.get("selector") or ""
            if not sel:
                continue
            if inp.get("type", "").lower() == "password" and not pw_sel:
                pw_sel = sel
            elif any(k in meta for k in ("email", "user", "session_key", "login", "account")) and not user_sel:
                user_sel = sel
            elif any(k in meta for k in ("location", "city", "country", "where")) and not loc_sel:
                loc_sel = sel
            elif any(k in meta for k in ("search", "keyword", "job", "title", "q", "query")) and not search_sel:
                search_sel = sel

        for btn in buttons:
            txt = (btn.get("text") or "").lower()
            sel = btn.get("selector") or ""
            if not sel:
                continue
            if any(k in txt for k in ("sign in", "log in", "login", "submit", "search", "find jobs")) and not submit_sel:
                submit_sel = sel

        plan = {
            "page_kind": "login" if pw_sel and not (ui_snapshot.get("job_cards") or []) else ("listings" if (ui_snapshot.get("job_cards") or []) else "detail"),
            "username_selector": user_sel,
            "password_selector": pw_sel,
            "search_selector": search_sel,
            "location_selector": loc_sel,
            "submit_selector": submit_sel,
            "navigator": "deterministic-ui",
        }

        # Optional AI UI identification pass when complex portal controls need clarification
        if llm is not None and not (plan["username_selector"] and plan["password_selector"]) and inputs:
            try:
                from langchain_core.messages import HumanMessage, SystemMessage

                sys_msg = (
                    "You are a Web UI Element Identifier. Given interactive HTML inputs and buttons from a job portal, "
                    "identify selectors for: page_kind (login|search|listings|detail), username_selector, password_selector, "
                    "search_selector, location_selector, submit_selector.\n"
                    "Return ONLY JSON using exact selector values provided."
                )
                usr_msg = json.dumps({"url": ui_snapshot.get("url"), "inputs": inputs[:10], "buttons": buttons[:10]})
                res = await asyncio.wait_for(
                    llm.ainvoke([SystemMessage(content=sys_msg), HumanMessage(content=usr_msg)]),
                    timeout=6.0,
                )
                raw = (res.content if hasattr(res, "content") else str(res)).strip()
                m = re.search(r"\{.*\}", raw, re.DOTALL)
                if m:
                    parsed = json.loads(m.group(0))
                    for k in ("username_selector", "password_selector", "search_selector", "location_selector", "submit_selector", "page_kind"):
                        if isinstance(parsed.get(k), str) and parsed[k].strip():
                            plan[k] = parsed[k].strip()
                    model_name = str(getattr(llm, "model_name", getattr(llm, "model", "llm")))
                    plan["navigator"] = f"ui-agent ({model_name})"
            except Exception:
                pass

        return plan

    @staticmethod
    def _launch_playwright_kwargs() -> Dict[str, Any]:
        chrome_path = browser_research_tool._find_chrome_executable()
        kwargs: Dict[str, Any] = {
            "headless": True,
            "args": ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
        }
        if chrome_path:
            kwargs["executable_path"] = chrome_path
        else:
            kwargs["channel"] = "chrome"
        return kwargs

    async def _navigate_source_with_playwright(
        self,
        plugin: JobSourcePlugin,
        req: JobSearchRequirements,
        supplied_creds: Optional[Tuple[str, str]] = None,
        save_credentials: bool = False,
        llm: Any = None,
    ) -> Dict[str, Any]:
        """
        Navigates a pluggable job portal with Playwright Chrome:
        - Identifies search UI / listings / login wall dynamically
        - Uses stored or supplied credentials cleanly with zero leak
        - Pauses cleanly for credentials or CAPTCHA/2FA challenges (never bypasses)
        """
        target_urls: List[str]
        if plugin.source_id == "custom_portal" and req.target_url.strip():
            target_urls = [req.target_url.strip()]
        elif hasattr(plugin, "build_search_urls"):
            target_urls = list(plugin.build_search_urls(req))
        else:
            target_urls = [plugin.build_search_url(req)]

        target_url = target_urls[0]
        ok_url, url_msg = validate_public_https_url(target_url)
        if not ok_url:
            return {"status": "blocked", "error": url_msg, "jobs": [], "ui_steps": [f"SSRF guardrail blocked URL: {url_msg}"]}

        ui_steps: List[str] = [f"Navigating to {plugin.display_name} ({target_url})"]
        t0 = time.perf_counter()

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return {"status": "unavailable", "error": "Playwright runtime is not installed.", "jobs": [], "ui_steps": ui_steps}

        session_path = credential_vault.get_session_state_path(plugin.source_id)
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(**self._launch_playwright_kwargs())
                try:
                    ctx_kwargs: Dict[str, Any] = {
                        "user_agent": (
                            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                        )
                    }
                    if session_path.is_file():
                        ctx_kwargs["storage_state"] = str(session_path)
                    context = await browser.new_context(**ctx_kwargs)
                    page = await context.new_page()
                    page.set_default_timeout(NAV_TIMEOUT_MS)

                    await page.goto(target_url, wait_until="domcontentloaded")
                    await asyncio.sleep(0.8)

                    snap = await self._capture_ui_snapshot(page)
                    challenge = self._detect_challenge(snap.get("url", target_url), snap.get("page_text_excerpt", ""))
                    if challenge:
                        ui_steps.append("Guardrail triggered: security verification / CAPTCHA detected; halted cleanly.")
                        return {
                            "status": "challenge_detected",
                            "challenge_message": challenge,
                            "jobs": [],
                            "ui_steps": ui_steps,
                        }

                    ui_plan = await self._identify_ui_with_agent(snap, llm=llm)
                    ui_steps.append(f"UI Navigator ({ui_plan['navigator']}) classified page as '{ui_plan['page_kind']}'.")

                    # Handle authentication gate if required
                    if self._is_login_wall(snap.get("url", ""), snap):
                        creds = supplied_creds or credential_vault.get_credentials(plugin.source_id)
                        if not creds:
                            ui_steps.append(f"Paused at login wall on {plugin.display_name}: waiting for user credentials.")
                            return {
                                "status": "needs_credentials",
                                "auth_source": plugin.source_id,
                                "auth_source_name": plugin.display_name,
                                "auth_message": (
                                    f"{plugin.display_name} requires sign-in to browse or extract listings. "
                                    "Enter your username and password below (optionally save them in the encrypted vault)."
                                ),
                                "jobs": [],
                                "ui_steps": ui_steps,
                            }

                        if not (ui_plan.get("username_selector") and ui_plan.get("password_selector")):
                            return {
                                "status": "auth_ui_unrecognized",
                                "error": f"Login wall detected on {plugin.display_name}, but form selectors could not be verified safely.",
                                "jobs": [],
                                "ui_steps": ui_steps,
                            }

                        username, password = creds
                        ui_steps.append(f"Entering credentials on {plugin.display_name} (scrubbed from telemetry).")
                        await page.fill(ui_plan["username_selector"], username)
                        await page.fill(ui_plan["password_selector"], password)
                        if ui_plan.get("submit_selector"):
                            await page.click(ui_plan["submit_selector"])
                        else:
                            await page.keyboard.press("Enter")

                        try:
                            await page.wait_for_load_state("domcontentloaded", timeout=7000)
                        except Exception:
                            pass
                        await asyncio.sleep(1.2)

                        snap_after = await self._capture_ui_snapshot(page)
                        challenge_after = self._detect_challenge(
                            snap_after.get("url", ""), snap_after.get("page_text_excerpt", "")
                        )
                        if challenge_after:
                            ui_steps.append("Guardrail triggered after sign-in: CAPTCHA / 2FA challenge required.")
                            return {
                                "status": "challenge_detected",
                                "challenge_message": challenge_after,
                                "jobs": [],
                                "ui_steps": ui_steps,
                            }

                        if self._is_login_wall(snap_after.get("url", ""), snap_after):
                            ui_steps.append("Authentication did not complete; sign-in form still present.")
                            return {
                                "status": "auth_failed",
                                "error": f"Sign-in to {plugin.display_name} failed or requires manual verification. Credentials were not auto-persisted.",
                                "jobs": [],
                                "ui_steps": ui_steps,
                            }

                        # Persist encrypted credentials ONLY when user opted in AND sign-in succeeded!
                        if supplied_creds and save_credentials:
                            credential_vault.save_credentials(
                                plugin.source_id, username, password, consent_to_save=True
                            )
                        try:
                            await context.storage_state(path=str(session_path))
                            os.chmod(session_path, 0o600)
                        except Exception:
                            pass

                        # Navigate to target search URL now that session cookie is active
                        await page.goto(target_url, wait_until="domcontentloaded")
                        await asyncio.sleep(1.0)
                        snap = await self._capture_ui_snapshot(page)
                        ui_plan = await self._identify_ui_with_agent(snap, llm=llm)

                    # Interactive search box submission if target site is a landing career page without template params
                    if (
                        not (snap.get("job_cards") or [])
                        and ui_plan.get("search_selector")
                        and (req.role or req.keywords)
                    ):
                        q_val = " ".join(p for p in [req.role, req.keywords] if p).strip()
                        ui_steps.append(f"Using identified search input ({ui_plan['search_selector']}) for '{q_val}'.")
                        await page.fill(ui_plan["search_selector"], q_val)
                        if ui_plan.get("location_selector") and req.location.strip():
                            await page.fill(ui_plan["location_selector"], req.location.strip())
                        await page.keyboard.press("Enter")
                        await asyncio.sleep(1.5)
                        snap = await self._capture_ui_snapshot(page)

                    raw_cards = list(snap.get("job_cards") or [])
                    # When comma-separated locations were queried, also collect cards across extra locations cleanly
                    for extra_url in target_urls[1:]:
                        if len(raw_cards) >= req.max_per_source * 2:
                            break
                        ok_ex, _ = validate_public_https_url(extra_url)
                        if not ok_ex:
                            continue
                        try:
                            ui_steps.append(f"Scanning additional location URL ({extra_url})")
                            await page.goto(extra_url, wait_until="domcontentloaded")
                            await asyncio.sleep(0.6)
                            extra_snap = await self._capture_ui_snapshot(page)
                            seen_u = {str(c.get("url") or "") for c in raw_cards}
                            for ec in (extra_snap.get("job_cards") or []):
                                if str(ec.get("url") or "") not in seen_u:
                                    raw_cards.append(ec)
                                    seen_u.add(str(ec.get("url") or ""))
                        except Exception:
                            pass

                    discovered: List[DiscoveredJob] = []
                    for idx, card in enumerate(raw_cards[: req.max_per_source * 2]):
                        c_url = str(card.get("url") or "").strip()
                        ok_c, _ = validate_public_https_url(c_url)
                        if not ok_c:
                            continue
                        discovered.append(
                            DiscoveredJob(
                                id=f"{plugin.source_id}_{idx}_{abs(hash(c_url)) % 100000}",
                                source_id=plugin.source_id,
                                source_name=plugin.display_name,
                                title=str(card.get("title") or "Software Role").strip(),
                                company=str(card.get("company") or plugin.display_name).strip(),
                                location=str(card.get("location") or req.location or ("Remote" if req.remote_only else "")).strip(),
                                url=c_url,
                                description="",
                                snippet=str(card.get("snippet") or "")[:260],
                                easy_apply=bool(card.get("easy_apply", False)),
                                remote="remote" in (str(card.get("location") or "") + " " + str(card.get("snippet") or "")).lower(),
                                needs_full_extraction=True,
                            )
                        )

                    ui_steps.append(f"Extracted {len(discovered)} listing(s) from {plugin.display_name}.")
                    return {
                        "status": "ok",
                        "jobs": discovered,
                        "ui_steps": ui_steps,
                        "duration_ms": int((time.perf_counter() - t0) * 1000),
                    }
                finally:
                    await browser.close()
        except Exception as err:
            return {
                "status": "error",
                "error": f"Browser navigation failed for {plugin.display_name}: {str(err)[:180]}",
                "jobs": [],
                "ui_steps": ui_steps,
            }

    @staticmethod
    def _score_and_filter_jobs(
        jobs: List[DiscoveredJob],
        base_resume: ResumeData,
        req: JobSearchRequirements,
    ) -> List[DiscoveredJob]:
        """Filters listings by user requirements and ranks by match against Candidate Source of Truth."""
        from backend.app.services.generator_chain import generator_chain

        # Precompute normalized base skills for quick, authentic match scoring
        base_skills = {
            s.strip().lower()
            for s_list in (base_resume.skills or {}).values()
            for s in (s_list or [])
            if s and len(s.strip()) >= 2
        }
        for exp in (base_resume.experience or []):
            for t in (exp.technologies or []):
                if t and len(t.strip()) >= 2:
                    base_skills.add(t.strip().lower())

        query_terms = [
            w.lower()
            for w in re.split(r"[\s,;]+", f"{req.role} {req.keywords}")
            if len(w) >= 2
        ]
        role_tokens = [
            w.lower()
            for w in re.split(r"[\s,;/\-]+", req.role or "")
            if len(w) >= 3 and w.lower() not in {"senior", "lead", "staff", "junior", "principal", "the", "and"}
        ]
        loc_tokens = [l.strip().lower() for l in re.split(r"[,;|]+", req.location or "") if l.strip()]

        filtered: List[DiscoveredJob] = []
        for job in jobs:
            loc_low = (job.location or "").lower()
            title_low = (job.title or "").lower()
            tags_low = " ".join(job.tags or []).lower()
            hay = " ".join([
                job.title or "",
                job.company or "",
                job.location or "",
                job.snippet or "",
                job.description or "",
                " ".join(job.tags or []),
            ]).lower()

            if req.remote_only and not (job.remote or "remote" in loc_low or "remote" in hay or "anywhere" in loc_low):
                continue

            if loc_tokens and not (
                any(re.search(rf"\b{re.escape(lt)}\b", f"{loc_low} {hay}") for lt in loc_tokens)
                or "remote" in loc_low
                or "worldwide" in loc_low
                or "anywhere" in loc_low
            ):
                continue

            # Extract JD keywords dynamically when full text exists, else compare tags + query + snippet
            text_for_audit = f"{job.title}\n{job.description or job.snippet}\n{' '.join(job.tags)}"
            jd_kws, _, _, _ = generator_chain._extract_job_keywords(text_for_audit)
            if jd_kws:
                audit = generator_chain._perform_competency_audit(base_resume, jd_kws, job.title or req.role or "Engineer")
                score = int(audit.match_score)
                direct = list(audit.direct_matches[:8])
                missing = list(audit.unmatched_skills[:6])
            else:
                direct = [s for s in sorted(base_skills) if re.search(rf"\b{re.escape(s)}\b", hay)][:6]
                term_hits = sum(1 for t in query_terms if re.search(rf"\b{re.escape(t)}\b", hay))
                base_ratio = (term_hits / max(1, len(query_terms))) * 55 if query_terms else 45
                skill_bonus = min(40, len(direct) * 10)
                score = min(96, int(round(base_ratio + skill_bonus)))
                missing = []

            # Dynamic domain relevance check: if neither role keywords nor required stack appear in title/tags,
            # prevent incidental prose overlaps (e.g. 'git'/'html' in unrelated jobs) from scoring high.
            title_or_tags_match_role = bool(role_tokens) and any(
                re.search(rf"\b{re.escape(rt)}\b", f"{title_low} {tags_low}") for rt in role_tokens
            )
            title_or_tags_match_stack = any(
                re.search(rf"\b{re.escape(t)}\b", f"{title_low} {tags_low}") for t in query_terms if len(t) >= 3
            )
            if role_tokens and not title_or_tags_match_role and not title_or_tags_match_stack:
                score = min(score, 24)

            job.match_score = score
            job.direct_matches = direct
            job.missing_skills = missing

            if score >= max(0, int(req.min_match_score)):
                filtered.append(job)

        filtered.sort(key=lambda j: (j.match_score, 1 if j.easy_apply else 0), reverse=True)
        return filtered

    async def search_and_filter_jobs(
        self,
        requirements: Dict[str, Any],
        source_ids: Optional[List[str]] = None,
        credentials_input: Optional[Dict[str, Any]] = None,
        base_resume: Optional[ResumeData] = None,
        config: Optional[LLMConfig] = None,
    ) -> Dict[str, Any]:
        """
        Pluggable multi-source job search + AI UI navigation + requirement filtering + content safety screening.
        Pauses cleanly for credentials or security challenges when required.
        """
        from backend.app.services.generator_chain import generator_chain
        from backend.app.services.resume_store import resume_store

        t0 = time.perf_counter()
        req = JobSearchRequirements(
            keywords=str(requirements.get("keywords") or "").strip(),
            role=str(requirements.get("role") or "").strip(),
            location=str(requirements.get("location") or "").strip(),
            remote_only=bool(requirements.get("remote_only", False)),
            experience_level=str(requirements.get("experience_level") or "").strip(),
            min_match_score=int(requirements.get("min_match_score") or 0),
            max_per_source=min(MAX_JOBS_PER_SOURCE, max(1, int(requirements.get("max_per_source") or 8))),
            target_url=str(requirements.get("target_url") or "").strip(),
        )
        base = base_resume or resume_store.get_base_resume()
        llm = generator_chain._get_llm(config) if config else generator_chain._get_llm(LLMConfig(provider="auto"))

        selected_ids = [s.strip().lower() for s in (source_ids or ["remotive", "arbeitnow", "linkedin"]) if s and s.strip()]
        selected_ids = selected_ids[:MAX_SOURCES_PER_SEARCH]

        supplied_creds: Optional[Tuple[str, str]] = None
        cred_source_target = ""
        save_creds = False
        if isinstance(credentials_input, dict) and credentials_input.get("username") and credentials_input.get("password"):
            cred_source_target = str(credentials_input.get("source_id") or "").strip().lower()
            supplied_creds = (str(credentials_input["username"]).strip(), str(credentials_input["password"]))
            save_creds = bool(credentials_input.get("save_credentials", False))

        all_discovered: List[DiscoveredJob] = []
        source_reports: List[Dict[str, Any]] = []
        auth_prompt: Optional[Dict[str, Any]] = None
        challenge_alert: Optional[Dict[str, Any]] = None

        for sid in selected_ids:
            plugin = job_source_registry.get(sid)
            if not plugin:
                source_reports.append({"source_id": sid, "status": "unknown_source", "count": 0})
                continue

            # Try fast public API adapter first when available; fallback to Playwright UI Navigator for UI-based sites
            api_jobs = await plugin.fetch_jobs_fast_api(req)
            if api_jobs is not None:
                all_discovered.extend(api_jobs)
                source_reports.append({
                    "source_id": sid,
                    "display_name": plugin.display_name,
                    "status": "ok",
                    "count": len(api_jobs),
                    "ui_steps": [f"Fetched {len(api_jobs)} public job listings via {plugin.display_name} API."],
                })
                continue

            use_creds = supplied_creds if (supplied_creds and (not cred_source_target or cred_source_target == sid)) else None
            nav_res = await self._navigate_source_with_playwright(
                plugin,
                req,
                supplied_creds=use_creds,
                save_credentials=save_creds,
                llm=llm,
            )
            status = nav_res.get("status", "error")
            if status == "ok":
                jobs_found = nav_res.get("jobs") or []
                all_discovered.extend(jobs_found)
                source_reports.append({
                    "source_id": sid,
                    "display_name": plugin.display_name,
                    "status": "ok",
                    "count": len(jobs_found),
                    "ui_steps": nav_res.get("ui_steps", []),
                })
            elif status == "needs_credentials":
                auth_prompt = {
                    "needs_credentials": True,
                    "source_id": nav_res.get("auth_source", sid),
                    "source_name": nav_res.get("auth_source_name", plugin.display_name),
                    "message": nav_res.get("auth_message", f"Sign in required for {plugin.display_name}."),
                }
                source_reports.append({
                    "source_id": sid,
                    "display_name": plugin.display_name,
                    "status": "needs_credentials",
                    "count": 0,
                    "ui_steps": nav_res.get("ui_steps", []),
                })
            elif status == "challenge_detected":
                challenge_alert = {
                    "challenge_detected": True,
                    "source_id": sid,
                    "source_name": plugin.display_name,
                    "message": nav_res.get("challenge_message", "Verification challenge detected."),
                }
                source_reports.append({
                    "source_id": sid,
                    "display_name": plugin.display_name,
                    "status": "challenge_detected",
                    "count": 0,
                    "ui_steps": nav_res.get("ui_steps", []),
                })
            else:
                source_reports.append({
                    "source_id": sid,
                    "display_name": plugin.display_name,
                    "status": status,
                    "error": nav_res.get("error", ""),
                    "count": 0,
                    "ui_steps": nav_res.get("ui_steps", []),
                })

        filtered_jobs = self._score_and_filter_jobs(all_discovered, base, req)
        raw_job_dicts = [j.to_dict() for j in filtered_jobs]

        # Mandatory Profanity & Explicit Content Screening on all job listings
        screened_jobs, safety_report = await content_screening_agent.screen_payload(
            raw_job_dicts,
            operation="job_discovery_results",
            target=f"{req.role or req.keywords or 'Job Search'} ({', '.join(selected_ids)})",
            llm=llm,
        )

        # Record clean Web I/O trace (never logs passwords)
        token_observability.record_web_trace(
            operation="job_company_research",
            engine="job_automation_agent",
            input_payload={
                "mode": "job_discovery",
                "query": f"{req.role} {req.keywords}".strip(),
                "role": req.role,
                "company": ", ".join(selected_ids),
                "url": req.target_url,
            },
            output_payload={
                "sources": [
                    {"title": f"{j.get('title')} — {j.get('company')}", "url": j.get("url", ""), "snippet": j.get("snippet", "")}
                    for j in screened_jobs[:5]
                ],
                "technical_hints": [m for j in screened_jobs[:3] for m in (j.get("direct_matches") or [])][:10],
                "summary": f"Discovered {len(all_discovered)} job(s), kept {len(screened_jobs)} filtered match(es).",
            },
            duration_ms=int((time.perf_counter() - t0) * 1000),
            content_safety=safety_report,
        )

        return {
            "success": True,
            "total_discovered": len(all_discovered),
            "filtered_count": len(screened_jobs),
            "jobs": screened_jobs,
            "source_reports": source_reports,
            "needs_credentials": auth_prompt is not None,
            "auth_prompt": auth_prompt,
            "challenge_detected": challenge_alert is not None,
            "challenge_alert": challenge_alert,
            "content_safety": safety_report,
        }

    async def extract_full_job_content(
        self,
        url: str,
        source_id: str = "",
        title_hint: str = "",
        company_hint: str = "",
        location_hint: str = "",
        existing_description: str = "",
        credentials_input: Optional[Dict[str, Any]] = None,
        config: Optional[LLMConfig] = None,
    ) -> Dict[str, Any]:
        """
        Extracts full job description content from a selected job posting URL (using LinkedInExtractor
        or Playwright Chrome + session/credentials if needed) and prepares it for Tailored Resume generation.
        """
        from backend.app.services.generator_chain import generator_chain
        from backend.app.services.resume_store import resume_store

        t0 = time.perf_counter()
        clean_desc = (existing_description or "").strip()
        extracted_title = title_hint.strip()
        extracted_company = company_hint.strip()
        extracted_loc = location_hint.strip()
        ui_steps: List[str] = []

        # Fast path when full description was already fetched cleanly from structured source API
        if len(clean_desc) >= 260:
            ui_steps.append("Using verified complete job specification from pluggable source.")
        else:
            ok_url, url_msg = validate_public_https_url(url)
            if not ok_url:
                return {"success": False, "error": url_msg}

            # Try fast public LinkedIn JSON-LD parser first if URL is LinkedIn
            if "linkedin.com" in url.lower():
                li_res = await asyncio.to_thread(linkedin_extractor.extract_from_url, url)
                if li_res.get("success") and len(li_res.get("job_description") or "") >= 180:
                    clean_desc = str(li_res.get("job_description") or "").strip()
                    extracted_title = extracted_title or str(li_res.get("title") or "").strip()
                    extracted_company = extracted_company or str(li_res.get("company") or "").strip()
                    extracted_loc = extracted_loc or str(li_res.get("location") or "").strip()
                    ui_steps.append("Extracted full LinkedIn JD via structured public view.")

            # If still missing or incomplete, navigate with Playwright UI Agent
            if len(clean_desc) < 180:
                try:
                    from playwright.async_api import async_playwright

                    sid = source_id or ("linkedin" if "linkedin.com" in url.lower() else "custom_portal")
                    session_path = credential_vault.get_session_state_path(sid)
                    supplied_creds: Optional[Tuple[str, str]] = None
                    save_creds = False
                    if isinstance(credentials_input, dict) and credentials_input.get("username") and credentials_input.get("password"):
                        supplied_creds = (str(credentials_input["username"]).strip(), str(credentials_input["password"]))
                        save_creds = bool(credentials_input.get("save_credentials", False))

                    async with async_playwright() as p:
                        browser = await p.chromium.launch(**self._launch_playwright_kwargs())
                        try:
                            ctx_kwargs: Dict[str, Any] = {}
                            if session_path.is_file():
                                ctx_kwargs["storage_state"] = str(session_path)
                            context = await browser.new_context(**ctx_kwargs)
                            page = await context.new_page()
                            page.set_default_timeout(NAV_TIMEOUT_MS)

                            await page.goto(url, wait_until="domcontentloaded")
                            await asyncio.sleep(1.0)
                            snap = await self._capture_ui_snapshot(page)

                            challenge = self._detect_challenge(snap.get("url", url), snap.get("page_text_excerpt", ""))
                            if challenge:
                                return {
                                    "success": False,
                                    "challenge_detected": True,
                                    "error": challenge,
                                    "ui_steps": ui_steps + ["Halted cleanly on security challenge."],
                                }

                            llm = generator_chain._get_llm(config) if config else generator_chain._get_llm(LLMConfig(provider="auto"))
                            if self._is_login_wall(snap.get("url", ""), snap):
                                creds = supplied_creds or credential_vault.get_credentials(sid)
                                if not creds:
                                    return {
                                        "success": False,
                                        "needs_credentials": True,
                                        "auth_source": sid,
                                        "error": f"Authentication required to read full posting on {sid}. Please provide credentials.",
                                        "ui_steps": ui_steps + ["Paused at login wall: requesting credentials."],
                                    }
                                ui_plan = await self._identify_ui_with_agent(snap, llm=llm)
                                if ui_plan.get("username_selector") and ui_plan.get("password_selector"):
                                    await page.fill(ui_plan["username_selector"], creds[0])
                                    await page.fill(ui_plan["password_selector"], creds[1])
                                    await page.keyboard.press("Enter")
                                    await asyncio.sleep(1.4)
                                    snap_post = await self._capture_ui_snapshot(page)
                                    ch2 = self._detect_challenge(snap_post.get("url", ""), snap_post.get("page_text_excerpt", ""))
                                    if ch2:
                                        return {"success": False, "challenge_detected": True, "error": ch2}
                                    if self._is_login_wall(snap_post.get("url", ""), snap_post):
                                        return {"success": False, "auth_failed": True, "error": "Sign-in failed for job detail extraction."}
                                    if supplied_creds and save_creds:
                                        credential_vault.save_credentials(sid, creds[0], creds[1], consent_to_save=True)
                                    try:
                                        await context.storage_state(path=str(session_path))
                                        os.chmod(session_path, 0o600)
                                    except Exception:
                                        pass
                                    await page.goto(url, wait_until="domcontentloaded")
                                    await asyncio.sleep(1.0)
                                    snap = await self._capture_ui_snapshot(page)

                            jld = snap.get("json_ld") or {}
                            if jld.get("description"):
                                raw_jld = re.sub(r"<[^>]+>", "\n", str(jld["description"]))
                                clean_desc = re.sub(r"\n{3,}", "\n\n", raw_jld).strip()
                                extracted_title = extracted_title or str(jld.get("title") or "").strip()
                                extracted_company = extracted_company or str(jld.get("company") or "").strip()
                                extracted_loc = extracted_loc or str(jld.get("location") or "").strip()
                            elif snap.get("main_description"):
                                clean_desc = str(snap["main_description"]).strip()
                                extracted_title = extracted_title or str(snap.get("title") or "").split("|")[0].strip()
                            ui_steps.append("Navigated job page via Playwright UI Agent and extracted full description.")
                        finally:
                            await browser.close()
                except Exception as err:
                    if not clean_desc:
                        return {"success": False, "error": f"Failed to extract full job details: {str(err)[:180]}"}

        if not clean_desc:
            return {"success": False, "error": "Could not extract job description text from this URL."}

        # Screen extracted JD text through Profanity & Explicit Content Screening Agent
        llm = generator_chain._get_llm(config) if config else None
        screened_payload, safety_report = await content_screening_agent.screen_payload(
            {
                "title": extracted_title,
                "company": extracted_company,
                "location": extracted_loc,
                "job_description": clean_desc,
            },
            operation="job_full_extract",
            target=f"{extracted_company or 'Job'} — {extracted_title or url[:40]}",
            llm=llm,
        )

        # Compute fresh competency match score against full extracted JD
        base = resume_store.get_base_resume()
        jd_kws, inferred_title, inferred_comp, _ = generator_chain._extract_job_keywords(
            screened_payload["job_description"],
            target_title=screened_payload["title"] or None,
        )
        final_title = screened_payload["title"] or inferred_title
        final_company = screened_payload["company"] or inferred_comp or ""
        audit = generator_chain._perform_competency_audit(base, jd_kws, final_title)

        token_observability.record_web_trace(
            operation="job_company_research",
            engine="playwright_chrome",
            input_payload={"mode": "job_extract", "query": final_title, "company": final_company, "url": url},
            output_payload={
                "sources": [{"title": final_title, "url": url, "snippet": screened_payload["job_description"][:240]}],
                "technical_hints": list(audit.direct_matches[:8]),
                "summary": screened_payload["job_description"][:450],
            },
            duration_ms=int((time.perf_counter() - t0) * 1000),
            content_safety=safety_report,
        )

        return {
            "success": True,
            "url": url,
            "title": final_title,
            "company": final_company,
            "location": screened_payload["location"],
            "job_description": screened_payload["job_description"],
            "match_score": int(audit.match_score),
            "direct_matches": list(audit.direct_matches[:10]),
            "missing_skills": list(audit.unmatched_skills[:8]),
            "ui_steps": ui_steps,
            "content_safety": safety_report,
        }


job_automation_agent = JobAutomationAgent()
