"""
LLM Token Consumption Observability Store.
Tracks prompt, completion, and total tokens per AI execution (resume/CV generation,
company section formatting, skill component auto-fill, bullet rephrasing, hiring note)
using provider-reported metadata when available and deterministic estimation fallback.
"""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.services.app_paths import get_app_data_dir

DATA_DIR = get_app_data_dir()
OBSERVABILITY_PATH = DATA_DIR / "token_observability.json"
MAX_EXECUTIONS = 120


def estimate_tokens_from_text(text: str) -> int:
    clean = (text or "").strip()
    if not clean:
        return 0
    return max(1, (len(clean) + 3) // 4)


def extract_llm_token_usage(
    prompt_text: str,
    output_text: str,
    response_obj: Any = None,
    stream_chunks: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """
    Extracts token usage from LangChain AIMessage / ChatOllama / ChatOpenAI metadata,
    falling back to deterministic character-based estimates when providers omit counts.
    """
    candidates: List[Any] = []
    if response_obj is not None:
        candidates.append(response_obj)
    if stream_chunks:
        candidates.extend(reversed(stream_chunks))

    for obj in candidates:
        usage_meta = getattr(obj, "usage_metadata", None)
        if isinstance(usage_meta, dict):
            pt = int(usage_meta.get("input_tokens") or usage_meta.get("prompt_tokens") or 0)
            ct = int(usage_meta.get("output_tokens") or usage_meta.get("completion_tokens") or 0)
            tt = int(usage_meta.get("total_tokens") or (pt + ct))
            if tt > 0:
                return {
                    "prompt_tokens": pt,
                    "completion_tokens": ct,
                    "total_tokens": tt,
                    "token_source": "provider",
                }

        resp_meta = getattr(obj, "response_metadata", None)
        if isinstance(resp_meta, dict):
            # OpenAI style
            tu = resp_meta.get("token_usage") or resp_meta.get("usage")
            if isinstance(tu, dict):
                pt = int(tu.get("prompt_tokens") or tu.get("input_tokens") or 0)
                ct = int(tu.get("completion_tokens") or tu.get("output_tokens") or 0)
                tt = int(tu.get("total_tokens") or (pt + ct))
                if tt > 0:
                    return {
                        "prompt_tokens": pt,
                        "completion_tokens": ct,
                        "total_tokens": tt,
                        "token_source": "provider",
                    }
            # Ollama style
            if "prompt_eval_count" in resp_meta or "eval_count" in resp_meta:
                pt = int(resp_meta.get("prompt_eval_count") or 0)
                ct = int(resp_meta.get("eval_count") or 0)
                tt = pt + ct
                if tt > 0:
                    return {
                        "prompt_tokens": pt,
                        "completion_tokens": ct,
                        "total_tokens": tt,
                        "token_source": "provider",
                    }

    pt_est = estimate_tokens_from_text(prompt_text)
    ct_est = estimate_tokens_from_text(output_text)
    return {
        "prompt_tokens": pt_est,
        "completion_tokens": ct_est,
        "total_tokens": pt_est + ct_est,
        "token_source": "estimated",
    }


class TokenObservabilityStore:
    def _load_state(self) -> Dict[str, List[Dict[str, Any]]]:
        empty: Dict[str, List[Dict[str, Any]]] = {
            "executions": [],
            "web_traces": [],
            "screening_logs": [],
        }
        if not OBSERVABILITY_PATH.is_file():
            return empty
        try:
            with open(OBSERVABILITY_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                empty["executions"] = data
                return empty
            if isinstance(data, dict):
                return {
                    "executions": list(data.get("executions") or []),
                    "web_traces": list(data.get("web_traces") or []),
                    "screening_logs": list(data.get("screening_logs") or []),
                }
            return empty
        except Exception:
            return empty

    def _save_state(self, state: Dict[str, List[Dict[str, Any]]]) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        trimmed = {
            "executions": (state.get("executions") or [])[:MAX_EXECUTIONS],
            "web_traces": (state.get("web_traces") or [])[:MAX_EXECUTIONS],
            "screening_logs": (state.get("screening_logs") or [])[:MAX_EXECUTIONS],
        }
        with open(OBSERVABILITY_PATH, "w", encoding="utf-8") as f:
            json.dump(trimmed, f, indent=2)

    def record_execution(
        self,
        operation: str,
        target: str,
        provider: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        token_source: str = "provider",
        duration_ms: int = 0,
    ) -> Dict[str, Any]:
        entry = {
            "id": f"obs_{uuid.uuid4().hex[:10]}",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "operation": operation,
            "target": (target or "Workspace")[:100],
            "provider": provider or "heuristic",
            "model": model or "deterministic",
            "prompt_tokens": max(0, int(prompt_tokens)),
            "completion_tokens": max(0, int(completion_tokens)),
            "total_tokens": max(0, int(total_tokens)),
            "token_source": token_source,
            "duration_ms": max(0, int(duration_ms)),
        }
        state = self._load_state()
        state["executions"].insert(0, entry)
        self._save_state(state)
        return entry

    def record_web_trace(
        self,
        operation: str,
        engine: str,
        input_payload: Dict[str, Any],
        output_payload: Dict[str, Any],
        duration_ms: int = 0,
        content_safety: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Records exact input and output for every Chrome / Web data lookup."""
        sources_in = output_payload.get("sources") or []
        compact_sources = [
            {
                "title": str(s.get("title") or "")[:120],
                "url": str(s.get("url") or "")[:240],
                "snippet": str(s.get("snippet") or "")[:240],
            }
            for s in sources_in[:5]
            if isinstance(s, dict)
        ]
        trace = {
            "id": f"web_{uuid.uuid4().hex[:10]}",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "operation": operation,
            "engine": engine or "offline",
            "input": {
                "query": str(input_payload.get("query") or "")[:220],
                "mode": str(input_payload.get("mode") or operation),
                "url": str(input_payload.get("url") or "")[:240],
                "role": str(input_payload.get("role") or "")[:100],
                "company": str(input_payload.get("company") or "")[:100],
            },
            "output": {
                "source_count": len(sources_in),
                "sources": compact_sources,
                "technical_hints": [str(h) for h in (output_payload.get("technical_hints") or [])[:12]],
                "summary_preview": str(output_payload.get("summary") or "")[:450],
            },
            "duration_ms": max(0, int(duration_ms)),
            "content_safety": content_safety or {"screened": True, "passed": True, "action": "clean"},
        }
        state = self._load_state()
        state["web_traces"].insert(0, trace)
        self._save_state(state)
        return trace

    def record_screening(
        self,
        operation: str,
        target: str,
        passed: bool,
        action: str,
        categories: Optional[List[str]] = None,
        flagged_count: int = 0,
        screener: str = "screening-agent (lexical)",
        duration_ms: int = 0,
    ) -> Dict[str, Any]:
        """Records every profanity and explicit content screening pass."""
        entry = {
            "id": f"saf_{uuid.uuid4().hex[:10]}",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "operation": operation,
            "target": (target or "Output")[:100],
            "passed": bool(passed),
            "action": action or ("clean" if passed else "sanitized"),
            "categories": list(categories or []),
            "flagged_count": max(0, int(flagged_count)),
            "screener": screener,
            "duration_ms": max(0, int(duration_ms)),
        }
        state = self._load_state()
        state["screening_logs"].insert(0, entry)
        self._save_state(state)
        return entry

    def get_summary(self, limit: int = 50) -> Dict[str, Any]:
        state = self._load_state()
        entries = state["executions"]
        web_traces = state["web_traces"]
        screening_logs = state["screening_logs"]

        total_prompt = sum(int(e.get("prompt_tokens") or 0) for e in entries)
        total_completion = sum(int(e.get("completion_tokens") or 0) for e in entries)
        total_tokens = sum(int(e.get("total_tokens") or 0) for e in entries)
        llm_runs = [e for e in entries if int(e.get("total_tokens") or 0) > 0]
        avg_tokens = round(total_tokens / len(llm_runs)) if llm_runs else 0

        chrome_web_traces = sum(1 for w in web_traces if w.get("engine") == "playwright_chrome")
        safety_flagged = sum(1 for s in screening_logs if not s.get("passed", True))
        total_screenings = len(screening_logs)
        pass_rate = round(((total_screenings - safety_flagged) / total_screenings) * 100) if total_screenings else 100

        return {
            "total_executions": len(entries),
            "total_prompt_tokens": total_prompt,
            "total_completion_tokens": total_completion,
            "total_tokens": total_tokens,
            "avg_tokens_per_llm_run": avg_tokens,
            "last_execution": entries[0] if entries else None,
            "executions": entries[:limit],
            "total_web_traces": len(web_traces),
            "chrome_web_traces": chrome_web_traces,
            "web_traces": web_traces[:limit],
            "total_screenings": total_screenings,
            "safety_flagged_count": safety_flagged,
            "safety_pass_rate": pass_rate,
            "screening_logs": screening_logs[:limit],
        }

    def clear(self) -> Dict[str, Any]:
        self._save_state({"executions": [], "web_traces": [], "screening_logs": []})
        return self.get_summary()


token_observability = TokenObservabilityStore()
