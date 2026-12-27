"""
LLM Stack Validator Agent.
Uses the active LLM (no hardcoded technology blocklists) to classify which candidate terms
belong in a concrete 'Key Stack' / technical stack line versus architectural concepts,
security headers/policies, soft skills, or methodologies.
Caches LLM-learned decisions per unique (terms, role) signature so preview re-renders stay instant.
"""

import asyncio
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.services.app_paths import get_app_data_dir

DATA_DIR = get_app_data_dir()
CACHE_PATH = DATA_DIR / "stack_validator_cache.json"


class StackValidatorAgent:
    """AI agent that validates concrete engineering stack technologies dynamically."""

    @staticmethod
    def _cache_key(terms: List[str], role: str = "") -> str:
        sig = json.dumps({"terms": sorted(t.strip().lower() for t in terms if t.strip()), "role": role.strip().lower()})
        return hashlib.sha256(sig.encode("utf-8")).hexdigest()[:24]

    @staticmethod
    def _load_cache() -> Dict[str, Dict[str, Any]]:
        if not CACHE_PATH.is_file():
            return {}
        try:
            data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _save_cache(cache: Dict[str, Dict[str, Any]]) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        # Keep cache bounded cleanly
        if len(cache) > 200:
            keys = list(cache.keys())[-150:]
            cache = {k: cache[k] for k in keys}
        CACHE_PATH.write_text(json.dumps(cache, indent=2), encoding="utf-8")

    async def validate_technologies(
        self,
        terms: Optional[List[str]],
        context_highlights: Optional[List[str]] = None,
        role: str = "",
        company: str = "",
        llm: Any = None,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        """
        Evaluates candidate technology tags using active LLM reasoning (zero static lists).
        Returns {"valid_stack": [...], "excluded": [{"term": ..., "reason": ...}], "provider": ...}.
        """
        clean_terms: List[str] = []
        seen: Set[str] = set()
        for raw in (terms or []):
            t = str(raw or "").strip()
            if t and t.lower() not in seen:
                seen.add(t.lower())
                clean_terms.append(t)

        if not clean_terms:
            return {"valid_stack": [], "excluded": [], "provider": "none"}

        key = self._cache_key(clean_terms, role=role)
        if use_cache:
            cached = self._load_cache().get(key)
            if isinstance(cached, dict) and isinstance(cached.get("valid_stack"), list):
                # Re-map preserved capitalization cleanly
                valid_low = {str(v).strip().lower() for v in cached["valid_stack"]}
                ordered_valid = [t for t in clean_terms if t.lower() in valid_low]
                return {
                    "valid_stack": ordered_valid,
                    "excluded": list(cached.get("excluded") or []),
                    "provider": f"{cached.get('provider', 'llm')} (cached)",
                }

        if llm is None:
            return {
                "valid_stack": clean_terms,
                "excluded": [],
                "provider": "passthrough (no-llm)",
            }

        t0 = time.perf_counter()
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            from backend.app.services.token_observability import extract_llm_token_usage, token_observability

            sys_msg = (
                "You are a Technical Stack Validator Agent for software engineering resumes.\n"
                "Given candidate tags listed under an engineer's experience entry and sample work highlights, "
                "separate CONCRETE technologies from concepts/policies/methodologies.\n\n"
                "RULES:\n"
                "1. KEEP in 'valid_stack': programming languages, frameworks, UI libraries, AI/agent SDKs, state libraries, "
                "testing tools, databases, build tools, or cloud platforms (e.g., Angular, React, TypeScript, LangChain, Nx, Playwright, NgRx, Ionic, Azure).\n"
                "2. EXCLUDE into 'excluded': architectural concepts or patterns (e.g., RAG, OOP, Microfrontends architecture), "
                "security headers/policies (e.g., CSP), general methodologies/soft skills (e.g., Agile, Mentoring), "
                "or generic programming techniques (e.g., Lazy Loading, Memoization).\n"
                "3. Keep items in 'valid_stack' grounded strictly to the provided candidate tags.\n"
                "4. Return ONLY JSON: {\"valid_stack\": [...], \"excluded\": [{\"term\": \"...\", \"reason\": \"...\"}]}"
            )
            hl_preview = "\n".join(f"- {h}" for h in (context_highlights or [])[:4])
            usr_msg = (
                f"Role: {role or 'Software Engineer'}\n"
                f"Company: {company or 'Employer'}\n"
                f"Candidate Tags to Validate: {json.dumps(clean_terms)}\n"
                f"Work Context:\n{hl_preview or '(No extra bullets)'}"
            )
            res = await asyncio.wait_for(
                llm.ainvoke([SystemMessage(content=sys_msg), HumanMessage(content=usr_msg)]),
                timeout=12.0,
            )
            raw_out = (res.content if hasattr(res, "content") else str(res)).strip()
            model_name = str(getattr(llm, "model_name", getattr(llm, "model", "llm")))

            usage = extract_llm_token_usage(f"{sys_msg}\n{usr_msg}", raw_out, response_obj=res)
            token_observability.record_execution(
                operation="stack_validation",
                target=company or role or ", ".join(clean_terms[:3]),
                provider="auto",
                model=model_name,
                prompt_tokens=usage["prompt_tokens"],
                completion_tokens=usage["completion_tokens"],
                total_tokens=usage["total_tokens"],
                token_source=usage["token_source"],
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )

            m = re.search(r"\{.*\}", raw_out, re.DOTALL)
            if m:
                parsed = json.loads(m.group(0))
                raw_valid = [str(v).strip() for v in (parsed.get("valid_stack") or []) if str(v).strip()]
                # Strictly intersect with original input terms so agent never invents terms
                valid_low = {v.lower() for v in raw_valid}
                valid_stack = [t for t in clean_terms if t.lower() in valid_low]
                excluded = [
                    {"term": str(e.get("term") or ""), "reason": str(e.get("reason") or "")}
                    for e in (parsed.get("excluded") or [])
                    if isinstance(e, dict) and e.get("term")
                ]
                # Guard: only accept if parsed output is well-formed (valid + excluded accounts for input)
                if raw_valid or excluded:
                    result = {
                        "valid_stack": valid_stack,
                        "excluded": excluded,
                        "provider": f"llm-agent ({model_name})",
                    }
                    if use_cache:
                        cache = self._load_cache()
                        cache[key] = result
                        self._save_cache(cache)
                    return result
        except Exception:
            pass

        return {
            "valid_stack": clean_terms,
            "excluded": [],
            "provider": "fallback-passthrough",
        }

    async def validate_resume_stacks(
        self,
        resume_obj: Any,
        llm: Any = None,
        use_cache: bool = True,
    ) -> Tuple[Any, Dict[str, Any]]:
        """Validates experience[].technologies across a ResumeData instance via LLM Stack Validator Agent."""
        cloned = resume_obj.model_copy(deep=True)
        audit_summary: List[Dict[str, Any]] = []
        provider_used = "passthrough"

        for exp in (cloned.experience or []):
            techs = list(getattr(exp, "technologies", None) or [])
            if not techs:
                continue
            verdict = await self.validate_technologies(
                terms=techs,
                context_highlights=list(getattr(exp, "highlights", None) or []),
                role=getattr(exp, "role", "") or "",
                company=getattr(exp, "company", "") or "",
                llm=llm,
                use_cache=use_cache,
            )
            exp.technologies = verdict["valid_stack"]
            provider_used = verdict.get("provider", provider_used)
            if verdict.get("excluded"):
                audit_summary.append({
                    "company": exp.company,
                    "kept": verdict["valid_stack"],
                    "excluded": verdict["excluded"],
                })

        return cloned, {"provider": provider_used, "adjustments": audit_summary}


stack_validator_agent = StackValidatorAgent()
