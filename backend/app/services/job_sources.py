"""
Pluggable Job Source Adapters & Registry.
Supports built-in connectors (LinkedIn, Remotive, RemoteOK, Arbeitnow, Custom Career Portal)
and runtime/persisted registration of additional HTTPS job boards or ATS portals.
"""

import asyncio
import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from html import unescape
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.services.app_paths import get_app_data_dir
from backend.app.services.credential_vault import credential_vault, validate_public_https_url

DATA_DIR = get_app_data_dir()
CUSTOM_SOURCES_PATH = DATA_DIR / "job_sources_config.json"


def _strip_html(raw_html: str) -> str:
    text = re.sub(r"<(br|p|li|div|h[1-6])[^>]*>", "\n", raw_html or "", flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


@dataclass
class JobSearchRequirements:
    keywords: str = ""
    role: str = ""
    location: str = ""
    remote_only: bool = False
    experience_level: str = ""
    min_match_score: int = 0
    max_per_source: int = 8
    target_url: str = ""


@dataclass
class DiscoveredJob:
    id: str
    source_id: str
    source_name: str
    title: str
    company: str
    location: str
    url: str
    description: str = ""
    snippet: str = ""
    easy_apply: bool = False
    remote: bool = False
    posted_at: str = ""
    salary: str = ""
    tags: List[str] = field(default_factory=list)
    needs_full_extraction: bool = True
    match_score: int = 0
    direct_matches: List[str] = field(default_factory=list)
    missing_skills: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source_id": self.source_id,
            "source_name": self.source_name,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "url": self.url,
            "description": self.description,
            "snippet": self.snippet,
            "easy_apply": self.easy_apply,
            "remote": self.remote,
            "posted_at": self.posted_at,
            "salary": self.salary,
            "tags": self.tags,
            "needs_full_extraction": self.needs_full_extraction,
            "match_score": self.match_score,
            "direct_matches": self.direct_matches,
            "missing_skills": self.missing_skills,
        }


class JobSourcePlugin:
    """Base interface for pluggable job discovery adapters."""

    source_id: str = "base"
    display_name: str = "Base Job Source"
    base_url: str = "https://example.com"
    requires_auth: bool = False
    supports_easy_apply: bool = False
    uses_browser_navigator: bool = True
    is_custom: bool = False
    description: str = ""
    search_url_template: str = ""

    def metadata(self) -> Dict[str, Any]:
        cred = credential_vault.get_credential_status(self.source_id)
        return {
            "source_id": self.source_id,
            "display_name": self.display_name,
            "base_url": self.base_url,
            "requires_auth": self.requires_auth,
            "supports_easy_apply": self.supports_easy_apply,
            "uses_browser_navigator": self.uses_browser_navigator,
            "is_custom": self.is_custom,
            "description": self.description,
            "search_url_template": self.search_url_template,
            "has_saved_credentials": cred["has_saved_credentials"],
            "username_masked": cred["username_masked"],
        }

    def build_search_url(self, req: JobSearchRequirements) -> str:
        query_str = " ".join(p for p in [req.role, req.keywords] if p).strip() or "Frontend Engineer"
        loc_str = req.location.strip()
        if self.search_url_template:
            url = self.search_url_template.replace("{query}", urllib.parse.quote(query_str))
            url = url.replace("{location}", urllib.parse.quote(loc_str))
            return url
        return self.base_url

    async def fetch_jobs_fast_api(self, req: JobSearchRequirements) -> Optional[List[DiscoveredJob]]:
        """Optional fast structured API path; return None to delegate to UI Navigator Browser Agent."""
        return None


class LinkedInJobSource(JobSourcePlugin):
    source_id = "linkedin"
    display_name = "LinkedIn Jobs"
    base_url = "https://www.linkedin.com/jobs"
    requires_auth = False
    supports_easy_apply = True
    uses_browser_navigator = True
    description = "Searches LinkedIn job listings; navigates UI with Playwright and handles authwall sign-in if credentials are provided."
    search_url_template = "https://www.linkedin.com/jobs/search/?keywords={query}&location={location}"

    def build_search_url(self, req: JobSearchRequirements) -> str:
        clean_role = req.role.strip()
        skill_tokens = [s.strip() for s in re.split(r"[,;]+", req.keywords or "") if s.strip()]
        query_str = clean_role or " ".join(skill_tokens[:2]) or "Frontend Engineer"
        loc_tokens = [l.strip() for l in re.split(r"[,;|]+", req.location or "") if l.strip()]
        params: Dict[str, str] = {"keywords": query_str}
        if loc_tokens:
            params["location"] = loc_tokens[0]
        if req.remote_only:
            params["f_WT"] = "2"
        return f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?{urllib.parse.urlencode(params)}"

    def build_search_urls(self, req: JobSearchRequirements) -> List[str]:
        """Builds clean per-location guest search URLs so comma-separated locations never return 0."""
        clean_role = req.role.strip()
        skill_tokens = [s.strip() for s in re.split(r"[,;]+", req.keywords or "") if s.strip()]
        query_str = clean_role or " ".join(skill_tokens[:2]) or "Frontend Engineer"
        loc_tokens = [l.strip() for l in re.split(r"[,;|]+", req.location or "") if l.strip()]
        if not loc_tokens:
            loc_tokens = [""]
        urls: List[str] = []
        for loc in loc_tokens[:3]:
            params: Dict[str, str] = {"keywords": query_str}
            if loc:
                params["location"] = loc
            if req.remote_only:
                params["f_WT"] = "2"
            urls.append(f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?{urllib.parse.urlencode(params)}")
        return urls


class RemotiveJobSource(JobSourcePlugin):
    source_id = "remotive"
    display_name = "Remotive Remote Jobs"
    base_url = "https://remotive.com"
    requires_auth = False
    supports_easy_apply = False
    uses_browser_navigator = False
    description = "Public remote engineering & tech job board with complete structured descriptions."

    async def fetch_jobs_fast_api(self, req: JobSearchRequirements) -> Optional[List[DiscoveredJob]]:
        terms = [
            w.lower()
            for w in re.split(r"[\s,;]+", f"{req.role} {req.keywords}")
            if len(w) >= 2 and w.lower() not in {"senior", "lead", "staff", "junior", "developer", "engineer"}
        ]
        # Prefer concrete technical skill/role tokens >=3 chars rather than vague 'ai'
        search_terms = [t for t in terms if len(t) >= 3]
        search_param = urllib.parse.quote(search_terms[0]) if search_terms else ""
        url = f"https://remotive.com/api/remote-jobs?category=software-dev&limit={min(40, max(15, req.max_per_source * 5))}"
        if search_param:
            url += f"&search={search_param}"

        def _fetch():
            r = urllib.request.Request(url, headers={"User-Agent": "ResumeArchitectJobAgent/1.0"})
            with urllib.request.urlopen(r, timeout=8) as resp:
                return json.loads(resp.read().decode("utf-8"))

        try:
            data = await asyncio.to_thread(_fetch)
            jobs_out: List[DiscoveredJob] = []
            for item in (data.get("jobs") or []):
                title_str = str(item.get("title") or "").strip()
                cat_str = str(item.get("category") or "").strip().lower()
                if cat_str and not any(c in cat_str for c in ("software", "dev", "engineer", "qa", "data", "product", "design")):
                    continue
                hay = " ".join([
                    title_str,
                    str(item.get("company_name") or ""),
                    cat_str,
                    " ".join(str(t) for t in (item.get("tags") or [])),
                    str(item.get("description") or "")[:500],
                ]).lower()
                if terms and not any(re.search(rf"\b{re.escape(t)}\b", hay) for t in terms):
                    continue
                desc = _strip_html(str(item.get("description") or ""))
                jobs_out.append(
                    DiscoveredJob(
                        id=f"remotive_{item.get('id')}",
                        source_id=self.source_id,
                        source_name=self.display_name,
                        title=str(item.get("title") or "").strip(),
                        company=str(item.get("company_name") or "").strip(),
                        location=str(item.get("candidate_required_location") or "Remote").strip(),
                        url=str(item.get("url") or "").strip(),
                        description=desc,
                        snippet=desc[:260],
                        remote=True,
                        posted_at=str(item.get("publication_date") or "")[:10],
                        salary=str(item.get("salary") or "").strip(),
                        tags=[str(t) for t in (item.get("tags") or [])[:8]],
                        needs_full_extraction=len(desc) < 120,
                    )
                )
                if len(jobs_out) >= req.max_per_source:
                    break
            return jobs_out
        except Exception:
            return []


class RemoteOKJobSource(JobSourcePlugin):
    source_id = "remoteok"
    display_name = "RemoteOK Tech"
    base_url = "https://remoteok.com"
    requires_auth = False
    supports_easy_apply = False
    uses_browser_navigator = False
    description = "Remote software engineering feed with direct apply URLs and full role specs."

    async def fetch_jobs_fast_api(self, req: JobSearchRequirements) -> Optional[List[DiscoveredJob]]:
        def _fetch():
            r = urllib.request.Request(
                "https://remoteok.com/api",
                headers={"User-Agent": "ResumeArchitectJobAgent/1.0"},
            )
            with urllib.request.urlopen(r, timeout=8) as resp:
                return json.loads(resp.read().decode("utf-8"))

        try:
            raw_list = await asyncio.to_thread(_fetch)
            terms = [
                w.lower()
                for w in re.split(r"[\s,;]+", f"{req.role} {req.keywords}")
                if len(w) >= 2
            ]
            jobs_out: List[DiscoveredJob] = []
            for item in raw_list:
                if not isinstance(item, dict) or not item.get("position"):
                    continue
                hay = " ".join([
                    str(item.get("position") or ""),
                    str(item.get("company") or ""),
                    " ".join(str(t) for t in (item.get("tags") or [])),
                    str(item.get("description") or "")[:400],
                ]).lower()
                if terms and not any(re.search(rf"\b{re.escape(t)}\b", hay) for t in terms):
                    continue
                desc = _strip_html(str(item.get("description") or ""))
                jobs_out.append(
                    DiscoveredJob(
                        id=f"remoteok_{item.get('id')}",
                        source_id=self.source_id,
                        source_name=self.display_name,
                        title=str(item.get("position") or "").strip(),
                        company=str(item.get("company") or "").strip(),
                        location=str(item.get("location") or "Remote").strip() or "Remote",
                        url=str(item.get("url") or item.get("apply_url") or "").strip(),
                        description=desc,
                        snippet=desc[:260],
                        remote=True,
                        posted_at=str(item.get("date") or "")[:10],
                        tags=[str(t) for t in (item.get("tags") or [])[:8]],
                        needs_full_extraction=len(desc) < 120,
                    )
                )
                if len(jobs_out) >= req.max_per_source:
                    break
            return jobs_out
        except Exception:
            return []


class ArbeitnowJobSource(JobSourcePlugin):
    source_id = "arbeitnow"
    display_name = "Arbeitnow (EU / Remote)"
    base_url = "https://www.arbeitnow.com"
    requires_auth = False
    supports_easy_apply = False
    uses_browser_navigator = False
    description = "European & remote engineering job board (strong coverage for NL/DE/EU software roles)."

    async def fetch_jobs_fast_api(self, req: JobSearchRequirements) -> Optional[List[DiscoveredJob]]:
        def _fetch():
            r = urllib.request.Request(
                "https://www.arbeitnow.com/api/job-board-api",
                headers={"User-Agent": "ResumeArchitectJobAgent/1.0"},
            )
            with urllib.request.urlopen(r, timeout=8) as resp:
                return json.loads(resp.read().decode("utf-8"))

        try:
            payload = await asyncio.to_thread(_fetch)
            terms = [
                w.lower()
                for w in re.split(r"[\s,;]+", f"{req.role} {req.keywords}")
                if len(w) >= 2
            ]
            jobs_out: List[DiscoveredJob] = []
            for item in (payload.get("data") or []):
                if not isinstance(item, dict):
                    continue
                hay = " ".join([
                    str(item.get("title") or ""),
                    str(item.get("company_name") or ""),
                    str(item.get("location") or ""),
                    " ".join(str(t) for t in (item.get("tags") or [])),
                ]).lower()
                if terms and not any(re.search(rf"\b{re.escape(t)}\b", hay) for t in terms):
                    continue
                desc = _strip_html(str(item.get("description") or ""))
                slug = str(item.get("slug") or len(jobs_out))
                jobs_out.append(
                    DiscoveredJob(
                        id=f"arbeitnow_{slug}",
                        source_id=self.source_id,
                        source_name=self.display_name,
                        title=str(item.get("title") or "").strip(),
                        company=str(item.get("company_name") or "").strip(),
                        location=str(item.get("location") or ("Remote" if item.get("remote") else "")).strip(),
                        url=str(item.get("url") or "").strip(),
                        description=desc,
                        snippet=desc[:260],
                        remote=bool(item.get("remote", False)),
                        tags=[str(t) for t in (item.get("tags") or [])[:8]],
                        needs_full_extraction=len(desc) < 120,
                    )
                )
                if len(jobs_out) >= req.max_per_source:
                    break
            return jobs_out
        except Exception:
            return []


class CustomPortalJobSource(JobSourcePlugin):
    """Dynamic adapter for any pluggable external job portal / company career page using AI UI navigation."""

    def __init__(
        self,
        source_id: str,
        display_name: str,
        base_url: str,
        search_url_template: str = "",
        requires_auth: bool = False,
        supports_easy_apply: bool = False,
        description: str = "",
        is_custom: bool = True,
    ) -> None:
        self.source_id = source_id
        self.display_name = display_name
        self.base_url = base_url
        self.search_url_template = search_url_template
        self.requires_auth = requires_auth
        self.supports_easy_apply = supports_easy_apply
        self.uses_browser_navigator = True
        self.is_custom = is_custom
        self.description = description or f"Pluggable AI UI-navigated connector for {display_name}."


class JobSourceRegistry:
    """Extensible registry managing built-in and user-plugged job board adapters."""

    def __init__(self) -> None:
        self._builtins: Dict[str, JobSourcePlugin] = {}
        self._register_builtin(LinkedInJobSource())
        self._register_builtin(RemotiveJobSource())
        self._register_builtin(RemoteOKJobSource())
        self._register_builtin(ArbeitnowJobSource())
        self._register_builtin(
            CustomPortalJobSource(
                source_id="custom_portal",
                display_name="Connected Career Site (UI Agent)",
                base_url="https://news.ycombinator.com/jobs",
                search_url_template="",
                requires_auth=False,
                description="Paste any HTTPS job board or company careers URL; AI UI Navigator inspects and extracts listings.",
                is_custom=False,
            )
        )

    def _register_builtin(self, plugin: JobSourcePlugin) -> None:
        self._builtins[plugin.source_id] = plugin

    @staticmethod
    def _load_custom_configs() -> List[Dict[str, Any]]:
        if not CUSTOM_SOURCES_PATH.is_file():
            return []
        try:
            data = json.loads(CUSTOM_SOURCES_PATH.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    @staticmethod
    def _save_custom_configs(items: List[Dict[str, Any]]) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        CUSTOM_SOURCES_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")

    def _all_plugins(self) -> Dict[str, JobSourcePlugin]:
        plugins = dict(self._builtins)
        for cfg in self._load_custom_configs():
            sid = str(cfg.get("source_id") or "").strip()
            if not sid:
                continue
            plugins[sid] = CustomPortalJobSource(
                source_id=sid,
                display_name=str(cfg.get("display_name") or sid),
                base_url=str(cfg.get("base_url") or ""),
                search_url_template=str(cfg.get("search_url_template") or ""),
                requires_auth=bool(cfg.get("requires_auth", False)),
                supports_easy_apply=bool(cfg.get("supports_easy_apply", False)),
                description=str(cfg.get("description") or ""),
                is_custom=True,
            )
        return plugins

    def get(self, source_id: str) -> Optional[JobSourcePlugin]:
        return self._all_plugins().get((source_id or "").strip().lower())

    def list_sources(self) -> List[Dict[str, Any]]:
        return [p.metadata() for p in self._all_plugins().values()]

    def register_custom_source(
        self,
        display_name: str,
        base_url: str,
        search_url_template: str = "",
        requires_auth: bool = False,
        supports_easy_apply: bool = False,
        description: str = "",
        source_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        ok, msg = validate_public_https_url(base_url)
        if not ok:
            raise ValueError(msg)
        if search_url_template:
            probe = search_url_template.replace("{query}", "test").replace("{location}", "remote")
            ok_tpl, msg_tpl = validate_public_https_url(probe)
            if not ok_tpl:
                raise ValueError(f"Invalid search_url_template: {msg_tpl}")

        raw_id = source_id or re.sub(r"[^a-z0-9]+", "_", display_name.lower()).strip("_")
        sid = raw_id[:36] or "custom_board"
        if sid in self._builtins:
            sid = f"custom_{sid}"

        configs = [c for c in self._load_custom_configs() if c.get("source_id") != sid]
        entry = {
            "source_id": sid,
            "display_name": display_name.strip(),
            "base_url": base_url.strip(),
            "search_url_template": search_url_template.strip(),
            "requires_auth": bool(requires_auth),
            "supports_easy_apply": bool(supports_easy_apply),
            "description": description.strip(),
        }
        configs.append(entry)
        self._save_custom_configs(configs)
        plugin = self.get(sid)
        return plugin.metadata() if plugin else entry

    def remove_custom_source(self, source_id: str) -> bool:
        sid = (source_id or "").strip().lower()
        configs = self._load_custom_configs()
        filtered = [c for c in configs if str(c.get("source_id") or "").lower() != sid]
        if len(filtered) == len(configs):
            return False
        self._save_custom_configs(filtered)
        credential_vault.delete_credentials(sid)
        return True


job_source_registry = JobSourceRegistry()
