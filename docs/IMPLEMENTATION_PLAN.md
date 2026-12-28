# Implementation Plan: AI-Powered Full-Fledged Resume Generator

This document contains the execution plan for building the AI-Powered Resume Generator.

---

## 1. Objectives & Scope

1. **Predefined ATS HTML Templates**: Clean, professional, ATS-optimized templates with responsive layouts and dedicated print stylesheets (`@media print`).
2. **Base Resume as Ground Truth**: Seeded with verified profile data, but architecturally decoupled so personal data is never hardcoded into distributable releases.
3. **Dual Job Input**: Support for LinkedIn job URLs (with automated extraction and polite fallbacks) as well as direct job description pasting.
4. **Constrained AI Tailoring & Anti-Hallucination Guardrails**: Re-frames, highlights, and prioritizes existing achievements to match the job without fabricating skills, companies, or degrees.
5. **Real-Time Decision Streaming**: Streams the AI's internal reasoning, keyword audits, and thought process via Server-Sent Events (SSE).
6. **Modern Angular Frontend**: Powered by Angular Signals for fine-grained reactivity, live preview, diff comparison, and export to PDF/HTML/JSON.
7. **Modular & Distributable**: Clean packaging, Docker support, and an offline heuristic fallback mode so anyone can download and use the application immediately.

---

## 2. Technical Stack

| Layer | Technology | Rationale |
|---|---|---|
| Backend Server | Python 3.9+ / ASGI (FastAPI/Starlette) | High-performance async I/O, native SSE streaming support |
| AI / LLM Framework | LangChain (`langchain-core`, `langchain-community`, `langchain-ollama`, `langchain-openai`) | Unified interface for local Ollama, OpenAI, and Hugging Face |
| Frontend Framework | Modern Angular (Standalone Components) | Strict typing, robust component architecture |
| State Management | Angular Signals (`signal`, `computed`, `effect`) | Zero-overhead, granular DOM updates during high-frequency streaming |
| Styling & Print | Modern CSS with Glassmorphism & `@media print` | Beautiful web UI with vector-sharp PDF export capability |
| Packaging | Docker, Docker Compose, standalone scripts | Easy distribution for individual or enterprise use |

---

## 3. Implementation Phases

### Phase 1: Foundation & Senior Architect Documentation (Complete)
- Architecture Decision Records (`docs/ADR.md`)
- Technical Architecture Specification (`docs/ARCHITECTURE.md`)
- Plan Specification (`docs/IMPLEMENTATION_PLAN.md`)

### Phase 2: Python Backend Engine
- Pydantic models for resume schema, job inputs, and stream events (`backend/app/models/resume.py`).
- Generic sample resume for package distribution (`backend/data/sample_resume.json`).
- Pre-loaded local base resume (`backend/data/default_base_resume.json`).
- LinkedIn job scraper & extractor (`backend/app/services/linkedin_extractor.py`).
- Predefined HTML template engine (`backend/app/services/template_engine.py`).
- LangChain multi-provider generation chain with anti-hallucination verification (`backend/app/services/generator_chain.py`).
- Main ASGI / FastAPI server with SSE streaming endpoint (`backend/app/main.py`).
- Automated tests verifying anti-hallucination and extraction logic (`backend/tests/test_backend.py`).

### Phase 3: Modern Angular Frontend
- Angular project scaffolding with Signals.
- Streaming service consuming SSE endpoint (`src/app/services/resume-generator.service.ts`).
- Job input component with LinkedIn URL and JD paste tabs (`src/app/components/job-input/`).
- AI decision-making console with typewriter thought log (`src/app/components/stream-console/`).
- Interactive resume preview with template switcher and diff toggle (`src/app/components/resume-preview/`).
- Source of Truth viewer/editor modal (`src/app/components/base-resume-modal/`).
- LLM provider settings drawer (`src/app/components/settings-drawer/`).

### Phase 4: Desktop Packaging, Security Hardening & CI/CD (Complete)
- Electron desktop shell (`desktop/main.js`, `desktop/preload.js`) + PyInstaller standalone backend binary (`resume-architect-engine`).
- App icons (`desktop/build/icon.png`, `icon.icns`, `icon.ico`), macOS `.dmg` `Applications` drag layout, loopback binding, per-launch CSPRNG `X-App-Token`, and encrypted `credential_vault.py`.
- Cross-platform GitHub Actions pipelines (`.github/workflows/ci.yml`, `.github/workflows/desktop-release.yml`), SemVer tooling (`scripts/bump-version.sh`, `scripts/verify-and-package.sh`), and GitHub Releases update checker (`update_checker.py`).
- Multi-stage `Dockerfile` and `docker-compose.yml` for containerized web runs.

### Phase 5: Anti-AI-Slop Alignment, Agents, Observability & E2E Testing (Complete)
- Multi-agent configuration (`agent_config.py`), LLM Stack Validator (`stack_validator.py`), Content Screening (`content_screening.py`), Browser/Web Research (`browser_research.py`), Pluggable Job Finder (`job_sources.py`, `job_automation_agent.py`), and Token Observability (`token_observability.py`).
- Anti-AI-cliché sanitizer, verb-diversity engine, regional tone shaping, ATS-clean template rendering (`v1.0.4`), and 5-checkpoint eval suite (`backend/app/evals/`).
- Automated backend unittest suite + Playwright frontend E2E tests (`frontend/e2e/`).
