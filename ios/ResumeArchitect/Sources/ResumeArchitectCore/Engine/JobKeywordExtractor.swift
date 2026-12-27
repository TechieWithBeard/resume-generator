import Foundation

public struct ExtractedJobMetadata: Equatable, Sendable {
    public var keywords: [String]
    public var targetRole: String
    public var targetCompany: String?
    public var location: String?

    public init(keywords: [String], targetRole: String, targetCompany: String? = nil, location: String? = nil) {
        self.keywords = keywords
        self.targetRole = targetRole
        self.targetCompany = targetCompany
        self.location = location
    }
}

public enum JobKeywordExtractor {
    private static let commonTech: [String] = [
        "Angular", "TypeScript", "JavaScript", "Signals", "RxJS", "Nx", "Monorepos",
        "Design Systems", "Architecture", "Microfrontends", "React", "ReactJs", "Next.js", "Vue",
        "Python", "FastAPI", "Node.js", "Fastify", "Prisma", "tRPC", "REST APIs", "GraphQL", "LangChain", "LangGraph",
        "RAG", "Embeddings", "Streaming", "State Management", "NgRx", "Redux", "Cypress", "Playwright", "Vitest", "Karma", "Jest",
        "Docker", "Docker Compose", "Linux", "Kubernetes", "CI/CD", "Azure", "AWS", "GCP", "Google Cloud", "Webpack", "Vite", "Turborepo",
        "Accessibility", "WCAG", "Performance", "Web Vitals", "Optimization", "SaaS", "Figma",
        "Tailwind", "SCSS", "HTML5", "CSS3", "Git",
        // Core Web & API Standards
        "AJAX", "JSON", "HTML", "CSS", "RESTful APIs", "REST API Integration", "Web Services", "Web Services Platforms",
        "Responsive Design", "Responsive Web Design", "Cross-browser Compatibility", "DOM", "Angular 21+", "Angular 20+",
        // Testing & Quality
        "Unit Testing", "Test Automation", "TDD", "Integration Testing", "E2E Testing",
        // Methodologies & Engineering Practices
        "Agile", "Scrum", "Agile (Scrum)", "Code Reviews", "Work Estimation", "Program Planning", "Mentoring",
        // Architecture & Computer Science Fundamentals
        "Data Structures", "Algorithms", "Design Patterns", "High Level Design", "Low Level Design",
        "Object-Oriented Programming", "OOP", "Reusable Components", "Reusable Component Design",
        "Scalable Applications", "High Performance", "Supply Chain", "Supply Chain Management",
        "Customer Experience",
        // Systems, Embedded & Hardware
        "C", "C++", "FreeRTOS", "RTOS", "ARM Cortex", "Cortex-M4", "Embedded Systems",
        "Firmware", "CAN bus", "UART", "SPI", "I2C", "Microcontrollers", "PCB", "Hardware",
        // Mobile
        "Swift", "iOS", "Kotlin", "Android", "React Native", "Flutter",
        // Backend & Distributed Systems
        "Golang", "Go", "Rust", "Java", "Spring Boot", "Kafka", "PostgreSQL", "Postgres", "Elasticsearch", "Redis", "ClickHouse",
        // Data Visualization & Charting Frameworks
        "eCharts", "Highcharts", "D3", "Chart.js", "Data Visualization", "Data Visualizations", "Visualization", "Visualizations", "Dashboards", "Interactive Charts", "Charts",
        // Modern CSS Layout, Styling & Responsiveness
        "CSS Grid", "Flexbox", "SCSS/SASS", "Responsive UI", "Adaptive UI", "Browser Compatibility",
        // Networking, Real-time Integration & Protocols
        "WebSockets", "Web APIs", "API Error Handling",
        // Performance Optimization
        "Bundle Optimization", "Lazy Loading", "Performance Optimization", "Caching",
        // Technical Leadership & Engineering Governance
        "Technical Leadership", "Architectural Guidance", "Mentorship", "Engineering Best Practices"
    ]

    public static func extract(jobText: String, targetTitle: String? = nil) -> ExtractedJobMetadata {
        var foundTech: [String] = []
        let lowerJob = jobText.lowercased()

        // 1. Match common tech keywords
        for tech in commonTech {
            let escaped = NSRegularExpression.escapedPattern(for: tech.count <= 2 ? tech : tech.lowercased())
            let targetStr = tech.count <= 2 ? jobText : lowerJob
            let pattern = (tech.last?.isLetter == true || tech.last?.isNumber == true) ? "\\b\(escaped)\\b" : "\\b\(escaped)(?:\\W|$)"
            
            if let regex = try? NSRegularExpression(pattern: pattern, options: tech.count <= 2 ? [] : [.caseInsensitive]) {
                let range = NSRange(targetStr.startIndex..., in: targetStr)
                if regex.firstMatch(in: targetStr, options: [], range: range) != nil {
                    foundTech.append(tech)
                }
            }
        }

        // Specific domain concepts & noisy job-board copy variations (e.g., "reacta ngular oops J avascript", "end to end")
        if let vizRegex = try? NSRegularExpression(pattern: "\\bdata[- ](?:driven\\s+)?visualizations?\\b|\\bvisualizations?\\b", options: [.caseInsensitive]) {
            let range = NSRange(lowerJob.startIndex..., in: lowerJob)
            if vizRegex.firstMatch(in: lowerJob, options: [], range: range) != nil {
                if !foundTech.contains(where: { $0.lowercased().contains("data visualization") }) {
                    foundTech.append("Data Visualization")
                }
            }
        }
        let noisyAliases: [(pattern: String, canonical: String)] = [
            ("\\breact(?:a)?\\b", "React"),
            ("(?:\\b|a)\\s*ngular\\b", "Angular"),
            ("\\boops?\\b", "OOP"),
            ("\\bj\\s*avascript\\b", "JavaScript"),
            ("\\b(?:end[- ]to[- ]end|e2e)\\b", "E2E Testing"),
            ("(?:\\btest[^\\.\\n]{0,40}\\bunit\\b|\\bunit\\b[^\\.\\n]{0,40}\\btest)", "Unit Testing"),
            ("\\bmentor(?:ing)?\\b", "Mentoring")
        ]
        for alias in noisyAliases {
            if let rx = try? NSRegularExpression(pattern: alias.pattern, options: [.caseInsensitive]) {
                let range = NSRange(lowerJob.startIndex..., in: lowerJob)
                if rx.firstMatch(in: lowerJob, options: [], range: range) != nil {
                    if !foundTech.contains(where: { $0.caseInsensitiveCompare(alias.canonical) == .orderedSame }) {
                        foundTech.append(alias.canonical)
                    }
                }
            }
        }

        // Dutch technical concept extraction
        let dutchTechConcepts: [(pattern: String, name: String)] = [
            ("state\\s+management", "State Management"),
            ("componentstructuur|componenten", "Component Architecture"),
            ("herbruikbaarheid|herbruikbaar", "Reusable Components"),
            ("onderhoudbaar|onderhoudbaarheid", "Code Maintainability"),
            ("oude en nieuwe code|codebase waarin oude en nieuwe", "Legacy Codebase Modernization"),
            ("openbare websites|gebruikersinterface", "Public Web Platforms"),
            ("ux-specialisten", "UI/UX Collaboration"),
            ("backenddevelopers", "Backend & REST Integration"),
            ("recente versies", "Modern Angular (Recent Versions)")
        ]
        for concept in dutchTechConcepts {
            if let regex = try? NSRegularExpression(pattern: "(?i)\\b\(concept.pattern)\\b") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if regex.firstMatch(in: jobText, range: range) != nil {
                    if !foundTech.contains(concept.name) {
                        foundTech.append(concept.name)
                    }
                }
            }
        }

        // Dynamic requirement extraction
        let dynamicPatterns = [
            "(?i)\\bproficient\\s+in\\s+([^\\.\\n\\r]+)",
            "(?i)\\bexperience\\s+(?:with|in)\\s+([^\\.\\n\\r]+)",
            "(?i)\\bexposure\\s+to\\s+([^\\.\\n\\r]+)",
            "(?i)\\bhands-on\\s+(?:design\\s*&\\s*development\\s+)?experience\\s+in\\s+([^\\.\\n\\r]+)"
        ]

        for pat in dynamicPatterns {
            if let regex = try? NSRegularExpression(pattern: pat) {
                let matches = regex.matches(in: jobText, range: NSRange(jobText.startIndex..., in: jobText))
                for m in matches {
                    guard m.numberOfRanges > 1, let r = Range(m.range(at: 1), in: jobText) else { continue }
                    let chunk = String(jobText[r])
                    let tokens = chunk.components(separatedBy: CharacterSet(charactersIn: ",/|•;\n"))
                    for t in tokens {
                        var cleaned = t.trimmingCharacters(in: .whitespacesAndNewlines)
                        // Strip leading stop words
                        let prefixes = ["such as ", "including ", "and ", "or ", "a ", "an ", "the "]
                        for p in prefixes {
                            if cleaned.lowercased().hasPrefix(p) {
                                cleaned = String(cleaned.dropFirst(p.count)).trimmingCharacters(in: .whitespacesAndNewlines)
                            }
                        }
                        if cleaned.count > 1 && cleaned.count <= 35 {
                            let clLow = cleaned.lowercased()
                            let stopWords = ["etc", "proven", "demonstrated", "strong", "general"]
                            if !stopWords.contains(where: { clLow.contains($0) }) {
                                let formatted = cleaned.split(separator: " ").count <= 4 ? JobTitleFormatter.format(cleaned) : cleaned
                                if !foundTech.contains(where: { $0.lowercased() == formatted.lowercased() }) {
                                    foundTech.append(formatted)
                                }
                            }
                        }
                    }
                }
            }
        }

        // 2. Company Extraction
        var company: String? = nil

        // Priority 0: "Company logo for, <Company>" or "Company logo for <Company>"
        if let logoRegex = try? NSRegularExpression(pattern: "(?i)\\bcompany\\s+logo\\s+for,?\\s*([A-Z][A-Za-z0-9\\.\\s&]+?)(?:\\.|\\n|$)") {
            let range = NSRange(jobText.startIndex..., in: jobText)
            if let match = logoRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1 {
                if let r = Range(match.range(at: 1), in: jobText) {
                    let cand = String(jobText[r]).trimmingCharacters(in: CharacterSet(charactersIn: ".,;:—–-| \t\n"))
                    if cand.count > 1 && cand.count <= 40 && cand.split(separator: " ").count <= 5 {
                        company = cand
                    }
                }
            }
        }

        // Priority 0a (Dutch): "Over <Company>" (e.g. "Over Dienst Uitvoering Onderwijs (DUO)")
        if company == nil {
            if let dutchAboutRegex = try? NSRegularExpression(pattern: "(?i)\\b(?:Over|About)\\s+([A-Z][A-Za-z0-9\\.\\s&\\(\\)\\/]+?)(?:\\s*(?:\\n|—|–|-|\\||,|\\.|\\:|$))") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = dutchAboutRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1 {
                    if let r = Range(match.range(at: 1), in: jobText) {
                        let cand = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                        let forbidden = ["het werk", "de functie", "ons", "jouw rol", "de rol", "de organisatie", "onze organisatie", "the job", "the role", "the team", "our team", "us"]
                        if !forbidden.contains(cand.lowercased()) && !cand.lowercased().hasPrefix("us ") && cand.count > 1 && cand.count <= 50 && cand.split(separator: " ").count <= 6 {
                            company = cand
                        }
                    }
                }
            }
        }

        // Priority 0b (Dutch): "Als <Role> bij (de) <Company>" or "werken bij <Company>"
        if company == nil {
            if let bijRegex = try? NSRegularExpression(pattern: "(?i)\\b(?:als\\s+[A-Za-z\\s]+?\\s+bij|werken?\\s+bij|werkzaam\\s+bij)\\s+(?:de\\s+)?([A-Z][A-Za-z0-9\\.\\s&\\(\\)\\/]+?)(?:\\s+werk|\\s*,|\\s*\\.|\\s*\\n|\\s+zoek|\\s+in\\b|$)") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = bijRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1 {
                    if let r = Range(match.range(at: 1), in: jobText) {
                        let cand = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                        let forbidden = ["het", "een", "ons", "elkaar"]
                        if !forbidden.contains(cand.lowercased()) && cand.count > 1 && cand.count <= 50 && cand.split(separator: " ").count <= 6 {
                            company = cand
                        }
                    }
                }
            }
        }

        // Priority 0c: "As part of the <Company> team / organization"
        if company == nil {
            if let partRegex = try? NSRegularExpression(pattern: "(?i)\\bas\\s+part\\s+of\\s+(?:the\\s+)?([A-Z][A-Za-z0-9\\.\\s&]+?)\\s+(?:team|organization|org|family|group|business|company)\\b") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = partRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1 {
                    if let r = Range(match.range(at: 1), in: jobText) {
                        let cand = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                        if cand.count > 1 && cand.count <= 40 && cand.split(separator: " ").count <= 4 {
                            company = cand
                        }
                    }
                }
            }
        }

        // Priority 0c: Check opening lines before role/location
        if company == nil {
            let lines = jobText.components(separatedBy: .newlines).map { $0.trimmingCharacters(in: CharacterSet(charactersIn: "—–-|:•,; \t\n")) }.filter { !$0.isEmpty }
            for l in lines.prefix(4) {
                let lLow = l.lowercased()
                let stopWords = [
                    "engineer", "developer", "architect", "lead", "manager", "intern", "hybrid",
                    "full-time", "part-time", "contract", "remote", "apply", "save", "reposted",
                    "ago", "about", "schedule", "office", "description", "requirements", "responsibilities",
                    "senior", "junior", "staff", "principal", "frontend", "front-end", "backend", "back-end",
                    "fullstack", "full stack", "software", "ui", "ux", "web", "angular", "react", "vue",
                    "devops", "cloud", "data", "india", "bangalore", "bengaluru", "hyderabad", "pune",
                    "mumbai", "delhi", "chennai", "netherlands", "amsterdam", "utrecht", "usa", "job", "role"
                ]
                if stopWords.contains(where: { lLow.contains($0) }) {
                    continue
                }
                if l.count >= 2 && l.count <= 40 && l.split(separator: " ").count <= 4 {
                    if l.first?.isUppercase == true {
                        company = l
                        break
                    }
                }
            }
        }

        // Priority 0d: "<Company> is building / developing / hiring / looking for" (handles concatenated web copy like "stackPromptwatch is building")
        if company == nil {
            if let buildingRegex = try? NSRegularExpression(pattern: "(?:^|\\s|\\b[a-z]{2,20})([A-Z][A-Za-z0-9&\\.\\-]{2,35})\\s+is\\s+(?:building|developing|creating|revolutionizing|hiring|looking\\s+for)\\b") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = buildingRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1,
                   let r = Range(match.range(at: 1), in: jobText) {
                    let cand = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                    let forbidden = ["the", "this", "who", "our", "we", "they", "it", "company", "team"]
                    if !forbidden.contains(cand.lowercased()) && cand.count >= 2 && cand.count <= 40 {
                        company = cand
                    }
                }
            }
        }

        // Priority 0e: "Who are we?<Company> is ..." or "<Company> is India's leading..."
        if company == nil {
            if let whoRegex = try? NSRegularExpression(pattern: "(?:Who are we\\??|About us\\??)\\s*([A-Z][A-Za-z0-9&\\.\\-]{2,35})\\s+is\\b") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = whoRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1,
                   let r = Range(match.range(at: 1), in: jobText) {
                    company = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                }
            }
        }

        // Priority 1: "About <Company>", "Careers at <Company>"
        if company == nil {
            if let aboutRegex = try? NSRegularExpression(pattern: "\\b(?:About|Life at|Careers at|Welcome to)\\s+([A-Z][A-Za-z0-9\\.\\s&]+?)(?:\\s*(?:\\n|—|–|-|\\||,|\\.|\\:|$))") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = aboutRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1 {
                    if let r = Range(match.range(at: 1), in: jobText) {
                        let cand = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                        let forbidden = ["the job", "the role", "the company", "our team", "us", "you", "this position", "the position", "our client", "leidseplein", "holland", "netherlands", "amsterdam"]
                        if !forbidden.contains(cand.lowercased()) && cand.count > 1 && cand.count <= 40 && cand.split(separator: " ").count <= 4 {
                            company = cand
                        }
                    }
                }
            }
        }

        // Priority 2: "At <Company>, we / you / our / the" or "Join <Company>"
        if company == nil {
            if let introRegex = try? NSRegularExpression(pattern: "(?:^|[\\n\\.\\?!:]\\s*)(?:At|Join)\\s+([A-Z][A-Za-z0-9\\.\\s&\\-]+?)(?:,\\s*|\\s+(?:we|you|our|the|is|are|develop|build|create|help|empower|deliver)\\b)") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = introRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1 {
                    if let r = Range(match.range(at: 1), in: jobText) {
                        let cand = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                        let forbiddenLocations = ["leidseplein", "amsterdam", "bengaluru", "bangalore", "india", "netherlands", "cupertino", "an early-stage"]
                        if !forbiddenLocations.contains(cand.lowercased()) && cand.count > 1 && cand.count <= 40 && cand.split(separator: " ").count <= 4 {
                            company = cand
                        }
                    }
                }
            }
        }

        // Clean company string
        if var c = company {
            c = c.trimmingCharacters(in: CharacterSet(charactersIn: ".,;:—–-| \t\n"))
            for suffix in [" in", " at", " and", " or", " for", " with"] {
                if c.lowercased().hasSuffix(suffix) {
                    c = String(c.dropLast(suffix.count)).trimmingCharacters(in: .whitespacesAndNewlines)
                }
            }
            company = c
        }

        // 3. Location Extraction
        var location: String? = nil
        let knownLocs = [
            "Bangalore", "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Chennai", "Delhi", "Noida", "Gurgaon", "India",
            "Amsterdam", "Utrecht", "Rotterdam", "Groningen", "Den Haag", "The Hague", "Nederland", "duo.nl", "Rijksoverheid", "Netherlands",
            "Berlin", "Munich", "Frankfurt", "Germany", "London", "UK", "United Kingdom", "Dublin", "Ireland",
            "San Francisco", "Austin", "New York", "Remote"
        ]

        let lines = jobText.components(separatedBy: .newlines).prefix(8)
        for line in lines {
            let cleanL = line.trimmingCharacters(in: CharacterSet(charactersIn: "—–-|:•,; \t\n"))
            for kl in knownLocs {
                if cleanL.lowercased() == kl.lowercased() || cleanL.localizedCaseInsensitiveContains(kl) {
                    location = (["nederland", "duo.nl", "rijksoverheid"].contains(kl.lowercased())) ? "Netherlands" : kl
                    break
                }
            }
            if location != nil { break }
        }

        if location == nil {
            if jobText.localizedCaseInsensitiveContains("nederland") || jobText.localizedCaseInsensitiveContains("duo.nl") || jobText.localizedCaseInsensitiveContains("rijksoverheid") {
                location = "Netherlands"
            }
        }

        // 4. Target Role Extraction
        var role = targetTitle

        // Priority 1: Dutch "Als <Role> bij" or English "As our/a <Role>" pattern
        if role == nil || role?.isEmpty == true {
            if let alsRoleRegex = try? NSRegularExpression(pattern: "(?i)\\bals\\s+((?:Senior|Medior|Junior|Lead)?\\s*(?:Frontend|Front-end|Backend|Back-end|Full\\s*Stack|Software|UI/UX|UI|Web)?\\s*(?:Developer|Engineer|Architect|Ontwikkelaar)\\s*(?:Angular|React|Vue)?)\\s+bij\\s+") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = alsRoleRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1 {
                    if let r = Range(match.range(at: 1), in: jobText) {
                        role = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                    }
                }
            }
        }

        if role == nil || role?.isEmpty == true {
            if let asRoleRegex = try? NSRegularExpression(pattern: "(?i)\\bAs\\s+(?:a|an|our)\\s+((?:Senior|Staff|Lead|Principal|Junior|Mid)?\\s*(?:Frontend|Front-end|Backend|Back-end|Full[\\s-]Stack|Software\\s+Development|Software|UI/UX|UI|Web|Platform)?\\s*(?:Developer|Engineer|Architect))(?:,|\\s|\\n|$)") {
                let range = NSRange(jobText.startIndex..., in: jobText)
                if let match = asRoleRegex.firstMatch(in: jobText, range: range), match.numberOfRanges > 1,
                   let r = Range(match.range(at: 1), in: jobText) {
                    role = String(jobText[r]).trimmingCharacters(in: .whitespacesAndNewlines)
                }
            }
        }

        if role == nil || role?.isEmpty == true {
            var normalizedHead = String(jobText.prefix(600))
            if let camelRx = try? NSRegularExpression(pattern: "([a-z])([A-Z])") {
                normalizedHead = camelRx.stringByReplacingMatches(in: normalizedHead, range: NSRange(normalizedHead.startIndex..., in: normalizedHead), withTemplate: "$1 $2")
            }
            normalizedHead = normalizedHead
                .replacingOccurrences(of: "(?i)\\bfronetend\\b|\\bfrontned\\b", with: "Frontend", options: .regularExpression)
                .replacingOccurrences(of: "(?i)\\bjob\\s*id\\b[^\\n]*", with: "", options: .regularExpression)

            for line in normalizedHead.components(separatedBy: .newlines).prefix(6) {
                let cleanL = line
                    .replacingOccurrences(of: "(?i)\\bposted\\s+\\d+.*$|\\b\\d+\\s*y\\s*[-–]\\s*\\d+\\s*y.*$", with: "", options: .regularExpression)
                    .trimmingCharacters(in: CharacterSet(charactersIn: "—–-|:•,; \t\n"))
                if cleanL.isEmpty { continue }
                let lLow = cleanL.lowercased()
                if (lLow.contains("engineer") || lLow.contains("developer") || lLow.contains("architect") || lLow.contains("lead")) && cleanL.split(separator: " ").count <= 6 {
                    role = cleanL.replacingOccurrences(of: "\\s*[-–—]\\s*", with: " - ", options: .regularExpression)
                    break
                }
                if lLow.hasSuffix("angular") || lLow.hasSuffix("react") {
                    role = "\(cleanL) Engineer"
                    break
                }
            }

            if role == nil {
                let searchStr = normalizedHead + "\n" + jobText
                if let roleRegex = try? NSRegularExpression(pattern: "((?:Technical|Tech|Engineering)\\s+Lead\\s*[-–—:]\\s*(?:Frontend|Front-end|Backend|Back-end|Full\\s*Stack|UI|Web|Mobile|Platform)|(?:Senior|Staff|Lead|Principal|Junior|Mid|Head of)?\\s*(?:Frontend|Front-end|Backend|Back-end|Full\\s*Stack|Software|UI/UX|UI|Web|Platform|Embedded|Firmware|Mobile|iOS|Android|DevOps|Systems)\\s*(?:Angular|React|Vue)?\\s*(?:Engineer|Developer|Architect|Lead|Ontwikkelaar)(?:\\s*(?:Angular|React|Vue))?)", options: [.caseInsensitive]) {
                    let range = NSRange(searchStr.startIndex..., in: searchStr)
                    if let match = roleRegex.firstMatch(in: searchStr, range: range), let r = Range(match.range(at: 1), in: searchStr) {
                        role = String(searchStr[r])
                            .replacingOccurrences(of: "\\s*[-–—]\\s*", with: " - ", options: .regularExpression)
                            .trimmingCharacters(in: .whitespacesAndNewlines)
                    }
                }
            }
        }

        let formattedRole = JobTitleFormatter.format(role ?? "Senior Frontend Engineer")

        // 5. Short headline inference
        if foundTech.count < 4 {
            let rLow = formattedRole.lowercased()
            if rLow.contains("frontend") || rLow.contains("ui") || rLow.contains("web") {
                let defaults = ["Angular", "TypeScript", "Signals", "RxJS", "Frontend Architecture", "State Management", "Design Systems", "Performance Optimization", "Nx Monorepos", "Testing & Automation"]
                for d in defaults where !foundTech.contains(d) {
                    foundTech.append(d)
                }
            }
        }

        return ExtractedJobMetadata(
            keywords: foundTech,
            targetRole: formattedRole,
            targetCompany: company,
            location: location
        )
    }
}
