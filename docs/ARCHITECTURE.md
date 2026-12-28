# Technical Architecture Specification: Resume Architect (`v1.0.4`)

This document provides the engineering specification for **Resume Architect**, covering the Electron desktop shell + bundled PyInstaller ASGI engine, Angular Signals web UI, multi-agent LangChain orchestration, zero-hallucination verification, anti-AI-cliché/ATS alignment, and local security hardening.

---

## 1. System Architecture

```mermaid
graph TB
    subgraph DesktopShell ["Electron Desktop Shell (desktop/main.js)"]
        EW[Sandboxed BrowserWindow + contextIsolation]
        HDR[Inject CSPRNG X-App-Token Header]
        SC[PyInstaller Sidecar Manager 127.0.0.1]
    end

    subgraph Client ["Frontend: Angular 22 (Signals)"]
        UI[Resume Studio]
        SOT[Source of Truth Page]
        JF[Job Finder Page]
        OBS[Observability & Audit Page]
        HITL[HITL Mismatch Modal]
        SD[Per-Agent Config Drawer]
        Svc[ResumeGeneratorService]
        UI & SOT & JF & OBS & HITL & SD <--> Svc
    end

    subgraph NetworkBoundary ["Loopback HTTP / REST / SSE Boundary"]
        REST[REST Endpoints: /api/resume/*, /api/templates*, /api/jobs/*, /api/agents/*, /api/observability/*, /api/updates/check, /api/security/audit]
        PRE[Preflight Check: POST /api/generate/preflight]
        SSE[SSE Stream Endpoint: POST /api/generate/stream]
    end

    subgraph Server ["Backend: Python ASGI Engine"]
        API[ASGI App Router + Loopback CORS + X-App-Token Guard]
        Store[Resume Store & History Store]
        Vault[Credential Vault PBKDF2 + Encrypt-then-MAC]
        Renderer[ATS Template Engine]
        ScoreChecker[9-Dimension Resume Score Checker]
        Screen[Content Screening Agent]
        WebRes[Browser & Web Research Tool]
        
        subgraph LangChainCore ["LangChain Multi-Agent Pipeline"]
            P0[Stage 0: Preflight & Regional Tone Detection]
            P1[Stage 1: Job Deconstruction & Company Research]
            P2[Stage 2: Synthesis + Anti-AI-Slop Verb/Cliché Scrub]
            P3[Stage 3: 7-Check Verifier + Stack Validator Agent]
        end
        
        subgraph LLMAdapters ["LLM Provider Layer"]
            OllamaAdapter[Local Ollama Discovery & Streaming]
            OpenAIAdapter[OpenAI Adapter]
            HFAdapter[Hugging Face Adapter]
            HeuristicEngine[Offline Heuristic Fallback]
        end
    end

    Svc -->|GET / PUT| REST
    Svc -->|POST preflight| PRE
    Svc -->|POST stream| SSE
    REST & PRE & SSE --> API
    API --> Extractor
    API --> Store
    API --> Renderer
    API --> ScoreChecker
    API --> LangChainCore
    LangChainCore --> OllamaAdapter
    LangChainCore --> OpenAIAdapter
    LangChainCore --> HFAdapter
    LangChainCore --> HeuristicEngine
```

---

## 2. Component Directory Layout

```
resume-generator/
├── .github/workflows/
│   ├── ci.yml                     # SemVer, security, Python & Playwright E2E CI
│   └── desktop-release.yml        # Tag-triggered macOS/Windows/Linux desktop builds + GitHub Release
├── desktop/
│   ├── build/                     # App icons (icon.png, icon.icns, icon.ico)
│   ├── main.js                    # Hardened Electron launcher & sidecar manager
│   ├── preload.js                 # Minimal contextBridge desktop metadata API
│   └── package.json               # electron-builder config (.dmg, .exe, .AppImage, .deb)
├── scripts/
│   ├── bump-version.sh            # Synchronizes VERSION, package*.json & CHANGELOG.md
│   └── verify-and-package.sh      # Full release gate & unpacked bundle verifier
├── docs/
│   ├── ADR.md                     # Architecture Decision Records
│   ├── ARCHITECTURE.md            # System Architecture Specification (this document)
│   └── IMPLEMENTATION_PLAN.md     # Implementation Blueprint & Verification Matrix
├── backend/
│   ├── app/
│   │   ├── main.py                # ASGI router, loopback CORS & X-App-Token guard
│   │   ├── models/resume.py       # Pydantic schemas
│   │   ├── evals/                 # Checkpoints, benchmark dataset & evaluator
│   │   └── services/
│   │       ├── agent_config.py        # Per-agent config & local Ollama discovery/pull
│   │       ├── app_paths.py           # Packaged vs dev path resolution & security audit
│   │       ├── browser_research.py    # Playwright/Chrome web research + I/O trace
│   │       ├── company_research.py    # Live company intelligence synthesis
│   │       ├── content_screening.py   # Profanity & NSFW screening agent
│   │       ├── credential_vault.py    # PBKDF2 + Encrypt-then-MAC (0600) secrets store
│   │       ├── generator_chain.py     # Multi-agent alignment, verb diversity & anti-slop
│   │       ├── job_automation_agent.py# UI-navigating job extractor with guardrails
│   │       ├── job_sources.py         # Pluggable job portal registry & SSRF filter
│   │       ├── linkedin_extractor.py  # Job URL parser
│   │       ├── resume_parser.py       # Multi-format PDF/DOCX/TXT/JSON ingestion
│   │       ├── resume_score_checker.py# 9-dimension ATS & cliché auditor
│   │       ├── resume_store.py        # Base resume, history & template config store
│   │       ├── stack_validator.py     # LLM tech-stack vs concept validator agent
│   │       ├── template_engine.py     # ATS-clean HTML/CSS templates & print stylesheets
│   │       ├── token_observability.py # Token consumption ledger & latency tracker
│   │       └── update_checker.py      # SemVer GitHub Releases update checker
│   └── tests/                     # Unit, parser, template config, customizer & eval tests
├── frontend/src/app/
│   ├── components/                # resume-preview, source-of-truth-page, job-finder-page, observability-page, template-config-modal, settings-drawer, history-modal, git-diff-viewer, job-input, stream-console, header
│   └── e2e/                       # Playwright end-to-end tests
├── VERSION                        # Canonical SemVer version
└── CHANGELOG.md                   # Keep a Changelog history
```

---

## 3. Data Invariant: The Ground Truth Principle

### Anti-Hallucination Invariant
The candidate's Base Resume is the single source of truth. The system guarantees that:
1. **Employment History Invariance**: Company names, dates of employment, and job titles cannot be created out of thin air.
2. **Education Invariance**: Degrees, institutions, and graduation years cannot be modified or fabricated.
3. **Timeline Invariance**: Employment periods cannot be extended, shortened, or fabricated.
4. **Identity Invariance**: Contact information (Name, Email, Phone, LinkedIn, GitHub, Portfolio) is preserved verbatim and normalized to absolute URLs.
5. **Project & Certification Invariance**: Architectural case studies and certifications must originate strictly from candidate ground truth.
6. **Strict Skills Non-Fabrication Gate (Check 7)**: Every skill presented in the final resume must be grounded in the candidate's verified ground truth corpus (`skills`, `experience`, `projects`, `certifications`, `raw_text`, `summary`). Any ungrounded skill (e.g. FreeRTOS, Swift, Go, Kubernetes if not in source) is automatically purged.
7. **Achievement Framing**: Bullet points must rephrase or contextualize *actual achievements* from the candidate's history rather than inventing fictional projects or responsibilities.

### Programmatic Verification Stage (7 Deterministic Checks)
Before any generated resume payload is sent to the client, `_verify_anti_hallucination()` executes:
```python
def _verify_anti_hallucination(self, base_resume: ResumeData, generated: ResumeData) -> VerificationResult:
    # Check 1: Verify companies
    base_companies = {exp.company.lower().strip() for exp in base_resume.experience}
    gen_companies = {exp.company.lower().strip() for exp in generated.experience}
    rogue_companies = gen_companies - base_companies
    if rogue_companies:
        raise AntiHallucinationViolation(f"Unauthorized companies detected: {rogue_companies}")
    
    # Check 2: Verify education & institutions
    base_schools = {edu.institution.lower().strip() for edu in base_resume.education}
    gen_schools = {edu.institution.lower().strip() for edu in generated.education}
    rogue_schools = gen_schools - base_schools
    if rogue_schools:
        raise AntiHallucinationViolation(f"Unauthorized education institutions detected: {rogue_schools}")

    # Check 3: Verify employment timelines
    base_periods = {exp.period.strip() for exp in base_resume.experience}
    gen_periods = {exp.period.strip() for exp in generated.experience}
    rogue_periods = gen_periods - base_periods
    if rogue_periods:
        raise AntiHallucinationViolation(f"Unauthorized employment periods detected: {rogue_periods}")

    # Check 4: Verify personal identity
    if generated.name.strip().lower() != base_resume.name.strip().lower():
        raise AntiHallucinationViolation("Candidate identity mismatch")

    # Check 5: Verify project names
    base_proj_names = {p.name.lower().strip() for p in (base_resume.projects or [])}
    for p in (generated.projects or []):
        if p.name.lower().strip() not in base_proj_names:
            generated.projects = [proj for proj in generated.projects if proj.name.lower().strip() in base_proj_names]

    # Check 6: Verify certification credentials
    base_cert_names = {c.name.lower().strip() for c in (base_resume.certifications or [])}
    for c in (generated.certifications or []):
        if c.name.lower().strip() not in base_cert_names:
            generated.certifications = [cert for cert in generated.certifications if cert.name.lower().strip() in base_cert_names]

    # Check 7: Strict Skills Non-Fabrication Gate
    # Purge any skill not grounded in candidate ground-truth corpus
    corpus = self._extract_full_candidate_corpus(base_resume)
    for category, skill_list in list(generated.skills.items()):
        verified_skills = [
            skill for skill in skill_list
            if self._is_skill_grounded(skill, corpus, base_resume)
        ]
        generated.skills[category] = verified_skills
    
    return VerificationResult(status="PASSED", rogue_entities=[])
```

---

## 4. HTTP API & Streaming Protocol

### HTTP REST Endpoints
| Method | Path | Request Body | Response | Description |
|---|---|---|---|---|
| `GET` | `/api/health` | None | `HealthReport` | Server version, auth status & available AI providers |
| `GET` | `/api/updates/check` | `?force=1` optional | `UpdateInfo` | Checks GitHub Releases via SemVer against bundled `VERSION` |
| `GET` | `/api/security/audit` | None | `SecurityAudit` | Audits loopback bind, `X-App-Token`, `0600` vault, SSRF, screening & anti-bot |
| `GET` / `PUT` | `/api/agents/config` | `AgentConfig` (`PUT`) | `AgentConfig` | Manages per-agent model overrides & vaulted provider secrets |
| `GET` | `/api/models/local` | None | `LocalModels` | Discovers local Ollama models |
| `POST` | `/api/models/pull` | `{"model": str}` | `PullStatus` | Pulls an Ollama model locally |
| `POST` | `/api/generate/preflight` | `JobInput` | `PreflightReport` | Fast preflight competency & gap audit |
| `POST` | `/api/generate/stream` | `StreamRequest` | `text/event-stream` | SSE reasoning stream + tailored resume/CV synthesis |
| `POST` | `/api/generate/hiring-note` | `JobInput` | `{"note": str}` | Generates 140–200 word hiring team message |
| `GET` / `PUT` | `/api/resume/base` | `ResumeData` (`PUT`) | `ResumeData` | Reads/persists candidate Source of Truth |
| `POST` | `/api/resume/reset` | None | `ResumeData` | Resets Source of Truth cleanly |
| `POST` | `/api/resume/upload` | `{"file_content": str, "filename": str}` | `ResumeData` | Ingests PDF/DOCX/TXT/JSON into Source of Truth |
| `POST` | `/api/resume/rephrase-bullet` | `{"text": str, ...}` | `RephraseResult` | Rephrases single bullet cleanly |
| `POST` | `/api/resume/format-company` | `CompanySectionPayload` | `DiffResult` | Rewrites a company block with explicit before/after diff confirmation |
| `POST` | `/api/resume/skill-components` | `{"skill": str, ...}` | `SkillComponents` | Typo check + web-informed ATS sub-skill extraction |
| `GET` / `POST` | `/api/resume/score` | Optional `ResumeData` | `ScoreCard` | 9-dimension ATS & anti-AI-cliché scorecard |
| `GET` / `PUT` | `/api/template/config` | `TemplateConfig` (`PUT`) | `TemplateConfig` | Reads/saves styling preferences |
| `GET` | `/api/templates` | None | `TemplatesList` | Lists `modern`, `executive`, `compact`, `cv_executive` |
| `POST` | `/api/render` | `RenderRequest` | `{"html": str}` | Renders ATS-clean printable HTML |
| `POST` | `/api/extract/linkedin` | `{"url": str}` | `ExtractedJob` | Extracts JD & company from job URL |
| `GET` / `POST` / `DELETE` | `/api/jobs/sources` | Source payload | `JobSources` | Lists/registers/removes custom job portals (with SSRF validation) |
| `GET` / `POST` / `DELETE` | `/api/jobs/credentials` | Credential payload | `VaultSummary` | Manages encrypted portal credentials (never exposes raw passwords) |
| `POST` | `/api/jobs/search` | `SearchQuery` | `JobResults` | Runs pluggable portal search + UI navigation |
| `POST` | `/api/jobs/extract` | `{"url": str, ...}` | `ExtractedJob` | Extracts full JD (halts on CAPTCHA/2FA) |
| `POST` | `/api/research/browser` | `{"query": str}` | `ResearchTrace` | Runs live browser/web research with screening |
| `GET` / `DELETE` | `/api/observability/tokens` | None | `TokenLedger` | Returns or clears token usage & Web I/O telemetry |
| `GET` / `POST` / `DELETE` | `/api/history` | Entry payload | `HistoryEntries` | Lists/saves/deletes past tailored resumes |
| `GET` / `POST` | `/api/evals/cases` & `/run` | Eval request | `EvalSuiteReport` | Lists cases and executes 5-checkpoint benchmarks |
| `GET` | `/api/evals/latest` | None | `EvalSuiteReport` | Returns cached evaluation benchmark report |

### Streaming Protocol (Server-Sent Events)
Streaming endpoint: `POST /api/generate/stream`  
Content-Type: `text/event-stream; charset=utf-8`

### Event Taxonomy
| Event Type | Payload Schema | Description |
|---|---|---|
| `step` | `{"step": "analysis|audit|synthesis|verification", "title": str, "status": "running|done"}` | Progress stepper milestone transition |
| `thought` | `{"step": str, "content": str, "timestamp": str}` | Fine-grained internal reasoning token/chunk |
| `audit` | `{"match_score": int, "direct_matches": list, "transferable": list, "unmatched_skills": list, "is_low_match": bool}` | Alignment audit and competency matrix |
| `resume_chunk` | `{"section": str, "data": dict}` | Incremental preview update |
| `complete` | `{"resume": ResumeData, "html": str, "audit": AlignmentReport}` | Final synthesized resume and pre-rendered HTML |
| `error` | `{"message": str, "code": str}` | Structured error notification |

---

## 5. Predefined ATS HTML Resume Templates

The template engine provides three distinct layout philosophies:
1. **Modern Tech**:
   - Clean sans-serif typography (system-ui / Inter).
   - Subtle accent color highlights on section headers.
   - Skill badges with direct job match visual emphasis.
   - 2-column contact header with social links (LinkedIn, GitHub).
2. **Executive Minimalist**:
   - High-contrast, classic styling with crisp horizontal rules.
   - High whitespace, conservative margin layout.
   - Maximum compatibility with legacy ATS parsers.
3. **Compact Classic**:
   - High-density single-page format for senior engineering profiles.
   - Horizontal inline competency tags.

### Print & PDF Export Architecture
All templates embed strict `@media print` rules:
```css
@media print {
  body {
    background: #ffffff !important;
    margin: 0 !important;
    padding: 0 !important;
    font-size: 10.5pt;
    color: #000000;
  }
  .no-print, .interactive-controls {
    display: none !important;
  }
  .experience-item, .education-item {
    break-inside: avoid;
    page-break-inside: avoid;
  }
  @page {
    margin: 1.2cm 1.5cm;
    size: letter portrait;
  }
}
```
This guarantees that invoking `window.print()` outputs a pristine, vector-sharp PDF document without URL headers, page numbers, or unwanted blank pages.

---

## 6. Distributability & Packaging

The package is engineered to be distributed freely as an open-source tool:
- **No Personal PII in Git**: The default repository contains `sample_resume.json` (fictional senior engineer).
- **User Specific Resume Loading**: The user can upload their resume in the UI or set `RESUME_DATA_PATH=my_resume.json`.
- **Zero-Dependency Startup**: Includes an offline heuristic generation mode so users can immediately test the pipeline without configuring API keys.
- **Docker Ready**: Fully bundled multi-stage Docker build ready for immediate containerized deployment.
