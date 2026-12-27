"""
Local Model Manager & Per-Agent Configuration Store.
Lets users discover/pull local Ollama models, store optional cloud API keys in the
encrypted Credential Vault, and configure individual agents (Resume Strategist,
Stack Validator, Content Screening, Web Research, Job UI Navigator).
"""

import asyncio
import copy
import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.services.app_paths import get_app_data_dir
from backend.app.services.credential_vault import credential_vault

DATA_DIR = get_app_data_dir()
AGENT_CONFIG_PATH = DATA_DIR / "agent_config.json"

DEFAULT_AGENT_CONFIG: Dict[str, Any] = {
    "default_provider": "auto",
    "ollama_base_url": "http://localhost:11434",
    "default_model": "llama3.1:8b",
    "temperature": 0.2,
    "security": {
        "strict_localhost_only": True,
        "require_explicit_auth_consent": True,
        "stop_on_security_challenge": True,
        "screen_web_results": True,
        "screen_all_outputs": True,
    },
    "agents": {
        "resume_strategist": {
            "enabled": True,
            "model": "",  # Empty = inherit default_model
            "temperature": 0.2,
            "description": "Tailors resume/CV highlights, summary, skill ordering, and regional tone.",
        },
        "stack_validator": {
            "enabled": True,
            "model": "",
            "use_cache": True,
            "description": "Classifies concrete engineering stack tools vs architecture patterns & policies.",
        },
        "content_screening": {
            "enabled": True,
            "mode": "hybrid",  # hybrid (lexical + LLM on flag) | lexical_only
            "model": "",
            "description": "Screens every generated resume, job extract, and web snippet for profanity/NSFW content.",
        },
        "web_research": {
            "enabled": True,
            "use_playwright_chrome": True,
            "timeout_seconds": 6.5,
            "description": "Researches unfamiliar skills and company hiring locations live via Chrome + search.",
        },
        "job_navigator": {
            "enabled": True,
            "model": "",
            "max_per_source": 6,
            "stop_on_challenge": True,
            "description": "Identifies portal UI controls, filters jobs against Source of Truth, and extracts full JDs.",
        },
    },
}

RECOMMENDED_LOCAL_MODELS: List[Dict[str, str]] = [
    {"name": "llama3.1:8b", "label": "Llama 3.1 8B (Balanced Default)", "size_hint": "~4.7 GB"},
    {"name": "qwen2.5:7b", "label": "Qwen 2.5 7B (Structured JSON & Coding)", "size_hint": "~4.7 GB"},
    {"name": "mistral:7b", "label": "Mistral 7B (Fast Generalist)", "size_hint": "~4.1 GB"},
    {"name": "llama3.2:3b", "label": "Llama 3.2 3B (Lightweight / Low RAM)", "size_hint": "~2.0 GB"},
    {"name": "gemma2:9b", "label": "Gemma 2 9B (Strong Writing Tone)", "size_hint": "~5.4 GB"},
]


def _validate_ollama_url(raw_url: str) -> str:
    """Allows local/private Ollama hosts over http/https while blocking file:// or unsafe schemes."""
    clean = (raw_url or "http://localhost:11434").strip().rstrip("/")
    parsed = urllib.parse.urlparse(clean)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise ValueError("Invalid Ollama host URL. Use http://localhost:11434 or HTTPS URL.")
    return clean


class AgentConfigStore:
    def _load_raw(self) -> Dict[str, Any]:
        cfg = copy.deepcopy(DEFAULT_AGENT_CONFIG)
        if AGENT_CONFIG_PATH.is_file():
            try:
                saved = json.loads(AGENT_CONFIG_PATH.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    for k in ("default_provider", "ollama_base_url", "default_model", "temperature"):
                        if k in saved:
                            cfg[k] = saved[k]
                    if isinstance(saved.get("security"), dict):
                        cfg["security"].update(saved["security"])
                    if isinstance(saved.get("agents"), dict):
                        for agent_id, agent_vals in saved["agents"].items():
                            if agent_id in cfg["agents"] and isinstance(agent_vals, dict):
                                cfg["agents"][agent_id].update(agent_vals)
            except Exception:
                pass
        return cfg

    def get_config(self) -> Dict[str, Any]:
        cfg = self._load_raw()
        cfg["has_openai_key"] = credential_vault.get_credential_status("__openai_api__")["has_saved_credentials"]
        cfg["has_hf_key"] = credential_vault.get_credential_status("__hf_api__")["has_saved_credentials"]
        return cfg

    def save_config(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        curr = self._load_raw()
        if "default_provider" in payload and payload["default_provider"] in ("auto", "ollama", "openai", "huggingface", "heuristic"):
            curr["default_provider"] = payload["default_provider"]
        if "ollama_base_url" in payload and payload["ollama_base_url"]:
            curr["ollama_base_url"] = _validate_ollama_url(str(payload["ollama_base_url"]))
        if "default_model" in payload and payload["default_model"] is not None:
            curr["default_model"] = str(payload["default_model"]).strip() or "llama3.1:8b"
        if "temperature" in payload:
            try:
                curr["temperature"] = min(1.0, max(0.0, float(payload["temperature"])))
            except Exception:
                pass

        if isinstance(payload.get("security"), dict):
            for k, v in payload["security"].items():
                if k in curr["security"]:
                    curr["security"][k] = bool(v)

        if isinstance(payload.get("agents"), dict):
            for agent_id, agent_vals in payload["agents"].items():
                if agent_id in curr["agents"] and isinstance(agent_vals, dict):
                    for field, val in agent_vals.items():
                        if field in curr["agents"][agent_id] and field != "description":
                            curr["agents"][agent_id][field] = val

        # Store API keys ONLY in encrypted Credential Vault (never inside agent_config.json)
        if payload.get("openai_api_key"):
            credential_vault.save_credentials(
                "__openai_api__", "openai", str(payload["openai_api_key"]).strip(), consent_to_save=True
            )
        elif payload.get("clear_openai_key"):
            credential_vault.delete_credentials("__openai_api__")

        if payload.get("hf_api_key"):
            credential_vault.save_credentials(
                "__hf_api__", "huggingface", str(payload["hf_api_key"]).strip(), consent_to_save=True
            )
        elif payload.get("clear_hf_key"):
            credential_vault.delete_credentials("__hf_api__")

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        AGENT_CONFIG_PATH.write_text(json.dumps(curr, indent=2), encoding="utf-8")
        return self.get_config()

    def get_agent_model(self, agent_id: str) -> str:
        cfg = self._load_raw()
        agent = cfg.get("agents", {}).get(agent_id, {})
        return str(agent.get("model") or cfg.get("default_model") or "llama3.1:8b").strip()

    def is_agent_enabled(self, agent_id: str) -> bool:
        cfg = self._load_raw()
        return bool(cfg.get("agents", {}).get(agent_id, {}).get("enabled", True))

    def get_vaulted_api_key(self, provider: str) -> Optional[str]:
        sid = "__openai_api__" if provider == "openai" else ("__hf_api__" if provider == "huggingface" else "")
        if not sid:
            return None
        creds = credential_vault.get_credentials(sid)
        return creds[1] if creds else None

    async def list_local_models(self, base_url: Optional[str] = None) -> Dict[str, Any]:
        cfg = self._load_raw()
        host = _validate_ollama_url(base_url or cfg.get("ollama_base_url", "http://localhost:11434"))

        def _fetch():
            req = urllib.request.Request(f"{host}/api/tags", headers={"User-Agent": "ResumeArchitectDesktop/1.0"})
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                return json.loads(resp.read().decode("utf-8"))

        try:
            data = await asyncio.to_thread(_fetch)
            models = []
            for m in (data.get("models") or []):
                size_bytes = int(m.get("size") or 0)
                size_gb = round(size_bytes / (1024 ** 3), 2) if size_bytes else 0
                details = m.get("details") or {}
                models.append({
                    "name": str(m.get("name") or ""),
                    "size_gb": size_gb,
                    "parameter_size": str(details.get("parameter_size") or ""),
                    "quantization": str(details.get("quantization_level") or ""),
                    "family": str(details.get("family") or ""),
                })
            return {
                "success": True,
                "ollama_running": True,
                "base_url": host,
                "installed_models": models,
                "recommended_models": RECOMMENDED_LOCAL_MODELS,
            }
        except Exception as err:
            return {
                "success": True,
                "ollama_running": False,
                "base_url": host,
                "installed_models": [],
                "recommended_models": RECOMMENDED_LOCAL_MODELS,
                "error": f"Ollama not reachable at {host}: {str(err)[:120]}",
            }

    async def pull_local_model(self, model_name: str, base_url: Optional[str] = None) -> Dict[str, Any]:
        clean_name = (model_name or "").strip()
        if not clean_name or any(ch in clean_name for ch in (" ", ";", "&", "|", "`", "$")):
            raise ValueError("Invalid Ollama model name.")
        cfg = self._load_raw()
        host = _validate_ollama_url(base_url or cfg.get("ollama_base_url", "http://localhost:11434"))

        def _pull():
            req = urllib.request.Request(
                f"{host}/api/pull",
                data=json.dumps({"name": clean_name, "stream": False}).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "ResumeArchitectDesktop/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read().decode("utf-8"))

        res = await asyncio.to_thread(_pull)
        return {"success": True, "model": clean_name, "status": res.get("status", "success")}


agent_config_store = AgentConfigStore()
