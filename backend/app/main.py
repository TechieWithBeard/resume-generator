"""
ASGI Application Server for AI-Powered Resume Generator.
Provides high-performance async endpoints, CORS handling, and real-time SSE streaming.
Engineered to run natively on Uvicorn with zero brittle external framework dependencies.
"""

import asyncio
import base64
import email
import hmac
import json
import os
import urllib.parse
from typing import Any, Dict, Optional

from backend.app.models.resume import (
    JobInput,
    LLMConfig,
    RenderRequest,
    ResumeData,
    StreamRequest,
    TemplateConfig,
)
from backend.app.services.app_paths import get_bundled_root, run_security_audit
from backend.app.services.update_checker import check_for_updates, get_current_version
from backend.app.services.generator_chain import generator_chain
from backend.app.services.linkedin_extractor import linkedin_extractor
from backend.app.services.resume_parser import resume_parser
from backend.app.services.resume_score_checker import resume_score_checker
from backend.app.services.resume_store import resume_store
from backend.app.services.template_engine import template_engine


def _get_header(scope, name: bytes) -> str:
    for k, v in scope.get("headers") or []:
        if k.lower() == name:
            return v.decode("latin-1")
    return ""


def _resolve_cors_origin(origin: str) -> Optional[bytes]:
    """Restricts cross-origin access to local desktop/dev origins only."""
    clean = (origin or "").strip()
    if not clean:
        return None
    if clean in ("app://resume-architect", "file://"):
        return clean.encode("ascii")
    try:
        parsed = urllib.parse.urlparse(clean)
        if parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in ("localhost", "127.0.0.1", "[::1]", "::1"):
            return clean.encode("ascii")
    except Exception:
        return None
    return None


def _wrap_secure_send(scope, raw_send):
    """Wraps ASGI send to enforce local-only CORS and security response headers."""
    allowed_origin = _resolve_cors_origin(_get_header(scope, b"origin"))

    async def secure_send(message):
        if message.get("type") == "http.response.start":
            filtered = [
                (k, v)
                for (k, v) in (message.get("headers") or [])
                if k.lower() not in (
                    b"access-control-allow-origin",
                    b"x-content-type-options",
                    b"referrer-policy",
                    b"x-frame-options",
                )
            ]
            if allowed_origin is not None:
                filtered.append((b"access-control-allow-origin", allowed_origin))
                filtered.append((b"vary", b"Origin"))
            filtered.append((b"x-content-type-options", b"nosniff"))
            filtered.append((b"referrer-policy", b"no-referrer"))
            filtered.append((b"x-frame-options", b"SAMEORIGIN"))
            message = {**message, "headers": filtered}
        await raw_send(message)

    return secure_send


async def read_body(receive) -> bytes:
    """Reads complete ASGI request body."""
    body = b""
    more_body = True
    while more_body:
        message = await receive()
        body += message.get("body", b"")
        more_body = message.get("more_body", False)
    return body

Tuple_Response = tuple[int, list[tuple[bytes, bytes]], bytes]


def send_json(data: Any, status: int = 200) -> Tuple_Response:
    """Helper to prepare JSON response headers and body."""
    body_bytes = json.dumps(data).encode("utf-8")
    headers = [
        (b"content-type", b"application/json; charset=utf-8"),
        (b"content-length", str(len(body_bytes)).encode("ascii")),
        (b"access-control-allow-methods", b"GET, POST, PUT, DELETE, OPTIONS"),
        (b"access-control-allow-headers", b"Content-Type, X-App-Token"),
    ]
    return status, headers, body_bytes


def send_html(html_str: str, status: int = 200) -> Tuple_Response:
    """Helper to prepare HTML response."""
    body_bytes = html_str.encode("utf-8")
    headers = [
        (b"content-type", b"text/html; charset=utf-8"),
        (b"content-length", str(len(body_bytes)).encode("ascii")),
    ]
    return status, headers, body_bytes


async def app(scope, receive, raw_send):
    """Main ASGI application handler."""
    if scope["type"] != "http":
        return

    send = _wrap_secure_send(scope, raw_send)
    path = scope.get("path", "")
    method = scope.get("method", "GET").upper()

    # Handle CORS preflight
    if method == "OPTIONS":
        headers = [
            (b"access-control-allow-methods", b"GET, POST, PUT, DELETE, OPTIONS"),
            (b"access-control-allow-headers", b"Content-Type, X-App-Token"),
            (b"access-control-max-age", b"600"),
            (b"content-length", b"0"),
        ]
        await send({"type": "http.response.start", "status": 204, "headers": headers})
        await send({"type": "http.response.body", "body": b""})
        return

    # Enforce per-launch Desktop Session Token when RESUME_ARCHITECT_APP_TOKEN is configured
    expected_app_token = (os.getenv("RESUME_ARCHITECT_APP_TOKEN") or "").strip()
    if expected_app_token and path.startswith("/api/") and path != "/api/health":
        supplied_token = _get_header(scope, b"x-app-token").strip()
        if not supplied_token or not hmac.compare_digest(supplied_token, expected_app_token):
            status, headers, body = send_json(
                {"success": False, "error": "Unauthorized: missing or invalid X-App-Token desktop session token."},
                status=401,
            )
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return

    # Route: GET /api/health
    if path == "/api/health" and method == "GET":
        has_openai = bool(os.getenv("OPENAI_API_KEY"))
        status, headers, body = send_json({
            "status": "healthy",
            "server": "AI Resume Generator ASGI Engine",
            "version": get_current_version(),
            "desktop_token_required": bool(expected_app_token),
            "providers": {
                "ollama": "available (local default http://localhost:11434)",
                "openai": "available" if has_openai else "unconfigured (provide key)",
                "heuristic": "active (high-precision zero-config engine)",
            },
        })
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/updates/check
    if path == "/api/updates/check" and method == "GET":
        query_str = scope.get("query_string", b"").decode("utf-8")
        params = urllib.parse.parse_qs(query_str)
        force = str(params.get("force", ["0"])[0]).lower() in ("1", "true", "yes")
        update_info = await check_for_updates(force=force)
        status, headers, body = send_json(update_info)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/security/audit
    if path == "/api/security/audit" and method == "GET":
        audit = run_security_audit()
        status, headers, body = send_json({"success": True, **audit})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET/PUT /api/agents/config (Per-agent settings + encrypted provider API keys)
    if path == "/api/agents/config" and method == "GET":
        from backend.app.services.agent_config import agent_config_store

        status, headers, body = send_json({"success": True, "config": agent_config_store.get_config()})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    if path == "/api/agents/config" and method == "PUT":
        from backend.app.services.agent_config import agent_config_store

        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        try:
            saved_cfg = agent_config_store.save_config(data)
            status, headers, body = send_json({"success": True, "config": saved_cfg})
        except ValueError as ve:
            status, headers, body = send_json({"success": False, "error": str(ve)}, status=400)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/models/local (Discover installed Ollama models + recommended catalog)
    if path == "/api/models/local" and method == "GET":
        from backend.app.services.agent_config import agent_config_store

        query_str = scope.get("query_string", b"").decode("utf-8")
        params = urllib.parse.parse_qs(query_str)
        base_url = (params.get("base_url", [None])[0] or "").strip() or None
        try:
            res = await agent_config_store.list_local_models(base_url=base_url)
            status, headers, body = send_json({"success": True, **res})
        except ValueError as ve:
            status, headers, body = send_json({"success": False, "error": str(ve)}, status=400)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/models/pull (Pull local Ollama model locally)
    if path == "/api/models/pull" and method == "POST":
        from backend.app.services.agent_config import agent_config_store

        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        model_name = str(data.get("model") or "").strip()
        base_url = str(data.get("base_url") or "").strip() or None
        try:
            res = await agent_config_store.pull_local_model(model_name=model_name, base_url=base_url)
            status_code = 200 if res.get("success") else 502
            status, headers, body = send_json(res, status=status_code)
        except ValueError as ve:
            status, headers, body = send_json({"success": False, "error": str(ve)}, status=400)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/resume/base
    if path == "/api/resume/base" and method == "GET":
        base_res = resume_store.get_base_resume()
        status, headers, body = send_json(base_res.model_dump())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: PUT /api/resume/base
    if path == "/api/resume/base" and method == "PUT":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8"))
        res_model = ResumeData.model_validate(data)
        saved = resume_store.save_base_resume(res_model)
        status, headers, body = send_json(saved.model_dump())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/resume/reset
    if path == "/api/resume/reset" and method == "POST":
        res_model = resume_store.reset_to_default()
        status, headers, body = send_json(res_model.model_dump())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/resume/rephrase-bullet (AI-rephrases a draft experience bullet point)
    if path == "/api/resume/rephrase-bullet" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        bullet_text = str(data.get("text") or "").strip()
        if not bullet_text:
            status, headers, body = send_json({"success": False, "error": "Bullet text is required."}, status=400)
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return
        role = str(data.get("role") or "").strip()
        company = str(data.get("company") or "").strip()
        llm_cfg_data = data.get("llm_config")
        cfg = LLMConfig.model_validate(llm_cfg_data) if llm_cfg_data else None

        result = await generator_chain.rephrase_bullet(
            text=bullet_text,
            role=role,
            company=company,
            config=cfg,
        )
        status, headers, body = send_json(result)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/resume/skill-components (Auto-fills technical components & task description for a skill)
    if path == "/api/resume/skill-components" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        skill = str(data.get("skill") or "").strip()
        if not skill:
            status, headers, body = send_json({"success": False, "error": "Skill name is required."}, status=400)
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return
        llm_cfg_data = data.get("llm_config")
        cfg = LLMConfig.model_validate(llm_cfg_data) if llm_cfg_data else None
        result = await generator_chain.generate_skill_components(
            skill=skill,
            role=str(data.get("role") or "").strip(),
            company=str(data.get("company") or "").strip(),
            existing_highlights=data.get("existing_highlights") or [],
            existing_technologies=data.get("existing_technologies") or [],
            config=cfg,
            confirm_spelling=bool(data.get("confirm_spelling", False)),
            check_only=bool(data.get("check_only", False)),
            use_browser_research=bool(data.get("use_browser_research", True)),
            force_browser_research=bool(data.get("force_browser_research", False)),
        )
        status, headers, body = send_json(result)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/research/browser (Playwright + Chrome web research tool for skills/jobs/companies)
    if path == "/api/research/browser" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        query = str(data.get("query") or "").strip()
        url = str(data.get("url") or "").strip() or None
        mode = str(data.get("mode") or "skill").strip().lower()
        if not query and not url:
            status, headers, body = send_json({"success": False, "error": "Research query or URL is required."}, status=400)
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return

        from backend.app.services.browser_research import browser_research_tool

        if mode == "skill":
            res = await browser_research_tool.research_skill(
                skill=query,
                role=str(data.get("role") or "").strip(),
                company=str(data.get("company") or "").strip(),
            )
        else:
            res = await browser_research_tool.research_job_or_company(
                query=query,
                company=str(data.get("company") or "").strip(),
                role=str(data.get("role") or "").strip(),
                url=url,
            )
        status, headers, body = send_json(res)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET/POST/DELETE /api/jobs/sources (Pluggable Job Source Registry)
    if path == "/api/jobs/sources" and method == "GET":
        from backend.app.services.job_sources import job_source_registry

        sources = job_source_registry.list_sources()
        status, headers, body = send_json({"success": True, "sources": sources})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    if path == "/api/jobs/sources" and method == "POST":
        from backend.app.services.job_sources import job_source_registry

        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        try:
            created = job_source_registry.register_custom_source(
                display_name=str(data.get("display_name") or "").strip(),
                base_url=str(data.get("base_url") or "").strip(),
                search_url_template=str(data.get("search_url_template") or "").strip(),
                requires_auth=bool(data.get("requires_auth", False)),
                supports_easy_apply=bool(data.get("supports_easy_apply", False)),
                description=str(data.get("description") or "").strip(),
                source_id=str(data.get("source_id") or "").strip() or None,
            )
            status, headers, body = send_json({"success": True, "source": created})
        except ValueError as ve:
            status, headers, body = send_json({"success": False, "error": str(ve)}, status=400)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    if path == "/api/jobs/sources" and method == "DELETE":
        from backend.app.services.job_sources import job_source_registry

        query_str = scope.get("query_string", b"").decode("utf-8")
        params = urllib.parse.parse_qs(query_str)
        source_id = params.get("id", [None])[0]
        if not source_id:
            raw = await read_body(receive)
            if raw:
                try:
                    source_id = json.loads(raw.decode("utf-8")).get("source_id")
                except Exception:
                    pass
        removed = job_source_registry.remove_custom_source(str(source_id or ""))
        status, headers, body = send_json({"success": removed, "removed_id": source_id})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET/POST/DELETE /api/jobs/credentials (Encrypted Credential Vault — never returns secrets)
    if path == "/api/jobs/credentials" and method == "GET":
        from backend.app.services.credential_vault import credential_vault

        status, headers, body = send_json({"success": True, "credentials": credential_vault.list_statuses()})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    if path == "/api/jobs/credentials" and method == "POST":
        from backend.app.services.credential_vault import credential_vault

        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        try:
            saved_status = credential_vault.save_credentials(
                source_id=str(data.get("source_id") or "").strip(),
                username=str(data.get("username") or "").strip(),
                password=str(data.get("password") or ""),
                consent_to_save=bool(data.get("consent_to_save", False)),
            )
            status, headers, body = send_json({"success": True, "status": saved_status})
        except ValueError as ve:
            status, headers, body = send_json({"success": False, "error": str(ve)}, status=400)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    if path == "/api/jobs/credentials" and method == "DELETE":
        from backend.app.services.credential_vault import credential_vault

        query_str = scope.get("query_string", b"").decode("utf-8")
        params = urllib.parse.parse_qs(query_str)
        source_id = params.get("source_id", [None])[0]
        removed = credential_vault.delete_credentials(str(source_id or ""))
        status, headers, body = send_json({"success": removed, "source_id": source_id})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/jobs/search (Pluggable Multi-Source Discovery + AI UI Navigator + Filter)
    if path == "/api/jobs/search" and method == "POST":
        from backend.app.services.job_automation_agent import job_automation_agent

        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        llm_cfg_data = data.get("llm_config")
        cfg = LLMConfig.model_validate(llm_cfg_data) if llm_cfg_data else None
        base_res_data = data.get("base_resume")
        base_res = ResumeData.model_validate(base_res_data) if base_res_data else None

        res = await job_automation_agent.search_and_filter_jobs(
            requirements=data.get("requirements") or {},
            source_ids=data.get("source_ids"),
            credentials_input=data.get("credentials"),
            base_resume=base_res,
            config=cfg,
        )
        status, headers, body = send_json(res)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/jobs/extract (Extracts complete JD from selected URL for Tailored Resume creation)
    if path == "/api/jobs/extract" and method == "POST":
        from backend.app.services.job_automation_agent import job_automation_agent

        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        url = str(data.get("url") or "").strip()
        if not url and not str(data.get("existing_description") or "").strip():
            status, headers, body = send_json({"success": False, "error": "Job URL or description is required."}, status=400)
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return

        llm_cfg_data = data.get("llm_config")
        cfg = LLMConfig.model_validate(llm_cfg_data) if llm_cfg_data else None
        res = await job_automation_agent.extract_full_job_content(
            url=url,
            source_id=str(data.get("source_id") or "").strip(),
            title_hint=str(data.get("title") or "").strip(),
            company_hint=str(data.get("company") or "").strip(),
            location_hint=str(data.get("location") or "").strip(),
            existing_description=str(data.get("existing_description") or "").strip(),
            credentials_input=data.get("credentials"),
            config=cfg,
        )
        status_code = 200 if (res.get("success") or res.get("needs_credentials") or res.get("challenge_detected")) else 400
        status, headers, body = send_json(res, status=status_code)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/observability/tokens (Returns execution token consumption summary & logs)
    if path == "/api/observability/tokens" and method == "GET":
        from backend.app.services.token_observability import token_observability

        status, headers, body = send_json(token_observability.get_summary())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: DELETE /api/observability/tokens (Clears stored token observability history)
    if path == "/api/observability/tokens" and method == "DELETE":
        from backend.app.services.token_observability import token_observability

        status, headers, body = send_json(token_observability.clear())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/resume/format-company (AI-reformats a company section with before/after diff)
    if path == "/api/resume/format-company" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        llm_cfg_data = data.get("llm_config")
        cfg = LLMConfig.model_validate(llm_cfg_data) if llm_cfg_data else None
        result = await generator_chain.format_company_section(
            role=str(data.get("role") or "").strip(),
            company=str(data.get("company") or "").strip(),
            period=str(data.get("period") or "").strip(),
            location=str(data.get("location") or "").strip(),
            scope=str(data.get("scope") or "").strip(),
            highlights=data.get("highlights") or [],
            technologies=data.get("technologies") or [],
            skill_descriptions=data.get("skill_descriptions") or {},
            config=cfg,
        )
        status_code = 200 if result.get("success") else 400
        status, headers, body = send_json(result, status=status_code)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/resume/upload (Ingests PDF, DOCX, TXT, MD, JSON resumes)
    if path == "/api/resume/upload" and method == "POST":
        raw = await read_body(receive)
        headers_dict = {k.lower(): v for k, v in scope.get("headers", [])}
        ct = headers_dict.get(b"content-type", b"").decode("latin-1")

        file_bytes = b""
        filename = "uploaded_resume.txt"
        auto_save = False
        llm_config = LLMConfig(provider="auto")

        if "multipart/form-data" in ct:
            try:
                raw_header = f"Content-Type: {ct}\r\n\r\n".encode("latin-1")
                msg = email.message_from_bytes(raw_header + raw)
                for part in msg.walk():
                    fn = part.get_filename()
                    if fn:
                        filename = fn
                        file_bytes = part.get_payload(decode=True) or b""
                        break
                    if part.get_param("name", header="content-disposition") == "save":
                        auto_save = (part.get_payload(decode=True) or b"").decode("utf-8").lower() in ("true", "1")
            except Exception as e:
                status, headers, body = send_json({"success": False, "error": f"Failed to parse multipart upload: {e}"}, status=400)
                await send({"type": "http.response.start", "status": status, "headers": headers})
                await send({"type": "http.response.body", "body": body})
                return
        else:
            try:
                data = json.loads(raw.decode("utf-8"))
                filename = data.get("filename", "resume.txt")
                auto_save = bool(data.get("save", False))
                llm_cfg_data = data.get("llm_config")
                if llm_cfg_data:
                    llm_config = LLMConfig.model_validate(llm_cfg_data)

                if "file_data" in data and data["file_data"]:
                    b64_str = str(data["file_data"])
                    if "," in b64_str:
                        b64_str = b64_str.split(",", 1)[1]
                    file_bytes = base64.b64decode(b64_str)
                elif "raw_text" in data and data["raw_text"]:
                    file_bytes = str(data["raw_text"]).encode("utf-8")
            except Exception as e:
                status, headers, body = send_json({"success": False, "error": f"Failed to decode upload payload: {e}"}, status=400)
                await send({"type": "http.response.start", "status": status, "headers": headers})
                await send({"type": "http.response.body", "body": body})
                return

        if not file_bytes:
            status, headers, body = send_json({"success": False, "error": "No file content or data received."}, status=400)
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return

        try:
            from backend.app.services.content_screening import content_screening_agent

            parsed_resume, metadata = await resume_parser.parse_resume(file_bytes, filename, config=llm_config)
            parsed_resume, upload_safety, _ = await content_screening_agent.screen_resume_model(
                parsed_resume,
                operation="resume_upload",
                target=filename,
            )
            metadata["content_safety"] = upload_safety
            if auto_save:
                resume_store.save_base_resume(parsed_resume)
                metadata["saved_as_base"] = True

            status, headers, body = send_json({
                "success": True,
                "resume": parsed_resume.model_dump(),
                "metadata": metadata,
                "content_safety": upload_safety,
            })
        except Exception as err:
            status, headers, body = send_json({
                "success": False,
                "error": f"Extraction error: {str(err)}",
            }, status=422)

        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/templates
    if path == "/api/templates" and method == "GET":
        status, headers, body = send_json(template_engine.list_templates())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/template/config
    if path == "/api/template/config" and method == "GET":
        cfg = resume_store.get_template_config()
        status, headers, body = send_json(cfg.model_dump())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: PUT /api/template/config
    if path == "/api/template/config" and method == "PUT":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8"))
        cfg = TemplateConfig.model_validate(data)
        saved = resume_store.save_template_config(cfg)
        status, headers, body = send_json(saved.model_dump())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/render
    if path == "/api/render" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8"))
        req = RenderRequest.model_validate(data)
        resume_to_render = req.resume
        if any(getattr(e, "technologies", None) for e in (resume_to_render.experience or [])):
            from backend.app.services.stack_validator import stack_validator_agent

            llm = generator_chain._get_llm(LLMConfig(provider="auto"))
            resume_to_render, _ = await stack_validator_agent.validate_resume_stacks(
                resume_to_render, llm=llm, use_cache=True
            )
        html = template_engine.render(
            resume_to_render,
            template_id=req.template_id,
            highlight_diff=req.highlight_diff,
            base_resume=req.base_resume,
            config=req.template_config,
        )
        from backend.app.services.content_screening import content_screening_agent

        html, _, _ = content_screening_agent._scan_and_redact_text(html)
        status, headers, body = send_html(html)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/extract/linkedin
    if path == "/api/extract/linkedin" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8"))
        url = data.get("url", "")
        result = linkedin_extractor.extract_from_url(url)
        from backend.app.services.content_screening import content_screening_agent

        result, safety_report = content_screening_agent.screen_payload_sync(
            result,
            operation="linkedin_extract",
            target=url or "LinkedIn URL",
        )
        result["content_safety"] = safety_report
        status, headers, body = send_json(result)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/generate/preflight
    if path == "/api/generate/preflight" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        job_input_data = data.get("job_input", {})
        job_input = JobInput.model_validate(job_input_data)
        base_res_data = data.get("base_resume")
        base_res = ResumeData.model_validate(base_res_data) if base_res_data else resume_store.get_base_resume()

        preflight_report = await generator_chain.preflight_check_async(job_input=job_input, base_resume=base_res)
        status, headers, body = send_json(preflight_report.model_dump())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/generate/hiring-note (Quick note for hiring team / LinkedIn Easy Apply)
    if path == "/api/generate/hiring-note" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        job_input_data = data.get("job_input", {})
        job_input = JobInput.model_validate(job_input_data)
        base_res_data = data.get("base_resume")
        base_res = ResumeData.model_validate(base_res_data) if base_res_data else resume_store.get_base_resume()
        llm_cfg_data = data.get("llm_config")
        cfg = LLMConfig.model_validate(llm_cfg_data) if llm_cfg_data else None

        result = await generator_chain.generate_hiring_note(
            job_input=job_input,
            base_resume=base_res,
            config=cfg,
        )
        status, headers, body = send_json(result)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/history (Retrieves generation history list)
    if path == "/api/history" and method == "GET":
        items = resume_store.get_history()
        status, headers, body = send_json({"history": items, "total": len(items)})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/history (Saves generation history item)
    if path == "/api/history" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        saved = resume_store.save_history_entry(data)
        status, headers, body = send_json({"success": True, "entry": saved})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: DELETE /api/history (Deletes one item or clears history)
    if path.startswith("/api/history") and method == "DELETE":
        query_str = scope.get("query_string", b"").decode("utf-8")
        params = urllib.parse.parse_qs(query_str)
        entry_id = params.get("id", [None])[0]
        if not entry_id:
            raw = await read_body(receive)
            if raw:
                try:
                    data = json.loads(raw.decode("utf-8"))
                    entry_id = data.get("id")
                except Exception:
                    pass
        if entry_id:
            success = resume_store.delete_history_entry(entry_id)
            status, headers, body = send_json({"success": success, "deleted_id": entry_id})
        else:
            success = resume_store.clear_history()
            status, headers, body = send_json({"success": success, "cleared": True})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/generate/stream (Server-Sent Events)
    if path == "/api/generate/stream" and method == "POST":
        raw = await read_body(receive)
        data = json.loads(raw.decode("utf-8"))
        stream_req = StreamRequest.model_validate(data)

        base_res = stream_req.base_resume or resume_store.get_base_resume()
        cfg = stream_req.llm_config or LLMConfig()
        tmpl_id = stream_req.template_id or "modern"

        # Begin SSE stream
        sse_headers = [
            (b"content-type", b"text/event-stream; charset=utf-8"),
            (b"cache-control", b"no-cache"),
            (b"connection", b"keep-alive"),
            (b"x-accel-buffering", b"no"),
        ]
        await send({"type": "http.response.start", "status": 200, "headers": sse_headers})

        try:
            async for event in generator_chain.generate_stream(
                job_input=stream_req.job_input,
                base_resume=base_res,
                config=cfg,
                template_id=tmpl_id,
                template_config=stream_req.template_config,
            ):
                event_type = event.get("type", "message")
                payload = f"event: {event_type}\ndata: {json.dumps(event)}\n\n"
                await send({
                    "type": "http.response.body",
                    "body": payload.encode("utf-8"),
                    "more_body": True,
                })
        except Exception as err:
            err_payload = f"event: error\ndata: {json.dumps({'error': str(err)})}\n\n"
            await send({
                "type": "http.response.body",
                "body": err_payload.encode("utf-8"),
                "more_body": True,
            })

        # Terminate SSE stream
        await send({"type": "http.response.body", "body": b"", "more_body": False})
        return

    # Route: GET /api/evals/cases
    if path == "/api/evals/cases" and method == "GET":
        from backend.app.evals import BENCHMARK_DATASET
        cases_meta = [
            {
                "id": c.id,
                "name": c.name,
                "description": c.description,
                "document_type": c.document_type,
                "target_title": c.job_input.target_title,
                "tags": c.tags,
                "minimum_match_score": c.minimum_match_score,
            }
            for c in BENCHMARK_DATASET
        ]
        status, headers, body = send_json({"cases": cases_meta, "total": len(cases_meta)})
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/evals/run
    if path == "/api/evals/run" and method == "POST":
        from backend.app.evals import BENCHMARK_DATASET, evaluator
        raw = await read_body(receive)
        case_id = None
        provider = "heuristic"
        if raw:
            try:
                data = json.loads(raw.decode("utf-8"))
                case_id = data.get("case_id")
                provider = data.get("provider", "heuristic")
            except Exception:
                pass

        cases = BENCHMARK_DATASET
        if case_id:
            cases = [c for c in BENCHMARK_DATASET if c.id == case_id]

        report = await evaluator.evaluate_suite(
            cases=cases,
            config=LLMConfig(provider=provider),
        )
        status, headers, body = send_json(report.model_dump())
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/evals/latest
    if path == "/api/evals/latest" and method == "GET":
        from backend.app.evals import evaluator
        report = evaluator.latest_report
        if report:
            status, headers, body = send_json(report.model_dump())
        else:
            status, headers, body = send_json({"message": "No evaluation run recorded yet. POST /api/evals/run to execute."}, status=404)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: GET /api/resume/score (Audit Base Profile)
    if path == "/api/resume/score" and method == "GET":
        base = resume_store.get_base_resume()
        html = template_engine.render(base)
        score_report = resume_score_checker.audit(
            base, rendered_html=html, target_role="Senior Frontend Engineer"
        )
        status, headers, body = send_json(score_report)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Route: POST /api/resume/score (Audit Tailored Profile or Custom Payload)
    if path == "/api/resume/score" and method == "POST":
        try:
            raw_body = await read_body(receive)
            data = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except Exception:
            data = {}

        if "resume" in data and data["resume"]:
            resume_obj = ResumeData.model_validate(data["resume"])
        else:
            resume_obj = resume_store.get_base_resume()

        target_role = data.get("target_role") or getattr(resume_obj, "target_role", None)
        job_desc = data.get("job_description")
        tmpl_id = data.get("template_id", "modern")

        html = template_engine.render(resume_obj, template_id=tmpl_id)
        score_report = resume_score_checker.audit(
            resume_obj,
            rendered_html=html,
            target_role=target_role,
            job_description=job_desc,
        )
        status, headers, body = send_json(score_report)
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return

    # Static file serving for Angular frontend (with path-traversal protection)
    dist_dir = os.path.realpath(str(get_bundled_root() / "frontend" / "dist" / "frontend" / "browser"))
    if not path.startswith("/api") and os.path.isdir(dist_dir):
        clean_path = path.lstrip("/") or "index.html"
        file_path = os.path.realpath(os.path.join(dist_dir, clean_path))
        if not (file_path == dist_dir or file_path.startswith(dist_dir + os.sep)):
            file_path = os.path.join(dist_dir, "index.html")
        if not os.path.exists(file_path) or os.path.isdir(file_path):
            file_path = os.path.join(dist_dir, "index.html")

        if os.path.exists(file_path):
            ext = os.path.splitext(file_path)[1].lower()
            mime_types = {
                ".html": "text/html; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".mjs": "application/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".json": "application/json; charset=utf-8",
                ".ico": "image/x-icon",
                ".svg": "image/svg+xml",
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".woff2": "font/woff2",
            }
            content_type = mime_types.get(ext, "application/octet-stream")
            with open(file_path, "rb") as f:
                content = f.read()

            headers = [
                (b"content-type", content_type.encode("ascii")),
                (b"content-length", str(len(content)).encode("ascii")),
            ]
            await send({"type": "http.response.start", "status": 200, "headers": headers})
            await send({"type": "http.response.body", "body": content})
            return

    # 404 Fallback
    status, headers, body = send_json({"error": "Not Found", "path": path}, status=404)
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})


# Optional FastAPI wrapper if FastAPI is available
try:
    from fastapi import FastAPI
    fastapi_app = FastAPI(title="AI Resume Generator")
except ImportError:
    fastapi_app = None
