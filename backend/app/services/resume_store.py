"""
Base Resume Store & Persistence Manager.
Manages candidate base profile as Ground Truth. Decoupled from core distributable engine.
"""

import json
import os
from pathlib import Path
from typing import Optional
from backend.app.models.resume import ResumeData, TemplateConfig
from backend.app.services.app_paths import get_app_data_dir, get_bundled_data_dir

DATA_DIR = get_app_data_dir()
BUNDLED_DATA_DIR = get_bundled_data_dir()
DEFAULT_BASE_PATH = BUNDLED_DATA_DIR / "default_base_resume.json"
SAMPLE_RESUME_PATH = BUNDLED_DATA_DIR / "sample_resume.json"
USER_PERSISTED_PATH = DATA_DIR / "my_resume.json"
TEMPLATE_CONFIG_PATH = DATA_DIR / "template_config.json"
HISTORY_PATH = DATA_DIR / "resume_history.json"


class ResumeStore:
    def __init__(self):
        self._cached_resume: Optional[ResumeData] = None

    def get_base_resume(self) -> ResumeData:
        """
        Retrieves the base resume (Ground Truth).
        Order of resolution:
        1. Custom path via RESUME_DATA_PATH environment variable
        2. User edited persistence: data/my_resume.json
        3. Local default: data/default_base_resume.json (if present)
        4. Generic sample: data/sample_resume.json
        """
        if self._cached_resume:
            return self._cached_resume

        custom_env_path = os.getenv("RESUME_DATA_PATH")
        candidates = []
        if custom_env_path:
            candidates.append(Path(custom_env_path))
        candidates.extend([USER_PERSISTED_PATH, DEFAULT_BASE_PATH, SAMPLE_RESUME_PATH])

        for path in candidates:
            if path.is_file():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    # Ignore empty placeholder files
                    if not data.get("name") and not data.get("experience"):
                        continue
                    self._cached_resume = ResumeData.model_validate(data)
                    return self._cached_resume
                except Exception as e:
                    print(f"Warning: Failed to load resume from {path}: {e}")

        # Fallback empty resume if no file exists
        fallback = self.get_sample_resume()
        self._cached_resume = fallback
        return fallback

    def save_base_resume(self, resume: ResumeData) -> ResumeData:
        """Persists the user's updated base resume to data/my_resume.json."""
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(USER_PERSISTED_PATH, "w", encoding="utf-8") as f:
            json.dump(resume.model_dump(), f, indent=2)
        self._cached_resume = resume
        return resume

    def reset_to_default(self) -> ResumeData:
        """Resets cached resume to original default or sample."""
        if USER_PERSISTED_PATH.exists():
            try:
                USER_PERSISTED_PATH.unlink()
            except Exception:
                pass
        self._cached_resume = None
        return self.get_base_resume()

    def get_template_config(self) -> TemplateConfig:
        """Retrieves user's persisted template configuration or default settings."""
        if TEMPLATE_CONFIG_PATH.is_file():
            try:
                with open(TEMPLATE_CONFIG_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return TemplateConfig.model_validate(data)
            except Exception as e:
                print(f"Warning: Failed to load template config from {TEMPLATE_CONFIG_PATH}: {e}")
        return TemplateConfig()

    def save_template_config(self, config: TemplateConfig) -> TemplateConfig:
        """Persists template configuration to data/template_config.json."""
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(TEMPLATE_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config.model_dump(), f, indent=2)
        return config

    def reset_template_config(self) -> TemplateConfig:
        """Resets template configuration back to system defaults."""
        if TEMPLATE_CONFIG_PATH.exists():
            try:
                TEMPLATE_CONFIG_PATH.unlink()
            except Exception:
                pass
        return TemplateConfig()

    def get_history(self) -> list:
        """Retrieves saved generation history list, newest first."""
        if HISTORY_PATH.is_file():
            try:
                with open(HISTORY_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return data
            except Exception as e:
                print(f"Warning: Failed to load generation history from {HISTORY_PATH}: {e}")
        return []

    def save_history_entry(self, entry: dict) -> dict:
        """Saves or updates a tailored resume generation entry in history."""
        import uuid
        from datetime import datetime

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        history = self.get_history()

        if not entry.get("id"):
            entry["id"] = f"hist_{int(datetime.now().timestamp() * 1000)}_{uuid.uuid4().hex[:6]}"

        if not entry.get("timestamp"):
            entry["timestamp"] = datetime.now().isoformat()

        if not entry.get("created_at_label"):
            entry["created_at_label"] = datetime.now().strftime("%b %d, %Y • %I:%M %p")

        # If entry with same ID exists, update it; otherwise prepend
        existing_idx = next((i for i, h in enumerate(history) if h.get("id") == entry["id"]), None)
        if existing_idx is not None:
            history[existing_idx] = entry
        else:
            # Check if there's an existing entry for same company and role generated very recently (within 2 min)
            history.insert(0, entry)

        # Cap at 50 entries
        history = history[:50]

        with open(HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)

        return entry

    def delete_history_entry(self, entry_id: str) -> bool:
        """Deletes a single generation history entry by ID."""
        history = self.get_history()
        new_history = [h for h in history if h.get("id") != entry_id]
        if len(new_history) != len(history):
            with open(HISTORY_PATH, "w", encoding="utf-8") as f:
                json.dump(new_history, f, indent=2)
            return True
        return False

    def clear_history(self) -> bool:
        """Clears all saved generation history."""
        if HISTORY_PATH.exists():
            try:
                HISTORY_PATH.unlink()
            except Exception:
                pass
        return True

    def get_sample_resume(self) -> ResumeData:
        """Returns the generic sample resume."""
        if SAMPLE_RESUME_PATH.is_file():
            with open(SAMPLE_RESUME_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            return ResumeData.model_validate(data)
        
        return ResumeData(
            name="Sample Candidate",
            title="Senior Software Engineer",
            summary="Experienced engineer with background in distributed web systems.",
            experience=[],
            education=[],
            skills={"core": ["Python", "TypeScript", "Angular"]}
        )


resume_store = ResumeStore()
