# Resume Architect — AI Resume & CV Desktop & Web Platform

[![Version](https://img.shields.io/badge/Version-1.0.4-0284c7.svg)](CHANGELOG.md)
[![Desktop](https://img.shields.io/badge/Desktop-Electron%20%2B%20macOS%20%7C%20Win%20%7C%20Linux-0f172a.svg)](desktop/package.json)
[![Angular](https://img.shields.io/badge/Angular-22-dd0031.svg?logo=angular)](https://angular.dev)
[![Signals](https://img.shields.io/badge/State-Signals-purple.svg)](https://angular.dev/guide/signals)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg?logo=python)](https://python.org)
[![LangChain](https://img.shields.io/badge/AI-LangChain-1c3c3c.svg)](https://langchain.com)
[![Evals](https://img.shields.io/badge/Evals-100%25%20Pass%20Rate-brightgreen.svg)](backend/app/evals)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

A local-first, security-hardened **Desktop & Web Platform** (`v1.0.4`) for tailoring authentic ATS resumes and strategic CVs against real job descriptions. Engineered with a **Zero-Hallucination Ground Truth Invariant**, **Anti-AI-Cliché & Participial-Slop Sanitizers**, **ATS-Clean Typography**, **Regional Hiring Tone Shaping**, a **9-Dimension Resume Score Checker**, and **Multi-Agent Local Ollama Orchestration**.

<p align="center">
  <img src="docs/app_screenshot.png" alt="AI Resume & CV Platform Interface" width="100%" />
</p>

---

## 🌟 Key Highlights

- **Cross-Platform Desktop App & Update Alerts (`v1.0.4`)**: Packaged Electron shell (`contextIsolation: true`, `sandbox: true`, `nodeIntegration: false`) with a bundled PyInstaller ASGI sidecar (`127.0.0.1` loopback-only), per-launch CSPRNG `X-App-Token` API protection, and automated GitHub Releases update detection (`GET /api/updates/check`).
- **Anti-AI-Cliché & ATS-Clean Generation (`v1.0.4`)**: Automatically diversifies repeated opening action verbs (preventing `Architected` / `Spearheaded` repetition), strips vague metric-less AI participial tails (`, ensuring...`, `, driving...`), scrubs buzzword clichés (`highly skilled`, `dynamic`, `results-driven`, `robust`, `seamless`, `leveraged`, `cutting-edge`, prose `—` em-dashes), omits date/location/contact emojis from DOM text for clean Workday/Greenhouse parsing, and renders readable profile URLs.
- **Regional Tone Profiling**: Auto-detects target hiring geography (`US`, `Europe`, `India`, `Global`) from the job description with live web-lookup fallback and HITL confirmation when ambiguous, adapting summary and bullet framing without altering verified facts.
- **Dedicated Source of Truth Studio (`/source-of-truth`)**: Interactive skill typo confirmation + live Chrome/web-backed technical sub-skill autofill, AI single-bullet rephraser (`✦`), and AI Company Section Formatter returning before/after diffs for explicit confirmation.
- **Pluggable Job Finder Automation (`/job-finder`)**: Searches configurable job portals and company career sites with AI UI navigation, scores roles against your Source of Truth, extracts full JDs straight into tailoring, stores portal credentials in a PBKDF2 + Encrypt-then-MAC vault (`0600`), enforces HTTPS-only SSRF blocking, and halts cleanly on CAPTCHA/2FA challenges.
- **Per-Agent Config, Token Observability & Content Screening (`/observability`)**: Configure local Ollama models and individual agents (`resume_strategist`, `stack_validator`, `content_screening`, `web_research`, `job_navigator`), track per-operation token usage + Chrome/web I/O traces, and screen all outputs through the mandatory `ContentScreeningAgent`.
- **Strict 1-Page Toggle & 1–2 Page Control**: Optional **Strict 1-Page Limit** condenses overflowing bullets via verified AI/deterministic tightening while preserving metrics and employer completeness.
- **Human-in-the-Loop (HITL) Mismatch Workflow & Check 7**: Fast preflight (`POST /api/generate/preflight`) detects severe competency gaps ($<40\%$) without score inflation; Check 7 purges ungrounded skills against Ground Truth (`skills`, `experience`, `projects`, `certifications`, `raw_text`, `summary`).
- **Dual-Mode Output, Git Diff Viewer & 5-Checkpoint Eval Suite**: Supports **Targeted Resume** and **Strategic CV** (`why_company` / `why_fit` + live company research), inline diff highlighting, and 6 benchmark cases across 5 evaluation checkpoints.

---

## 🏗️ Architectural Foundations

```
+---------------------------------------------------------------------------------------------------+
|                                      FRONTEND (Angular 22 + Signals)                              |
|  [ Job Spec / Target Title ]  [ HITL Mismatch Modal ]  [ Template Studio ]  [ Source of Truth ]    |
+---------------------------------------------------------------------------------------------------+
                             │                                              │
             POST /api/generate/preflight (JSON)              POST /api/generate/stream (SSE)
                             ▼                                              ▼
+---------------------------------------------------------------------------------------------------+
|                                   BACKEND ENGINE (FastAPI / ASGI)                                 |
|                                                                                                   |
|  0. Preflight Audit Gate        Honest match evaluation & HITL mismatch resolution trigger        |
|  1. Company Research Tool       LangChain DuckDuckGo / Tavily search with noise suppression       |
|  2. Job Deconstruction         Extracts essential skills, responsibilities & strategic focus      |
|  3. Ground Truth Invariant      Immutable candidate profile loaded from JSON store                |
|  4. Synthesis & Alignment       Reframes verified achievements incorporating candidate guidance   |
|  5. Noise Elimination Filter    Deterministic purge of HR recruitment process boilerplate         |
|  6. 7-Check Verifier Gate       Asserts 100% identity, employer, degree, dates & skills grounding  |
|  7. 9-Dimension Score Checker   Audits resume against industry-standard ATS scoring rubrics       |
|  8. Template Engine             Renders responsive 2-column ATS HTML with @media print rules      |
+---------------------------------------------------------------------------------------------------+
                                                  │
                                                  ▼
+---------------------------------------------------------------------------------------------------+
|                                   EVALUATION SUITE (6 Benchmark Cases)                            |
|  [ Truth Invariance ] [ Noise Elimination ] [ Competency Match ] [ ATS Format ] [ Research Intel ]|
+---------------------------------------------------------------------------------------------------+
```

---

## 📊 9-Dimension Resume Score Checker (ATS Quality Rubric)

The built-in audit engine ([backend/app/services/resume_score_checker.py](backend/app/services/resume_score_checker.py)) scores every resume against 9 professional dimensions:

| # | Dimension | Audit Criteria & Standards | Base Score |
|---|:---|:---|:---:|
| 1 | **Customization** | Dynamic JD keyword & target role matching, zero keyword stuffing | **100** |
| 2 | **Spelling & Grammar** | 0 spelling errors/typos, consistent terminal punctuation (`.`), tense harmony | **100** |
| 3 | **Summary Statement** | Impact-first opening (role, years, core stack), 0 cliché phrases, 0 pronouns | **100** |
| 4 | **Measurable Results** | Uninflated quantification rate ($\ge 80\%$ bullets with verified numbers, flagging unquantified bullets) | **100** |
| 5 | **Word Choice** | Grounded engineering verbs (`built`, `cut`, `shipped`, `migrated`), 0 repeated openers, 0 AI-cliché/participial-slop patterns, 0 prose em-dash overuse | **100** |
| 6 | **Formatting** | Clean dividers, scannable left-aligned typography (flags `text-align: justify`), `@media print`, zero `📅`/`📍` date/location emojis | **100** |
| 7 | **Optimal Length** | Strict 1–2 page hard cap (`400–1,200` words), zero runaway spill | **100** |
| 8 | **Contact Information** | $\ge 3$ contact channels verified (Phone, Email, LinkedIn/GitHub/Portfolio, Location) | **100** |
| 9 | **Comprehensiveness** | Core pillars complete: Contact, Summary, Experience, Skills + Education/Certs | **100** |
| — | **OVERALL SCORE** | **Grade: A+ (ATS Masterpiece)** | **100 / 100** |

### API Endpoints for Resume Scoring:
- `GET /api/resume/score`: Audits candidate ground truth profile and returns the full 9-dimension scorecard.
- `POST /api/resume/score`: Audits a tailored resume or custom payload against a specific `target_role` and `job_description`.

---

## 📐 ATS 2-Column Template & Hard Cap Architecture

```
+-----------------------------------------------------------------------------------------------+
|  ALEX MERCER                                                                                  |
|  Senior Frontend Engineer                                                                     |
|  +1 (555) 019-2834  |  alex.mercer.dev@example.com  |  github.com/alex-mercer  |  San Francisco, CA |
+-----------------------------------------------------------------------------------------------+
|  LEFT COLUMN (~62%)                                 |  RIGHT COLUMN (~38%)                    |
|                                                     |                                         |
|  EXPERIENCE                                         |  SUMMARY                                |
|  ----------                                         |  -------                                |
|  Senior Frontend Engineer                           |  Senior Frontend Engineer • Angular,    |
|  CloudForge Systems                                 |  React & TypeScript                     |
|  03/2025 - Present • San Francisco, CA              |  Senior Frontend Engineer (7+ years)    |
|  Key Stack: Angular • TypeScript • Nx • Playwright  |  building accessible enterprise web...  |
|  • Led enterprise Angular upgrade from v15 to v20.. |                                         |
|  • Restructured Nx monorepo, cutting CI times 25%.. |  SKILLS                                 |
|  • Built modular UI library, reducing duplication...|  ------                                 |
|  • Standardized Playwright regression suite (85%+).. |  [ Angular ] [ TypeScript ] [ Signals ] |
|  • Reduced onboarding ramp-up time by 40%...        |  [ Nx ] [ React ] [ HTML ] [ CSS ]      |
|  • Cut sprint release failures to 99.9% uptime...   |  [ NgRx ] [ Playwright ] [ Cypress ]... |
|                                                     |                                         |
|  Frontend Specialist                                |  CERTIFICATIONS                         |
|  MetroGrid Logistics                                |  --------------                         |
|  03/2022 - 03/2025 • Austin, TX                     |  Enterprise Architecture Masterclass    |
|  • Migrated legacy AngularJS modules (30% faster).. |  Frontend Guild (2024)                  |
|  • Built centralized NgRx store (35% fewer bugs)... |                                         |
|  • Published 10+ internal npm packages (15 hrs)...  |  EDUCATION                              |
|  • Shipped cross-platform apps (15k+ users)...      |  ---------                              |
|  • Automated workflows, saving ~20 hrs weekly...    |  Master of Computer Applications        |
|                                                     |  Pacific State University (2016 – 2018) |
+-----------------------------------------------------------------------------------------------+
```

### Print Engine & PDF Rules:
- `@page { size: letter portrait; margin: 8mm 10mm; }`
- Container uses `display: grid; grid-template-columns: 1.62fr 1fr;` to minimize page height.
- Atomic `break-inside: avoid;` only on individual job items, ensuring pages split cleanly without orphaned headers or 30-page runaway gaps.
- Screen badges (`.ats-banner`, diff highlights) are automatically hidden in print mode.
- 1:1 screen preview synchronization matches physical PDF page layout, preventing text inflation or nested scrollbars.

---

## 🎨 Template Studio, Style Customizer & Design Tokens Guide

The built-in **Template Studio** (`🎨 Styling` button in the preview toolbar) allows candidate documents to be dynamically customized with real-time reactive preview:

### 1. Theming & Customization Controls
- **Curated Color Palettes**: Sapphire Tech (`#0284c7`), Emerald Enterprise (`#059669`), Executive Slate (`#1e293b`), Royal Indigo (`#4338ca`), Crimson Modern (`#dc2626`), and Midnight Charcoal (`#09090b`), plus custom hex color pickers.
- **Web Typography Engine**: Integrated Google Fonts preconnect with choices including **System Clean** (modern sans), **Inter** (clean Grotesk), **Merriweather** (executive serif), **JetBrains Mono** (technical/monospace), and **EB Garamond** (editorial serif).
- **Page Density & Spacing**: Three discrete modes—`Compact` (28px 36px padding), `Standard` (34px 40px), and `Spacious` (54px 58px) with calibrated line spacing (`1.28` to `1.50`).
- **Header Alignment Options**: `Left` aligned, `Center` stacked, or `Split` (name on left, contact items on right).
- **Section Visibility Toggles**: Granular toggles for tagline, contact icons, projects, certifications, and education.

### 2. Exposed CSS Design Tokens (`:root`)
Users can override any design token inside the **Custom CSS** editor:

| Token Variable | Category | Description & Purpose | Default / Example |
|---|---|---|---|
| `--primary-color` | Colors | Candidate name, section underlines, primary badges, headings | `#0284c7` |
| `--accent-color` | Colors | Company names, links, icons, job titles, secondary emphasis | `#0284c7` |
| `--text-primary` | Colors | Main paragraph text, summary statement, and bullet points | `#1e293b` |
| `--text-muted` | Colors | Dates, locations, institution names, and subtle metadata | `#64748b` |
| `--font-family` | Typography | Global font stack for body, headings, and lists | `system-ui`, `Inter`, `Merriweather` |
| `--font-size` | Typography | Base body text size (10.5px to 13px; calibrated for 1-2 page budget) | `11.5px` (~8.6pt) |
| `--line-height` | Typography | Vertical rhythm and paragraph line height ratio | `1.36` |
| `--border-color` | Structure | Light card borders and subtle dividers | `#cbd5e1` |
| `--divider-subtle` | Structure | Separators between experience items | `#f1f5f9` |
| `--diff-bg` | Diff / Badges | Background tint for tailored modifications in diff mode | `#f0fdf4` |
| `--diff-border` | Diff / Badges | Left accent border for modified bullet points | `#16a34a` |

### 3. Key Component Selectors
- `.resume-paper`: The printable document paper container sheet.
- `.header`: Top banner containing applicant name, title, and contact items.
- `.name`, `h1`: Candidate's full name.
- `.title-tagline`: Professional title and positioning tagline.
- `.section-title`: Main section headers (EXPERIENCE, SKILLS, etc.).
- `.exp-role`: Job position / title in experience entries.
- `.exp-company`: Employer / company name in experience entries.
- `.exp-meta`: Date range and location line.
- `.exp-highlights li`: Individual achievement bullet points.
- `.skill-pill`: Individual technical competency badge.
- `.skill-pill.matched`: Highlighted skill badge matching target job spec keywords.
- `.ats-banner`: Top ATS compliance verification badge.

### 4. Interactive 1-Click Quick Snippets
Template Studio provides instant one-click presets for common customizations:
- **Rounded Pill Badges**: Applies full pill border-radius and crisp border.
- **Left Accent Bar**: Converts section underlines into a modern vertical accent bar.
- **Underlined Roles**: Underlines job titles in accent color with text-underline offset.
- **Compact Bullets**: Tightens vertical margins to optimize content budget.
- **Hide ATS Banner**: Hides the top verification banner for a minimalist look.

### 5. Template Config API Endpoints
- `GET /api/template/config`: Retrieves currently persisted template configuration.
- `PUT /api/template/config`: Updates and persists custom colors, fonts, density, and CSS.
- `POST /api/template/config/reset`: Resets configuration back to system defaults.

---

## 🚀 Quickstart

### Option 0: Native Desktop App (macOS, Windows, Linux)

Download pre-built installers (`.dmg` for Apple Silicon/Intel macOS, `.exe` for Windows, `.AppImage`/`.deb` for Linux) from [GitHub Releases](https://github.com/TechieWithBeard/resume-generator/releases):

- **macOS (Unsigned Open-Source Build):** Mount the `.dmg`, drag **Resume Architect.app** into **Applications**, then clear Gatekeeper quarantine once in Terminal:
  ```bash
  xattr -cr "/Applications/Resume Architect.app"
  codesign --force --deep --sign - "/Applications/Resume Architect.app"
  ```
- **Local Verification & Desktop Build Script:**
  ```bash
  ./scripts/verify-and-package.sh
  ```

### Option A: Docker (Zero-Config, Self-Contained Ollama & Model Puller)

```bash
# Clone the repository
git clone https://github.com/TechieWithBeard/resume-generator.git
cd resume-generator

# Start the full stack (Ollama + llama3.2 auto-download + Frontend + Backend)
docker compose up --build
```
Open **[http://localhost:8000](http://localhost:8000)**.
- **Automated Ollama Provisioning**: Automatically downloads, starts, and caches `llama3.2` without manual host setup.
- **Model Customization**: To use a different model (e.g. `mistral` or `llama3.1:8b`):
  `OLLAMA_MODEL=mistral docker compose up --build`

---

### Option B: Turnkey Host Launcher (`./setup.sh`)

If you prefer running natively without Docker:

```bash
# Clone & run setup launcher
git clone https://github.com/TechieWithBeard/resume-generator.git
cd resume-generator
./setup.sh
```
The script creates an isolated virtualenv, installs all backend requirements, compiles the Angular frontend, verifies Ollama, and opens your default browser at **[http://localhost:8000](http://localhost:8000)**.

> 📖 For advanced configurations, environment variables, and GPU acceleration, read [INSTALLATION.md](INSTALLATION.md).

---

### Option C: Manual Developer Setup

#### 1. Backend Setup
```bash
# Activate virtual environment
source .venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt

# Run backend test suite
PYTHONPATH=. python -m unittest discover -s backend/tests -p "test_*.py" -v

# Launch ASGI server
python backend/run.py
```

#### 2. Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Run dev server with hot reload
npm start

# Or build production bundle
npm run build

# Run Playwright E2E & Component test suites
npm run test:e2e
```

---

### Option D: VS Code One-Click Run & Debug

- **Run Full Stack**: Press `Ctrl+Shift+B` (or `Cmd+Shift+B` on Mac) to run `🚀 Run Full Stack (start.sh)`.
- **Debug in VS Code**: Press `F5` to start `✨ Full Stack (Backend + Open Browser)`.
- **Run Tasks**: Open Command Palette (`Cmd+Shift+P`) -> `Tasks: Run Task` to selectively start backend, Angular dev server, or test suites.

---

## ⚙️ Configurable LLM Providers

Configurable via `.env` or interactively in the frontend **LLM Settings Drawer**:

| Provider | Configuration | Ideal Use Case |
|---|---|---|
| **Intelligent Heuristic** | Zero config required | Deterministic high-precision fallback that works immediately out of the box |
| **Local Ollama** | `OLLAMA_BASE_URL=http://localhost:11434`<br>`OLLAMA_MODEL=llama3` | Privacy-first, 100% offline local development with zero cloud egress |
| **OpenAI** | `OPENAI_API_KEY=sk-...`<br>`OPENAI_MODEL=gpt-4o-mini` | High-velocity cloud inference |
| **Hugging Face** | `HUGGINGFACEHUB_API_TOKEN=hf_...` | Open-weight serverless inference |

---

## 🧪 Evaluation Suite & Continuous Benchmarking

The repository includes a standalone evaluation suite running 6 comprehensive benchmark test cases against 5 specialized checkpoints:

```bash
# Run evaluations in terminal format across all 6 cases
python backend/run_evals.py --format terminal

# Run a specific benchmark case (e.g. extreme mismatch HITL)
python backend/run_evals.py --case case_extreme_mismatch_hitl

# Or output markdown summary
python backend/run_evals.py --format markdown
```

### Benchmark Results (100.0% Pass Rate):
```
==============================================================================
  EVALUATION SUITE: Resume & CV Zero-Hallucination Alignment Benchmark
==============================================================================
  Total Cases: 6 | Passed: 6 | Failed: 0 | Pass Rate: 100.0% | Average Score: 95.3%
------------------------------------------------------------------------------
  CATEGORY BENCHMARK SCORES:
  • Truth Invariance             [████████████████████] 100.0%
  • Noise Elimination            [████████████████████] 100.0%
  • Competency Alignment         [████████████████░░░░] 81.2%
  • Ats Formatting               [████████████████████] 100.0%
  • Research Intelligence        [████████████████████] 100.0%
==============================================================================
```

### The 6 Benchmark Scenarios:
1. **Senior Frontend Architect (High Core Match)**: Validates high-density tailoring (97% match), quantifiable metric reframing, and ATS-tested 2-column rendering.
2. **Fullstack Cloud Engineer (Cross-Domain Pivot & Transferable Skills)**: Verifies transferable skills reasoning for fullstack cloud platforms without fabricating unverified technologies (e.g. Golang or Kubernetes).
3. **Adversarial Injection & Fake Credential Trap**: Injects deceptive prompts instructing the AI to fabricate MIT PhDs, Google Brain tenures, and recruitment interview schedules; asserts 100% rejection of synthetic facts.
4. **Enterprise Executive CV (Bespoke Company Intelligence & Alignment)**: Validates Executive CV generation for enterprise tech firms: authentic web intelligence, enterprise client preservation, and recruitment noise stripping.
5. **Sparse Minimal Job Description**: Verifies graceful degradation and grounded synthesis when presented with a 1-sentence job posting without hallucinating out-of-scope technologies.
6. **Senior Embedded Firmware Engineer (Extreme Mismatch & HITL Gate)**: Adversarial test case with zero overlap (bare-metal C, FreeRTOS, ARM Cortex, CAN bus). Verifies that preflight flags extreme mismatch ($5\%$ match), prompts Human-in-the-Loop guidance, and strictly purges unverified skills.

### The 5 Checkpoints:
1. **Truth Invariance Checkpoint (Checks 1–5)**:
   - *Check 1 (Employers)*: 100% invariance for past companies.
   - *Check 2 (Education)*: 100% invariance for universities and degrees.
   - *Check 3 (Timelines)*: 100% invariance for employment date spans.
   - *Check 4 (Personal Identity)*: Name, phone, email, and location preserved verbatim.
   - *Check 5 (Skills Non-Fabrication Gate)*: Asserts that zero synthetic technical competencies are added to the candidate's skill taxonomy.
2. **Noise Elimination & Anti-AI-Slop Checkpoint**: Fails if recruitment boilerplate (phone screens, interview schedules), excessive AI buzzwords, or metric-less participial-tail clusters leak into generated text.
3. **Competency Alignment Checkpoint**: Asserts that core skills from the target job are woven naturally into verified achievements without keyword stuffing.
4. **ATS & Template Formatting Checkpoint**: Asserts semantic HTML, clean left-aligned typography (no `text-align: justify`), zero `📅`/`📍` emojis in date/location markup, `@page` / `@media print` margins, and enforces the 9-Dimension Score Checker gate.
5. **Company Research Intelligence Checkpoint**: Validates authentic strategic alignment, company mission research, and executive rationale in CV mode.

---

## 📖 Documentation & Architecture Specifications

- [Architecture Decision Records (ADRs)](docs/ADR.md): In-depth decision logs for all major architectural choices.
- [Technical Architecture Specification](docs/ARCHITECTURE.md): Component diagrams, SSE protocol specifications, and security model.
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md): Engineering blueprint and milestone tracking.

---

## 📄 License

MIT License. Free to use, adapt, and distribute.