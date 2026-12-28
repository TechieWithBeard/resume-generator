# Changelog

All notable changes to **Resume Architect** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.4] - 2026-12-28

### Improved
- **ATS-Clean Template Rendering:** Removed date/location/contact emoji characters (`📅`, `📍`, `✉`, `📞`, `☎`) from rendered DOM text so Workday/Greenhouse/iCIMS/PDF text extractors never corrupt dates, emails, or locations; exposed real URLs inside `cv_executive` links; removed `text-align: justify` in `cv_executive`; added `@page` margin rules to `executive`.
- **Deep Anti-AI-Slop Generator & Evaluator Alignment:** Stripped vague LLM participial filler suffixes (`, ensuring...`, `, driving...`), prose em-dashes (`—`), and ChatGPT cliché verbs/buzzwords (`spearheaded`, `orchestrated`, `pioneered`, `leveraged`, `cutting-edge`, `seamless`, `mission-critical`, `robust`, `fostered`, `navigated`) across resume/CV prompts, `why_company`/`why_fit`, `hiring_note`, `NoiseEliminationCheckpoint`, and `AtsFormattingCheckpoint`.

## [1.0.3] - 2026-12-28

### Improved
- **ATS Word Choice, Verb Diversity & Cliché Prevention:** Added automatic opening-verb diversification (preventing repeated openers like `Architected` 4x across bullets), buzzword/cliché scrubbing (`highly skilled`, `accomplished`, `dynamic`, `results-driven`, `passionate`, `detail-oriented`), impact-first summary openers, and tighter LLM prompt mandates without inventing metrics.
- **Honest Resume Score Checker Calibration:** Upgraded `ResumeScoreChecker` to catch repeated opening verbs, résumé clichés, unquantified bullet gaps with concrete examples, and JD keyword gaps rather than inflating scores.

## [1.0.2] - 2026-12-28

### Fixed
- **Packaged Electron Frontend Loading (`/` 404 fix):** Fixed `get_bundled_root()` to resolve Electron `Contents/Resources/` (`RESUME_ARCHITECT_RESOURCES_DIR` and `sys.executable.parent.parent`) when frozen via PyInstaller `--onefile`, instead of looking only inside temporary `sys._MEIPASS`.

## [1.0.1] - 2026-12-28

### Added
- **Custom Enterprise App Icon:** Added high-resolution minimal enterprise icon set (`desktop/build/icon.png`, `icon.icns`, `icon.ico`) across macOS, Windows, Linux, and runtime `BrowserWindow` / Dock.
- **macOS DMG Installer Layout:** Added explicit `Applications` drag target inside the `.dmg` window, disabled unsigned `hardenedRuntime` conflict, and improved first-launch Gatekeeper instructions.

## [1.0.0] - 2026-12-27

### Added
- **Desktop Application (Electron + Python Sidecar):** Hardened `BrowserWindow` shell (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`), OS-native user-data separation (`app_paths.py`), and automatic local server lifecycle management.
- **Security Protocols & Audit Engine:** Loopback-only default bind (`127.0.0.1`), per-launch CSPRNG `X-App-Token` authentication (`hmac.compare_digest`), strict local-only CORS, `nosniff`/`no-referrer`/`SAMEORIGIN` response headers, and `GET /api/security/audit`.
- **Local Model & Agent Orchestration Controls:** Discover/pull local Ollama models (`GET /api/models/local`, `POST /api/models/pull`), store optional cloud API keys in encrypted Credential Vault (`0600`, PBKDF2-HMAC-SHA256 + Encrypt-then-MAC), and configure per-agent routing (`GET/PUT /api/agents/config`).
- **AI & Ground Truth Enhancements:** Source of Truth dedicated workspace with AI skill component auto-fill + web research, Chrome/Playwright I&O telemetry, Profanity & Content Screening Agent, regional resume tone adaptation, pluggable Job Finder with encrypted portal credentials, and LLM Stack Validator Agent.
- **Automated CI/CD & Release Pipeline:** Unified SemVer version sync (`scripts/bump-version.sh`), automated security/test/build gate (`scripts/verify-and-package.sh`), and cross-platform GitHub Releases workflow with SHA-256 checksums.
