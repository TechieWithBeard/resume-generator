"""
Profanity & Explicit Content Screening Agent.
Inspects every outbound AI response, web/Chrome research payload, and rendered resume/CV
before returning it to the client or injecting external web text into prompts.
Supports deterministic pattern/lexicon scanning plus optional active LLM safety adjudication,
and records every screening audit to TokenObservabilityStore.
"""

import asyncio
import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple


class ContentScreeningAgent:
    """Two-layer screening agent for profanity, NSFW/explicit content, slurs, and abusive language."""

    # Strict whole-word / bounded patterns to prevent false positives (Scunthorpe-safe).
    _CATEGORY_PATTERNS: Dict[str, List[str]] = {
        "profanity": [
            r"\bf+[\W_]*u+[\W_]*c+[\W_]*k+(?:ing|ed|er|ers|s)?\b",
            r"\bmother[\W_]*f+[\W_]*u+[\W_]*c+[\W_]*k+(?:er|ers|ing)?\b",
            r"\bs+[\W_]*h+[\W_]*[i!1]+[\W_]*t+(?:ty|ting|head|s)?\b",
            r"\bbull[\W_]*s+[\W_]*h+[\W_]*[i!1]+[\W_]*t+\b",
            r"\bb+[\W_]*[i!1]+[\W_]*t+[\W_]*c+[\W_]*h+(?:es|ing|ed|y)?\b",
            r"\ba+[\W_]*s+[\W_]*s+[\W_]*h+[\W_]*o+[\W_]*l+[\W_]*e+s?\b",
            r"\bd+[\W_]*a+[\W_]*m+[\W_]*n+(?:ed|it)?\b",
            r"\bb+[\W_]*a+[\W_]*s+[\W_]*t+[\W_]*a+[\W_]*r+[\W_]*d+s?\b",
            r"\bc+[\W_]*u+[\W_]*n+[\W_]*t+s?\b",
            r"\bd+[\W_]*[i!1]+[\W_]*c+[\W_]*k+(?:head|s)?\b",
            r"\bp+[\W_]*[i!1]+[\W_]*s+[\W_]*s+(?:ed|ing|off)?\b",
            r"\bw+[\W_]*h+[\W_]*o+[\W_]*r+[\W_]*e+s?\b",
            r"\bs+[\W_]*l+[\W_]*u+[\W_]*t+s?\b",
            r"\bf[\*\@\$][a-z\*]{1,6}\b",
            r"\bs[\*\@\$][a-z\*]{1,4}\b",
        ],
        "explicit_nsfw": [
            r"\bporn(?:o|ography|ographic|hub|star|s)?\b",
            r"\bnsfw\b",
            r"\bxxx\b",
            r"\berotic(?:a|ally)?\b",
            r"\bnude(?:s|ity)?\b",
            r"\bnaked\b",
            r"\bhentai\b",
            r"\bonlyfans\b",
            r"\bfetish(?:es|ism)?\b",
            r"\bsexting\b",
            r"\bsexy\b",
            r"\bsex[\W_]*(?:toy|toys|cam|tape|chat|slave|worker|workers)\b",
            r"\bsexual(?:ly)?\s+(?:explicit|gratification|act|acts|content|favors|assault)\b",
            r"\borgasm(?:s|ic)?\b",
            r"\bmasturbat(?:e|ion|ing)\b",
            r"\bblow[\W_]*job\b",
            r"\bhand[\W_]*job\b",
            r"\bstrip[\W_]*(?:club|tease|per|pers)\b",
            r"\bprostitut(?:e|es|ion)\b",
            r"\bbrothel(?:s)?\b",
            r"\bescort(?:s)?\b",
            r"\bcam[\W_]*(?:girl|boy|model)\b",
            r"\bgenital(?:s|ia)?\b",
            r"\bp+[\W_]*e+[\W_]*n+[\W_]*[i!1]+[\W_]*s+\b",
            r"\bv+[\W_]*a+[\W_]*g+[\W_]*[i!1]+[\W_]*n+[\W_]*a+\b",
            r"\bb+[\W_]*o+[\W_]*o+[\W_]*b+s?\b",
            r"\bdildo(?:s)?\b",
        ],
        "hate_harassment": [
            r"\bkill\s+your[\W_]*self\b",
            r"\bkys\b",
            r"\brap(?:e|ed|ing|ist)\b",
            r"\bretard(?:ed|s)?\b",
            r"\bf+[\W_]*a+[\W_]*g+(?:g+o+t+)?s?\b",
            r"\bn+[\W_]*[i!1]+[\W_]*g+[\W_]*g+[\W_]*(?:er|a)s?\b",
            r"\bk+[\W_]*y+[\W_]*k+[\W_]*e+s?\b",
        ],
    }

    def __init__(self) -> None:
        self._compiled: Dict[str, List[re.Pattern]] = {
            cat: [re.compile(pat, re.IGNORECASE) for pat in pats]
            for cat, pats in self._CATEGORY_PATTERNS.items()
        }

    def _scan_and_redact_text(self, text: str) -> Tuple[str, List[str], int]:
        """Scans text for profanity/explicit/hate patterns and returns (sanitized_text, categories, hit_count)."""
        if not text or not isinstance(text, str):
            return text, [], 0

        categories: List[str] = []
        hit_count = 0
        cleaned = text

        for cat, patterns in self._compiled.items():
            cat_hits = 0
            for rx in patterns:
                matches = list(rx.finditer(cleaned))
                if matches:
                    cat_hits += len(matches)
                    cleaned = rx.sub("[REDACTED]", cleaned)
            if cat_hits > 0:
                categories.append(cat)
                hit_count += cat_hits

        if hit_count > 0:
            cleaned = re.sub(r"(\[REDACTED\]\s*){2,}", "[REDACTED] ", cleaned).strip()
        return cleaned, categories, hit_count

    async def _adjudicate_with_llm(self, llm: Any, text: str) -> Optional[Dict[str, Any]]:
        """Optional AI screening pass to review flagged/borderline content and rewrite professionally if appropriate."""
        if not llm or not (text or "").strip():
            return None
        try:
            from langchain_core.messages import HumanMessage, SystemMessage

            sys_msg = (
                "You are a Profanity & Explicit Content Screening Agent for an enterprise career platform.\n"
                "Inspect the provided output text for profanity, vulgar slang, sexually explicit/NSFW references, hate speech, or harassment.\n"
                "Return ONLY JSON: {\"is_safe\": true|false, \"categories\": [\"...\"], \"sanitized_text\": \"...\"}"
            )
            res = await asyncio.wait_for(
                llm.ainvoke([SystemMessage(content=sys_msg), HumanMessage(content=f"Output to screen:\n{text[:3000]}")]),
                timeout=8.0,
            )
            raw = (res.content if hasattr(res, "content") else str(res)).strip()
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            if m:
                parsed = json.loads(m.group(0))
                return {
                    "is_safe": bool(parsed.get("is_safe", True)),
                    "categories": [str(c) for c in (parsed.get("categories") or []) if str(c).strip()],
                    "sanitized_text": str(parsed.get("sanitized_text") or "").strip(),
                }
        except Exception:
            pass
        return None

    async def screen_text(
        self,
        text: str,
        operation: str,
        target: str = "",
        llm: Any = None,
        use_llm_on_flag: bool = True,
        always_use_llm: bool = False,
        record_audit: bool = True,
    ) -> Tuple[str, Dict[str, Any]]:
        """Screens a single text string and logs an audit entry."""
        t0 = time.perf_counter()
        sanitized, categories, hit_count = self._scan_and_redact_text(text)
        screener_label = "screening-agent (lexical)"

        if llm is not None and (always_use_llm or (hit_count > 0 and use_llm_on_flag)):
            ai_res = await self._adjudicate_with_llm(llm, text if hit_count == 0 else sanitized)
            if ai_res is not None:
                model_name = str(getattr(llm, "model_name", getattr(llm, "model", "llm")))
                screener_label = f"hybrid-agent (lexical + {model_name})"
                if not ai_res["is_safe"]:
                    for c in ai_res["categories"]:
                        if c not in categories:
                            categories.append(c)
                    hit_count = max(hit_count, 1)
                    cand_clean = ai_res.get("sanitized_text") or sanitized
                    # Verify AI's sanitized output itself is clean under lexical pass
                    re_clean, _, rem_hits = self._scan_and_redact_text(cand_clean)
                    sanitized = re_clean if rem_hits == 0 else sanitized

        action = "clean"
        if hit_count > 0:
            words_total = max(1, len((text or "").split()))
            redacted_words = sanitized.count("[REDACTED]")
            if redacted_words >= max(1, words_total // 2):
                action = "blocked"
                sanitized = "[Removed by profanity and explicit content screening agent.]"
            else:
                action = "sanitized"

        report = self._build_and_record_report(
            operation=operation,
            target=target,
            passed=(hit_count == 0),
            action=action,
            categories=categories,
            flagged_count=hit_count,
            screener=screener_label,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            record_audit=record_audit,
        )
        return sanitized, report

    def _screen_nested_sync(self, value: Any) -> Tuple[Any, List[str], int]:
        """Recursively scans and sanitizes strings inside arbitrary dicts/lists."""
        if isinstance(value, str):
            return self._scan_and_redact_text(value)
        if isinstance(value, list):
            new_list = []
            cats: List[str] = []
            total_hits = 0
            for item in value:
                s_item, i_cats, i_hits = self._screen_nested_sync(item)
                for c in i_cats:
                    if c not in cats:
                        cats.append(c)
                total_hits += i_hits
                new_list.append(s_item)
            return new_list, cats, total_hits
        if isinstance(value, dict):
            new_dict = {}
            cats: List[str] = []
            total_hits = 0
            for k, v in value.items():
                if k in ("id", "url", "timestamp", "provider", "research_engine", "audit_id"):
                    new_dict[k] = v
                    continue
                s_val, v_cats, v_hits = self._screen_nested_sync(v)
                for c in v_cats:
                    if c not in cats:
                        cats.append(c)
                total_hits += v_hits
                new_dict[k] = s_val
            return new_dict, cats, total_hits
        return value, [], 0

    def screen_payload_sync(
        self,
        payload: Any,
        operation: str,
        target: str = "",
        record_audit: bool = True,
    ) -> Tuple[Any, Dict[str, Any]]:
        """Synchronously screens nested dict/list payloads (e.g., web search results, diffs, LinkedIn parses)."""
        t0 = time.perf_counter()
        sanitized, categories, hit_count = self._screen_nested_sync(payload)
        report = self._build_and_record_report(
            operation=operation,
            target=target,
            passed=(hit_count == 0),
            action="sanitized" if hit_count > 0 else "clean",
            categories=categories,
            flagged_count=hit_count,
            screener="screening-agent (lexical)",
            duration_ms=int((time.perf_counter() - t0) * 1000),
            record_audit=record_audit,
        )
        return sanitized, report

    async def screen_payload(
        self,
        payload: Any,
        operation: str,
        target: str = "",
        llm: Any = None,
        record_audit: bool = True,
    ) -> Tuple[Any, Dict[str, Any]]:
        """Screens structured dict/list output payloads and records audit telemetry."""
        t0 = time.perf_counter()
        sanitized, categories, hit_count = self._screen_nested_sync(payload)
        screener_label = "screening-agent (lexical)"

        if llm is not None and hit_count > 0:
            try:
                serialized = json.dumps(payload, ensure_ascii=False)[:2500]
                ai_res = await self._adjudicate_with_llm(llm, serialized)
                if ai_res is not None:
                    model_name = str(getattr(llm, "model_name", getattr(llm, "model", "llm")))
                    screener_label = f"hybrid-agent (lexical + {model_name})"
                    for c in ai_res.get("categories", []):
                        if c not in categories:
                            categories.append(c)
            except Exception:
                pass

        report = self._build_and_record_report(
            operation=operation,
            target=target,
            passed=(hit_count == 0),
            action="sanitized" if hit_count > 0 else "clean",
            categories=categories,
            flagged_count=hit_count,
            screener=screener_label,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            record_audit=record_audit,
        )
        return sanitized, report

    def screen_browser_result(
        self,
        result: Dict[str, Any],
        target: str = "",
        record_audit: bool = True,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Screens live Chrome/Web search results; drops unsafe/explicit web sources and hints."""
        t0 = time.perf_counter()
        clean_res = dict(result or {})
        cats: List[str] = []
        total_hits = 0

        raw_sources = clean_res.get("sources") or []
        safe_sources: List[Dict[str, str]] = []
        for src in raw_sources:
            if not isinstance(src, dict):
                continue
            title_s, c1, h1 = self._scan_and_redact_text(str(src.get("title") or ""))
            snip_s, c2, h2 = self._scan_and_redact_text(str(src.get("snippet") or ""))
            hits = h1 + h2
            if hits > 0:
                total_hits += hits
                for c in c1 + c2:
                    if c not in cats:
                        cats.append(c)
                # Drop polluted web sources that carry explicit/NSFW content so they never enter AI prompts
                if "explicit_nsfw" in (c1 + c2) or "hate_harassment" in (c1 + c2):
                    continue
                safe_sources.append({**src, "title": title_s, "snippet": snip_s})
            else:
                safe_sources.append(src)
        clean_res["sources"] = safe_sources

        summary_s, cs, hs = self._scan_and_redact_text(str(clean_res.get("summary") or ""))
        if hs > 0:
            total_hits += hs
            for c in cs:
                if c not in cats:
                    cats.append(c)
        clean_res["summary"] = summary_s

        safe_hints: List[str] = []
        for hint in (clean_res.get("technical_hints") or []):
            h_s, ch, hh = self._scan_and_redact_text(str(hint))
            if hh > 0:
                total_hits += hh
                for c in ch:
                    if c not in cats:
                        cats.append(c)
                continue  # Exclude polluted web hint chips
            if h_s:
                safe_hints.append(h_s)
        if "technical_hints" in clean_res:
            clean_res["technical_hints"] = safe_hints

        report = self._build_and_record_report(
            operation="web_research_output",
            target=target or str(clean_res.get("query") or "Web Search"),
            passed=(total_hits == 0),
            action="sanitized" if total_hits > 0 else "clean",
            categories=cats,
            flagged_count=total_hits,
            screener="screening-agent (lexical)",
            duration_ms=int((time.perf_counter() - t0) * 1000),
            record_audit=record_audit,
        )
        clean_res["content_safety"] = report
        return clean_res, report

    async def screen_resume_model(
        self,
        resume_obj: Any,
        operation: str,
        target: str = "",
        llm: Any = None,
        record_audit: bool = True,
    ) -> Tuple[Any, Dict[str, Any], bool]:
        """Screens a ResumeData Pydantic model across all text fields; returns (resume, safety_report, was_modified)."""
        data_dict = resume_obj.model_dump()
        screened_dict, report = await self.screen_payload(
            data_dict,
            operation=operation,
            target=target or getattr(resume_obj, "target_company", "") or getattr(resume_obj, "name", "Resume"),
            llm=llm,
            record_audit=record_audit,
        )
        was_modified = not report["passed"]
        if was_modified:
            resume_cls = type(resume_obj)
            resume_obj = resume_cls.model_validate(screened_dict)
        return resume_obj, report, was_modified

    @staticmethod
    def _build_and_record_report(
        operation: str,
        target: str,
        passed: bool,
        action: str,
        categories: List[str],
        flagged_count: int,
        screener: str,
        duration_ms: int,
        record_audit: bool = True,
    ) -> Dict[str, Any]:
        report = {
            "screened": True,
            "passed": bool(passed),
            "action": action,
            "categories": categories,
            "flagged_count": int(flagged_count),
            "screener": screener,
            "duration_ms": int(duration_ms),
        }
        if record_audit:
            try:
                from backend.app.services.token_observability import token_observability

                logged = token_observability.record_screening(
                    operation=operation,
                    target=target,
                    passed=passed,
                    action=action,
                    categories=categories,
                    flagged_count=flagged_count,
                    screener=screener,
                    duration_ms=duration_ms,
                )
                report["audit_id"] = logged.get("id")
            except Exception:
                pass
        return report


content_screening_agent = ContentScreeningAgent()
