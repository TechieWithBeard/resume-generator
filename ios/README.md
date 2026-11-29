# ResumeArchitect for iPhone (Native Swift & SwiftUI)

A 100% on-device, privacy-first iPhone application for tailoring ATS-optimized resumes and executive cover letters using local intelligence on Apple Silicon.

---

## 📱 Features

- **100% Offline & Private:** Resume data and local AI inference never leave your iPhone. Runs seamlessly in Airplane Mode.
- **Dual Engine Architecture:**
  - **Deterministic ATS Engine (Instant, 0 MB):** Built-in algorithmic tailoring engine executing in <50ms. Zero battery drain, 100% truthfulness (zero hallucination guarantee).
  - **On-Device SLM (Small Language Models on Metal GPU):** Download and run 4-bit quantized GGUF models (Llama 3.2 1B, Qwen 2.5 0.5B, SmolLM2 360M) directly on your device utilizing Apple's Metal GPU and Neural Engine.
- **Native Vector PDF Export:**
  - Export pixel-perfect PDFs directly from WebKit / UIPrintPageRenderer.
  - Automatically adheres to the naming convention:
    ```
    {Candidate_Name}-{Target_Company}.pdf
    ```
  - Cover letter exported as `{Candidate_Name}-{Target_Company}_Cover_Letter.pdf`.
  - Integrates with the native iOS Share Sheet (AirDrop, Save to Files, Print, Mail, Slack).
- **9-Dimension ATS Scoring Rubric:** Real-time scoring out of 100 with letter grades (A+, A, B) across Customization, Measurable Results, Word Choice, Spelling/Grammar, Summary, Formatting, Length, Contact Info, and Comprehensiveness.
- **Message to Hiring Team:** Generates executive notes for LinkedIn Easy Apply or direct hiring manager outreach.
- **Application History:** Persists all tailored resumes locally on your device with one-tap PDF re-download.

---

## 🏗 Project Architecture

```
ios/
├── README.md
└── ResumeArchitect/
    ├── Package.swift                  # Swift Package Manager manifest (iOS 17+, macOS 14+)
    ├── Sources/
    │   ├── ResumeArchitectCore/       # Core Engine Library (Pure Swift & Foundation)
    │   │   ├── Models/
    │   │   │   └── ResumeModels.swift
    │   │   ├── Engine/
    │   │   │   ├── JobKeywordExtractor.swift   # LinkedIn header/logo, company & role parsing
    │   │   │   ├── CompetencyAuditor.swift     # Direct, transferable & inherent domain skills
    │   │   │   ├── HeuristicResumeAligner.swift# STAR tailoring, tagline, dynamic summary
    │   │   │   ├── ResumeScoreChecker.swift    # 9-dimension ATS scoring engine
    │   │   │   └── HiringNoteGenerator.swift   # Executive cover letter generator
    │   │   ├── Templates/
    │   │   │   ├── HTMLTemplateEngine.swift    # Modern, Executive, Compact, CV Executive
    │   │   │   └── PDFExporter.swift           # Native UIPrintPageRenderer & {name}-{company}.pdf
    │   │   ├── LLM/
    │   │   │   └── OnDeviceLLMEngine.swift     # ModelDownloadManager, LocalModelRegistry
    │   │   ├── Storage/
    │   │   │   ├── ProfileStore.swift          # Ground Truth base resume persistence
    │   │   │   └── HistoryStore.swift          # Local history persistence
    │   │   └── Resources/
    │   │       └── default_base_resume.json    # Bundled ground truth candidate profile
    │   └── ResumeArchitectRunner/     # Standalone CLI Test Runner
    │       └── main.swift             # Runs all 5 engine test suites via `swift run`
    └── App/                           # SwiftUI iOS Application Layer
        ├── Views/
        │   ├── MainTabView.swift          # Root 6-tab navigation container
        │   ├── JobInputView.swift         # Job input, preflight audit & generation trigger
        │   ├── ResumePreviewView.swift    # Live WKWebView preview & PDF Share Sheet
        │   ├── HiringNoteModalView.swift  # Cover letter modal with copy & PDF export
        │   ├── ScoreBreakdownView.swift   # 9-dimension visual scorecard & recommendations
        │   ├── OnDeviceModelsView.swift   # Local GGUF model manager (Metal GPU status & RAM)
        │   ├── HistoryListView.swift      # Past applications list & quick re-export
        │   └── ProfileEditorView.swift    # Ground Truth editor & reset button
        └── Utilities/
            └── ColorExtensions.swift
```

---

## ⚡️ Running & Testing via Command Line

You can build and execute the engine verification test suite directly on macOS:

```bash
cd ios/ResumeArchitect
swift run ResumeArchitectRunner
```

Expected output:
```text
🚀 Running ResumeArchitect On-Device Engine Test Suite...

[1/5] Testing JobKeywordExtractor...
  ✅ Extracted Company: Thermo Fisher Scientific
  ✅ Extracted Target Role: Lead UI Engineer
  ✅ Extracted Location: Bengaluru
  ✅ Extracted Keywords: 22 keywords matched successfully

[2/5] Testing CompetencyAuditor & Heuristic Aligner...
  ✅ Audit Match Score: 95%
  ✅ Tagline: Lead UI Engineer Architecture • Angular & Component Architecture • Data Visualization (Highcharts/eCharts)
  ✅ Refactored Highlight: "Architected reusable, interactive data visualization widgets and telemetry dashboards using Highcharts (eCharts-compatible paradigms)..."
  ✅ Highlight Rank: #1 in employer history

[3/5] Testing ResumeScoreChecker (9 Dimensions)...
  ✅ ATS Score: 97/100 (Grade: A+)
     • Comprehensiveness: 10/10 (EXCELLENT)
     • Contact Info: 10/10 (EXCELLENT)
     • Customization: 15/15 (EXCELLENT)
     • Formatting: 10/10 (EXCELLENT)
     • Measurable Results: 12/15 (GOOD)
     • Optimal Length: 10/10 (EXCELLENT)
     • Spelling & Grammar: 10/10 (EXCELLENT)
     • Summary Statement: 10/10 (EXCELLENT)
     • Word Choice: 10/10 (EXCELLENT)

[4/5] Testing PDF Naming Conventions ({name}-{company}.pdf)...
  ✅ Resume PDF: Vishnu_Thankappan-Thermo_Fisher_Scientific.pdf
  ✅ Cover Letter PDF: Vishnu_Thankappan-Thermo_Fisher_Scientific_Cover_Letter.pdf

[5/5] Testing HiringNoteGenerator...
  ✅ Generated personalized executive note (155 words)

🎉 ALL 5 TEST SUITES PASSED! On-device engine is 100% verified.
```

---

## 📲 How to Run on your iPhone

### Option 1: Open in Xcode
1. Open **Xcode** on your Mac.
2. Select **File > Open** and choose the `ios/ResumeArchitect/Package.swift` file (or create a new iOS App project and add `ResumeArchitect` as a local Swift Package).
3. Connect your iPhone via USB / Wi-Fi or select an iOS Simulator (e.g. iPhone 16 Pro).
4. Set the root view to `MainTabView()`.
5. Press **Cmd + R** to build and run!

### Option 2: Sideloading onto Physical iPhone
- Enable **Developer Mode** on your iPhone (*Settings > Privacy & Security > Developer Mode*).
- Under the Xcode project's *Signing & Capabilities* tab, select your Personal Team (free Apple ID).
- Click Run to install directly onto your device.

---

## 🧠 On-Device Models & Memory Budgeting on iOS

Running AI locally on iPhone requires adhering to iOS's strict foreground memory limits (Jetsam):
- **iPhones with 6GB RAM (iPhone 13, 14, 15):** Foreground memory budget is ~3.5 GB.
- **iPhones with 8GB RAM (iPhone 15 Pro, 16, 16 Pro):** Foreground memory budget is ~5.0 GB.

### Supported SLM Models:
| Model | Size (4-bit Q4_K_M) | Active RAM | Speed on Metal | Recommended Devices |
|---|---|---|---|---|
| **Llama 3.2 1B Instruct** | 770 MB | ~1.2 GB | ~40 tokens/sec | iPhone 13, 14, 15, 16 |
| **Qwen 2.5 0.5B Instruct** | 390 MB | ~650 MB | ~65 tokens/sec | All iPhones |
| **SmolLM2 360M Instruct** | 230 MB | ~450 MB | ~80 tokens/sec | All iPhones (ultra-light) |
| **Phi-3.5 Mini (3.8B)** | 2.2 GB | ~3.1 GB | ~20 tokens/sec | iPhone 15 Pro, 16 Pro |

The app includes an **On-Device Memory Guard** that monitors `vm_statistics64` and available memory before loading models to prevent memory terminations.
