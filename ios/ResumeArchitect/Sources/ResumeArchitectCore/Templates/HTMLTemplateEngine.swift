import Foundation

public enum HTMLTemplateEngine {
    public static func render(
        resume: ResumeData,
        templateId: String = "modern",
        config: TemplateConfig? = nil
    ) -> String {
        let actualConfig = config ?? TemplateConfig(templateId: templateId)

        switch templateId {
        case "cv_executive":
            return renderExecutiveCV(resume: resume, config: actualConfig)
        case "executive":
            return renderExecutive(resume: resume, config: actualConfig)
        case "compact":
            return renderCompact(resume: resume, config: actualConfig)
        default:
            return renderModern(resume: resume, config: actualConfig)
        }
    }

    public static func escapeHTML(_ text: String) -> String {
        text
            .replacingOccurrences(of: "&", with: "&amp;")
            .replacingOccurrences(of: "<", with: "&lt;")
            .replacingOccurrences(of: ">", with: "&gt;")
            .replacingOccurrences(of: "\"", with: "&quot;")
    }

    public static func formatSkillCategory(_ raw: String) -> String {
        let withSpaces = raw
            .replacingOccurrences(of: "([a-z0-9])([A-Z])", with: "$1 $2", options: .regularExpression)
            .replacingOccurrences(of: "_", with: " ")
        return withSpaces.capitalized
    }

    public static func formatURL(_ rawURL: String?, platform: String = "") -> (href: String, label: String) {
        guard let rawInput = rawURL?.trimmingCharacters(in: .whitespacesAndNewlines), !rawInput.isEmpty else {
            return ("", "")
        }
        let platformLow = platform.lowercased()
        let rawLow = rawInput.lowercased()

        if platformLow == "linkedin" || rawLow.contains("linkedin.com") || rawLow.hasPrefix("linkedin/") {
            var clean = rawInput
            while let regex = try? NSRegularExpression(pattern: "^(?:https?://)?(?:www\\.)?linkedin\\.com/(?:in/)?", options: [.caseInsensitive]) {
                let r = NSRange(clean.startIndex..., in: clean)
                let next = regex.stringByReplacingMatches(in: clean, options: [], range: r, withTemplate: "")
                if next == clean { break }
                clean = next
            }
            if let regex = try? NSRegularExpression(pattern: "^linkedin/(?:in/)?", options: [.caseInsensitive]) {
                let r = NSRange(clean.startIndex..., in: clean)
                clean = regex.stringByReplacingMatches(in: clean, options: [], range: r, withTemplate: "")
            }
            clean = clean.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
            let href = clean.isEmpty ? "https://www.linkedin.com" : "https://www.linkedin.com/in/\(clean)"
            let label = clean.isEmpty ? "LinkedIn" : "linkedin.com/in/\(clean)"
            return (href, label)
        }

        if platformLow == "github" || rawLow.contains("github.com") || rawLow.hasPrefix("github/") {
            var clean = rawInput
            while let regex = try? NSRegularExpression(pattern: "^(?:https?://)?(?:www\\.)?github\\.com/", options: [.caseInsensitive]) {
                let r = NSRange(clean.startIndex..., in: clean)
                let next = regex.stringByReplacingMatches(in: clean, options: [], range: r, withTemplate: "")
                if next == clean { break }
                clean = next
            }
            if let regex = try? NSRegularExpression(pattern: "^github/", options: [.caseInsensitive]) {
                let r = NSRange(clean.startIndex..., in: clean)
                clean = regex.stringByReplacingMatches(in: clean, options: [], range: r, withTemplate: "")
            }
            clean = clean.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
            let href = clean.isEmpty ? "https://github.com" : "https://github.com/\(clean)"
            let label = clean.isEmpty ? "GitHub" : "github.com/\(clean)"
            return (href, label)
        }

        let href = (rawLow.hasPrefix("http://") || rawLow.hasPrefix("https://")) ? rawInput : "https://\(rawInput)"
        var label = rawInput
        if let regex = try? NSRegularExpression(pattern: "^https?://(?:www\\.)?", options: [.caseInsensitive]) {
            let r = NSRange(label.startIndex..., in: label)
            label = regex.stringByReplacingMatches(in: label, options: [], range: r, withTemplate: "")
        }
        label = label.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        return (href, label.isEmpty ? "Portfolio" : label)
    }

    private static func buildContactsHTML(resume: ResumeData, showIcons: Bool) -> String {
        var items: [String] = []
        if let phone = resume.phone, !phone.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            let icon = showIcons ? "<span class=\"contact-icon\">📞 </span>" : ""
            items.append("<span class=\"contact-item\">\(icon)\(escapeHTML(phone))</span>")
        }
        if let email = resume.email, !email.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            let icon = showIcons ? "<span class=\"contact-icon\">✉ </span>" : ""
            items.append("<span class=\"contact-item\">\(icon)\(escapeHTML(email))</span>")
        }
        if let li = resume.linkedin, !li.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            let (href, label) = formatURL(li, platform: "linkedin")
            let icon = showIcons ? "<span class=\"contact-icon\">🔗 </span>" : ""
            items.append("<span class=\"contact-item\">\(icon)<a href=\"\(escapeHTML(href))\" target=\"_blank\" rel=\"noopener noreferrer\">\(escapeHTML(label))</a></span>")
        }
        if let gh = resume.github, !gh.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            let (href, label) = formatURL(gh, platform: "github")
            let icon = showIcons ? "<span class=\"contact-icon\">💻 </span>" : ""
            items.append("<span class=\"contact-item\">\(icon)<a href=\"\(escapeHTML(href))\" target=\"_blank\" rel=\"noopener noreferrer\">\(escapeHTML(label))</a></span>")
        }
        if let port = resume.portfolio, !port.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            let (href, label) = formatURL(port, platform: "portfolio")
            let icon = showIcons ? "<span class=\"contact-icon\">🌐 </span>" : ""
            items.append("<span class=\"contact-item\">\(icon)<a href=\"\(escapeHTML(href))\" target=\"_blank\" rel=\"noopener noreferrer\">\(escapeHTML(label))</a></span>")
        }
        if let loc = resume.location, !loc.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            let icon = showIcons ? "<span class=\"contact-icon\">📍 </span>" : ""
            items.append("<span class=\"contact-item\">\(icon)\(escapeHTML(loc))</span>")
        }
        return items.joined(separator: "")
    }

    public static func renderHiringNote(
        resume: ResumeData,
        noteText: String,
        targetRole: String,
        company: String? = nil
    ) -> String {
        let comp = company ?? "Hiring Organization"
        let role = JobTitleFormatter.format(targetRole)
        let name = resume.name

        let paragraphs = noteText.components(separatedBy: "\n\n").map { p in
            let cleaned = p.trimmingCharacters(in: .whitespacesAndNewlines)
            if cleaned.hasPrefix("Hi ") || cleaned.hasPrefix("Dear ") {
                return "<p style=\"font-weight: 600; margin-bottom: 16px;\">\(escapeHTML(cleaned))</p>"
            } else if cleaned.hasPrefix("Best regards,") || cleaned.hasPrefix("Sincerely,") {
                let lines = cleaned.components(separatedBy: .newlines).map { "<div style=\"line-height: 1.4;\">\(escapeHTML($0))</div>" }.joined()
                return "<div style=\"margin-top: 24px; font-weight: 500;\">\(lines)</div>"
            } else {
                return "<p style=\"margin-bottom: 14px; line-height: 1.6; text-align: justify;\">\(escapeHTML(cleaned))</p>"
            }
        }.joined()

        let contacts = buildContactsHTML(resume: resume, showIcons: false)

        return """
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <meta name="viewport" content="width=device-width, initial-scale=1.0">
          <title>\(escapeHTML(name)) - \(escapeHTML(comp)) Cover Letter</title>
          <style>
            @page { size: letter portrait; margin: 16mm 14mm; }
            body {
              font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
              color: #1e293b;
              margin: 0;
              padding: 28px 34px;
              background: #fff;
              font-size: 10.5pt;
            }
            .header {
              border-bottom: 2px solid #0284c7;
              padding-bottom: 12px;
              margin-bottom: 20px;
            }
            .name { font-size: 20pt; font-weight: 800; color: #0f172a; letter-spacing: -0.5px; }
            .title { font-size: 11.5pt; font-weight: 600; color: #0284c7; margin-top: 3px; }
            .contacts { display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 9pt; color: #475569; margin-top: 8px; }
            .contacts a { color: #0284c7; text-decoration: none; }
            .meta-block {
              display: flex;
              justify-content: space-between;
              font-size: 9.5pt;
              color: #475569;
              margin-bottom: 18px;
            }
            .subject-banner {
              background: #f0f9ff;
              border-left: 4px solid #0284c7;
              padding: 10px 14px;
              font-weight: 700;
              font-size: 10.5pt;
              color: #0369a1;
              margin-bottom: 20px;
            }
          </style>
        </head>
        <body>
          <div class="header">
            <div class="name">\(escapeHTML(name))</div>
            <div class="title">\(escapeHTML(resume.title))</div>
            <div class="contacts">\(contacts)</div>
          </div>

          <div class="meta-block">
            <div>
              <strong>To:</strong> The Hiring Team<br>
              <strong>Company:</strong> \(escapeHTML(comp))
            </div>
            <div style="text-align: right;">
              <strong>Date:</strong> \(escapeHTML(currentDateString()))
            </div>
          </div>

          <div class="subject-banner">
            RE: Application for \(escapeHTML(role)) at \(escapeHTML(comp))
          </div>

          <div class="content">
            \(paragraphs)
          </div>
        </body>
        </html>
        """
    }

    private static func onePageOverrideCSS(_ config: TemplateConfig) -> String {
        guard config.strictOnePage else { return "" }
        return """
        @page { size: letter portrait; margin: 8mm 10mm; }
        body { font-size: 10.8px !important; line-height: 1.32 !important; }
        .resume-paper { padding: 18px 24px !important; }
        .header { margin-bottom: 8px !important; padding-bottom: 7px !important; }
        .name { font-size: 19pt !important; }
        .contacts { margin-top: 4px !important; gap: 4px 10px !important; font-size: 8.2pt !important; }
        .section { margin-bottom: 8px !important; }
        .section-title { margin: 8px 0 4px 0 !important; font-size: 9.5pt !important; padding-bottom: 2px !important; }
        .exp-item { margin-bottom: 6px !important; padding-bottom: 5px !important; }
        .exp-bullets li { margin-bottom: 2px !important; }
        """
    }

    private static func renderModern(resume: ResumeData, config: TemplateConfig) -> String {
        let contacts = buildContactsHTML(resume: resume, showIcons: config.showIcons)
        let orderedSkills = resume.skills.sorted { $0.key < $1.key }
        let skillPills = orderedSkills.flatMap { _, items in
            items.map { "<span class=\"skill-pill\">\(escapeHTML($0))</span>" }
        }.joined(separator: "")

        let experienceHtml = resume.experience.map { exp in
            let bullets = exp.highlights.map { "<li>\(escapeHTML($0))</li>" }.joined()
            let loc = exp.location.map { " • \(escapeHTML($0))" } ?? ""
            return """
            <div class="exp-item">
              <div class="exp-role">\(escapeHTML(exp.role))</div>
              <div class="exp-company">\(escapeHTML(exp.company))</div>
              <div class="exp-meta">\(escapeHTML(exp.period))\(loc)</div>
              <ul class="exp-bullets">\(bullets)</ul>
            </div>
            """
        }.joined()

        let educationHtml = resume.education.map { edu in
            """
            <div class="side-entry">
              <div class="side-entry-title">\(escapeHTML(edu.degree))</div>
              <div class="side-entry-sub">\(escapeHTML(edu.institution))</div>
              <div class="side-entry-meta">\(escapeHTML(edu.period))</div>
            </div>
            """
        }.joined()

        let taglineHtml = (config.showTagline && !(resume.tagline ?? "").isEmpty)
            ? "<div class=\"title-tagline\">\(escapeHTML(resume.title)) &bull; \(escapeHTML(resume.tagline ?? ""))</div>"
            : "<div class=\"title-tagline\">\(escapeHTML(resume.title))</div>"

        return """
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <meta name="viewport" content="width=device-width, initial-scale=1.0">
          <title>\(escapeHTML(resume.name)) - Resume</title>
          <style>
            @page { size: letter portrait; margin: 12mm 14mm; }
            * { box-sizing: border-box; margin: 0; padding: 0; }
            body {
              font-family: \(config.fontFamily);
              font-size: \(config.fontSize);
              line-height: \(config.lineHeight);
              color: \(config.textColor);
              background: #fff;
            }
            .resume-paper { padding: 20px 24px; max-width: 840px; margin: 0 auto; }
            .header { margin-bottom: 12px; }
            .name { font-size: 20pt; font-weight: 800; color: \(config.accentColor); letter-spacing: -0.4px; line-height: 1.1; }
            .title-tagline { font-size: 9.8pt; font-weight: 600; color: #334155; margin-top: 3px; }
            .contacts { display: flex; flex-wrap: wrap; gap: 5px 12px; font-size: 8.5pt; color: #475569; margin-top: 6px; }
            .contact-item { display: inline-flex; align-items: center; gap: 3px; }
            .contact-item a { color: \(config.accentColor); text-decoration: none; }
            .columns { display: grid; grid-template-columns: 1.58fr 1fr; column-gap: 18px; align-items: start; }
            .section { margin-bottom: 11px; }
            .section-title {
              font-size: 9.5pt; font-weight: 700; color: \(config.accentColor);
              text-transform: uppercase; letter-spacing: 0.7px;
              border-bottom: 1.5px solid \(config.accentColor); padding-bottom: 2px; margin-bottom: 7px;
            }
            .summary-text { font-size: 9.8pt; line-height: 1.46; color: #334155; }
            .exp-item { margin-bottom: 11px; padding-bottom: 9px; border-bottom: 1px dashed #cbd5e1; page-break-inside: avoid; }
            .exp-item:last-child { border-bottom: none; padding-bottom: 0; }
            .exp-role { font-weight: 700; font-size: 10.5pt; color: #0f172a; }
            .exp-company { font-weight: 600; font-size: 9.5pt; color: \(config.accentColor); }
            .exp-meta { font-size: 8.6pt; color: #64748b; margin: 2px 0 5px 0; }
            .exp-bullets { margin-left: 16px; }
            .exp-bullets li { margin-bottom: 3.5px; font-size: 9.6pt; line-height: 1.45; }
            .skills-grid { display: flex; flex-wrap: wrap; gap: 4.5px; }
            .skill-pill {
              display: inline-block; background: #f8fafc; color: #1e293b;
              border: 1px solid #cbd5e1; border-radius: 4px;
              padding: 2.5px 7px; font-size: 8.4pt; font-weight: 500;
            }
            .side-entry { margin-bottom: 7px; }
            .side-entry-title { font-weight: 700; font-size: 8.8pt; color: #0f172a; }
            .side-entry-sub { font-size: 8.3pt; color: #475569; }
            .side-entry-meta { font-size: 7.8pt; color: #64748b; }
            @media (max-width: 520px) {
              .columns { grid-template-columns: 1fr; }
            }
            \(onePageOverrideCSS(config))
          </style>
        </head>
        <body>
          <div class="resume-paper">
            <div class="header">
              <h1 class="name">\(escapeHTML(resume.name))</h1>
              \(taglineHtml)
              <div class="contacts">\(contacts)</div>
            </div>

            <div class="columns">
              <div class="col-main">
                <div class="section">
                  <div class="section-title">Experience</div>
                  \(experienceHtml)
                </div>
              </div>
              <div class="col-side">
                <div class="section">
                  <div class="section-title">Summary</div>
                  <p class="summary-text">\(escapeHTML(resume.summary))</p>
                </div>
                <div class="section">
                  <div class="section-title">Skills</div>
                  <div class="skills-grid">\(skillPills)</div>
                </div>
                \(config.showEducation && !resume.education.isEmpty ? "<div class=\"section\"><div class=\"section-title\">Education</div>\(educationHtml)</div>" : "")
              </div>
            </div>
          </div>
        </body>
        </html>
        """
    }

    private static func renderExecutive(resume: ResumeData, config: TemplateConfig) -> String {
        let contacts = buildContactsHTML(resume: resume, showIcons: config.showIcons)
        let skillsHtml = resume.skills.sorted(by: { $0.key < $1.key }).map { cat, items in
            "<div style=\"margin-bottom: 3px;\"><strong>\(escapeHTML(formatSkillCategory(cat))):</strong> \(escapeHTML(items.joined(separator: ", ")))</div>"
        }.joined()

        let experienceHtml = resume.experience.map { exp in
            let bullets = exp.highlights.map { "<li>\(escapeHTML($0))</li>" }.joined()
            let loc = exp.location.map { " — \(escapeHTML($0))" } ?? ""
            return """
            <div class="exp-item">
              <div class="exp-header">
                <span class="exp-role">\(escapeHTML(exp.role))</span>
                <span class="exp-period">\(escapeHTML(exp.period))</span>
              </div>
              <div class="exp-company">\(escapeHTML(exp.company))\(loc)</div>
              <ul class="exp-bullets">\(bullets)</ul>
            </div>
            """
        }.joined()

        let educationHtml = resume.education.map { edu in
            """
            <div class="edu-row">
              <span><strong>\(escapeHTML(edu.degree))</strong>, \(escapeHTML(edu.institution))</span>
              <span class="edu-period">\(escapeHTML(edu.period))</span>
            </div>
            """
        }.joined()

        let taglineHtml = (config.showTagline && !(resume.tagline ?? "").isEmpty)
            ? " &bull; \(escapeHTML(resume.tagline ?? ""))"
            : ""

        return """
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <meta name="viewport" content="width=device-width, initial-scale=1.0">
          <title>\(escapeHTML(resume.name)) - Executive Resume</title>
          <style>
            @page { size: letter portrait; margin: 9mm 11mm; }
            * { box-sizing: border-box; }
            body {
              font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
              font-size: 10pt;
              line-height: 1.36;
              color: #111827;
              margin: 0;
              background: #fff;
            }
            .resume-paper { padding: 22px 28px; max-width: 840px; margin: 0 auto; }
            .header { border-bottom: 2px solid \(config.accentColor); padding-bottom: 10px; margin-bottom: 12px; }
            .name { font-size: 21pt; font-weight: 800; color: \(config.accentColor); margin: 0 0 2px 0; }
            .title-tagline { font-size: 10pt; font-style: italic; color: #334155; }
            .contacts { display: flex; flex-wrap: wrap; gap: 5px 12px; font-size: 8.8pt; color: #475569; margin-top: 6px; }
            .contact-item { display: inline-flex; align-items: center; gap: 3px; }
            .contact-item a { color: \(config.accentColor); text-decoration: none; }
            .section { margin-bottom: 11px; }
            .section-title {
              font-size: 10pt; font-weight: 700; text-transform: uppercase;
              letter-spacing: 0.7px; color: \(config.accentColor);
              border-bottom: 1.5px solid \(config.accentColor); padding-bottom: 2px; margin-bottom: 7px;
            }
            .exp-item { margin-bottom: 9px; padding-bottom: 7px; border-bottom: 1px solid #e5e7eb; page-break-inside: avoid; }
            .exp-item:last-child { border-bottom: none; }
            .exp-header { display: flex; justify-content: space-between; font-weight: 700; }
            .exp-role { color: \(config.primaryColor); }
            .exp-period { font-size: 8.8pt; color: #4b5563; }
            .exp-company { font-style: italic; color: \(config.accentColor); font-size: 9.2pt; margin-bottom: 3px; }
            .exp-bullets { margin: 2px 0 0 18px; padding: 0; }
            .exp-bullets li { margin-bottom: 2.5px; font-size: 9.2pt; }
            .edu-row { display: flex; justify-content: space-between; font-size: 9.2pt; margin-bottom: 3px; }
            .edu-period { color: #64748b; }
            \(onePageOverrideCSS(config))
          </style>
        </head>
        <body>
          <div class="resume-paper">
            <div class="header">
              <h1 class="name">\(escapeHTML(resume.name))</h1>
              <div class="title-tagline">\(escapeHTML(resume.title))\(taglineHtml)</div>
              <div class="contacts">\(contacts)</div>
            </div>

            <div class="section">
              <div class="section-title">Summary</div>
              <p style="margin:0; font-size: 9.3pt;">\(escapeHTML(resume.summary))</p>
            </div>

            <div class="section">
              <div class="section-title">Core Competencies</div>
              <div style="font-size: 9pt;">\(skillsHtml)</div>
            </div>

            <div class="section">
              <div class="section-title">Professional Experience</div>
              \(experienceHtml)
            </div>

            \(config.showEducation && !resume.education.isEmpty ? "<div class=\"section\"><div class=\"section-title\">Education</div>\(educationHtml)</div>" : "")
          </div>
        </body>
        </html>
        """
    }

    private static func renderCompact(resume: ResumeData, config: TemplateConfig) -> String {
        var compactCfg = config
        compactCfg.strictOnePage = true
        return renderModern(resume: resume, config: compactCfg)
    }

    private static func renderExecutiveCV(resume: ResumeData, config: TemplateConfig) -> String {
        let contacts = buildContactsHTML(resume: resume, showIcons: config.showIcons)
        let targetRole = resume.targetRole ?? resume.title
        let targetCompany = resume.targetCompany ?? "Target Organization"

        let skillCards = resume.skills.sorted(by: { $0.key < $1.key }).map { cat, items in
            let pills = items.map { "<span class=\"pill\">\(escapeHTML($0))</span>" }.joined(separator: " ")
            return "<div class=\"card\"><strong>\(escapeHTML(formatSkillCategory(cat)))</strong><div>\(pills)</div></div>"
        }.joined()

        let scopeCards = resume.experience.map { exp in
            let scopeText = (exp.scope?.isEmpty == false) ? exp.scope! : exp.highlights.prefix(2).joined(separator: " ")
            return """
            <div class="scope-box">
              <div><strong>\(escapeHTML(exp.role))</strong> &bull; <span style="color:#0284c7;">\(escapeHTML(exp.company))</span> (\(escapeHTML(exp.period)))</div>
              <p style="margin:4px 0 0 0; font-size:9.3pt; color:#334155;">\(escapeHTML(scopeText))</p>
            </div>
            """
        }.joined()

        let eduHtml = resume.education.map { edu in
            "<div style=\"font-size:9.3pt; margin-bottom:3px;\"><strong>\(escapeHTML(edu.degree))</strong> — \(escapeHTML(edu.institution)) (\(escapeHTML(edu.period)))</div>"
        }.joined()

        return """
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <meta name="viewport" content="width=device-width, initial-scale=1.0">
          <title>\(escapeHTML(resume.name)) - Executive CV</title>
          <style>
            @page { size: a4 portrait; margin: 12mm 13mm; }
            body {
              font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
              font-size: 9.8pt; line-height: 1.45; color: #1e293b; margin: 0; padding: 24px 28px; background: #fff;
            }
            .header { border-bottom: 2.5px solid #0f172a; padding-bottom: 10px; margin-bottom: 16px; }
            .name { font-size: 20pt; font-weight: 800; color: #0f172a; margin: 0; }
            .subtitle { font-size: 10.5pt; color: #0284c7; font-weight: 600; margin-top: 2px; }
            .contacts { display: flex; flex-wrap: wrap; gap: 5px 12px; font-size: 8.8pt; color: #475569; margin-top: 6px; }
            .contact-item a { color: #0284c7; text-decoration: none; }
            .section { margin-bottom: 14px; }
            .section-title { font-size: 10.5pt; font-weight: 700; text-transform: uppercase; color: #0f172a; border-bottom: 1.5px solid #cbd5e1; padding-bottom: 3px; margin-bottom: 8px; }
            .letter-box { background: #f8fafc; border-left: 4px solid #0f172a; padding: 10px 14px; border-radius: 0 6px 6px 0; }
            .scope-box { border-left: 3px solid #0284c7; padding: 6px 10px; margin-bottom: 8px; page-break-inside: avoid; }
            .card { margin-bottom: 6px; }
            .pill { display: inline-block; background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 4px; padding: 1.5px 6px; font-size: 8pt; margin: 2px 3px 0 0; }
          </style>
        </head>
        <body>
          <div class="header">
            <h1 class="name">\(escapeHTML(resume.name))</h1>
            <div class="subtitle">\(escapeHTML(resume.title)) &bull; Curriculum Vitae for \(escapeHTML(targetRole)) (\(escapeHTML(targetCompany)))</div>
            <div class="contacts">\(contacts)</div>
          </div>

          <div class="section">
            <div class="section-title">Why \(escapeHTML(targetCompany))?</div>
            <div class="letter-box">\(escapeHTML(resume.whyCompany ?? resume.summary))</div>
          </div>

          <div class="section">
            <div class="section-title">Executive Value Proposition — Alignment for \(escapeHTML(targetRole))</div>
            <div class="letter-box">\(escapeHTML(resume.whyFit ?? resume.summary))</div>
          </div>

          <div class="section">
            <div class="section-title">Role Scope & Architectural Impact</div>
            \(scopeCards)
          </div>

          <div class="section">
            <div class="section-title">Verified Competencies</div>
            \(skillCards)
          </div>

          <div class="section">
            <div class="section-title">Education</div>
            \(eduHtml)
          </div>
        </body>
        </html>
        """
    }

    private static func currentDateString() -> String {
        let formatter = DateFormatter()
        formatter.dateStyle = .long
        return formatter.string(from: Date())
    }
}
