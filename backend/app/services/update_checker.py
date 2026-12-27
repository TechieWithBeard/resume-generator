"""
In-App Version & Release Update Checker.
Compares the installed VERSION (SemVer) against published GitHub Releases over HTTPS
so already-installed desktop or local instances notify the user when a newer version ships.
"""

import asyncio
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from backend.app.services.app_paths import get_bundled_root

DEFAULT_UPDATE_REPO = "TechieWithBeard/resume-generator"
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")

_CACHE_TTL_SECONDS = 900  # 15 minutes
_cached_result: Optional[Dict[str, Any]] = None
_cached_at: float = 0.0


def get_current_version() -> str:
    """Reads the installed SemVer from the bundled VERSION file."""
    try:
        version_file = get_bundled_root() / "VERSION"
        if version_file.is_file():
            ver = version_file.read_text(encoding="utf-8").strip().lstrip("v")
            if ver:
                return ver
    except Exception:
        pass
    return "1.0.0"


def parse_semver(raw: str) -> Tuple[int, int, int, int, str]:
    """
    Parses SemVer strings into a comparable tuple:
    (major, minor, patch, is_stable_flag, prerelease_str)
    Per SemVer 2.0.0, a stable release (is_stable_flag=1) sorts higher than
    a prerelease (is_stable_flag=0) of the same major.minor.patch.
    """
    m = _SEMVER_RE.match((raw or "").strip())
    if not m:
        return (0, 0, 0, 0, "")
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    pre = m.group(4) or ""
    return (major, minor, patch, 0 if pre else 1, pre)


def is_newer_version(latest: str, current: str) -> bool:
    """Returns True strictly when latest SemVer > current SemVer."""
    return parse_semver(latest) > parse_semver(current)


def _resolve_repo_slug() -> str:
    raw = (os.getenv("RESUME_ARCHITECT_UPDATE_REPO") or DEFAULT_UPDATE_REPO).strip()
    if not _REPO_RE.match(raw):
        return DEFAULT_UPDATE_REPO
    return raw


def _fetch_latest_release_sync(repo: str) -> Dict[str, Any]:
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"ResumeArchitect/{get_current_version()}",
        },
    )
    with urllib.request.urlopen(req, timeout=4.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


async def check_for_updates(force: bool = False) -> Dict[str, Any]:
    """
    Checks GitHub Releases for a newer version without raising on offline/404 state.
    Returns structured status consumed by the desktop header indicator and settings drawer.
    """
    global _cached_result, _cached_at

    current = get_current_version()
    now_monotonic = time.monotonic()
    if not force and _cached_result and (now_monotonic - _cached_at) < _CACHE_TTL_SECONDS:
        return {**_cached_result, "cached": True}

    repo = _resolve_repo_slug()
    checked_at = datetime.now(timezone.utc).isoformat()
    base_payload: Dict[str, Any] = {
        "success": True,
        "repository": repo,
        "current_version": current,
        "latest_version": current,
        "update_available": False,
        "release_url": f"https://github.com/{repo}/releases",
        "release_name": "",
        "published_at": "",
        "notes_preview": "",
        "download_assets": [],
        "checked_at": checked_at,
        "cached": False,
    }

    try:
        data = await asyncio.to_thread(_fetch_latest_release_sync, repo)
        tag = str(data.get("tag_name") or "").strip()
        latest_clean = tag.lstrip("v") or current
        update_available = bool(
            _SEMVER_RE.match(tag)
            and not bool(data.get("draft"))
            and is_newer_version(latest_clean, current)
        )
        assets: List[Dict[str, Any]] = []
        for asset in (data.get("assets") or [])[:8]:
            dl_url = str(asset.get("browser_download_url") or "")
            if dl_url.startswith("https://"):
                size_bytes = int(asset.get("size") or 0)
                assets.append({
                    "name": str(asset.get("name") or ""),
                    "url": dl_url,
                    "size_mb": round(size_bytes / (1024 * 1024), 1) if size_bytes else 0.0,
                })

        body_preview = str(data.get("body") or "").strip()
        if len(body_preview) > 420:
            body_preview = body_preview[:417] + "..."

        result = {
            **base_payload,
            "status": "update_available" if update_available else "up_to_date",
            "latest_version": latest_clean,
            "update_available": update_available,
            "release_url": str(data.get("html_url") or base_payload["release_url"]),
            "release_name": str(data.get("name") or tag or f"v{latest_clean}"),
            "published_at": str(data.get("published_at") or ""),
            "notes_preview": body_preview,
            "download_assets": assets,
        }
        _cached_result = result
        _cached_at = now_monotonic
        return result
    except urllib.error.HTTPError as http_err:
        status_note = "no_published_releases" if http_err.code == 404 else f"http_{http_err.code}"
        return {**base_payload, "status": status_note}
    except Exception as err:
        return {
            **base_payload,
            "status": "offline_or_unreachable",
            "error": str(err)[:120],
        }
