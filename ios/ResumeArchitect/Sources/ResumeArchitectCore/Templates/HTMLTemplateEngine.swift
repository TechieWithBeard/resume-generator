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
                return "<p style=\"font-weight: 600; margin-bottom: 16px;\">\(cleaned)</p>"
            } else if cleaned.hasPrefix("Best regards,") || cleaned.hasPrefix("Sincerely,") {
                let lines = cleaned.components(separatedBy: .newlines).map { "<div style=\"line-height: 1.4;\">\($0)</div>" }.joined()
                return "<div style=\"margin-top: 24px; font-weight: 500;\">\(lines)</div>"
            } else {
                return "<p style=\"margin-bottom: 14px; line-height: 1.6; text-align: justify;\">\(cleaned)</p>"
            }
        }.joined()

        return """
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <title>\(name) - \(comp) Cover Letter</title>
          <style>
            @page { size: A4; margin: 20mm 15mm 20mm 15mm; }
            body {
              font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
              color: #1e293b;
              margin: 0;
              padding: 40px 48px;
              background: #fff;
              font-size: 11pt;
            }
            .header {
              border-bottom: 2px solid #0284c7;
              padding-bottom: 16px;
              margin-bottom: 24px;
            }
            .name { font-size: 20pt; font-weight: 800; color: #0f172a; letter-spacing: -0.5px; }
            .title { font-size: 12pt; font-weight: 600; color: #0284c7; margin-top: 4px; }
            .contacts { font-size: 9.5pt; color: #64748b; margin-top: 8px; }
            .meta-block {
              display: flex;
              justify-content: space-between;
              font-size: 10pt;
              color: #475569;
              margin-bottom: 20px;
            }
            .subject-banner {
              background: #f0f9ff;
              border-left: 4px solid #0284c7;
              padding: 10px 14px;
              font-weight: 700;
              font-size: 11pt;
              color: #0369a1;
              margin-bottom: 24px;
            }
          </style>
        </head>
        <body>
          <div class="header">
            <div class="name">\(name.uppercased())</div>
            <div class="title">\(resume.title)</div>
            <div class="contacts">
              \(resume.email ?? "") &bull; \(resume.linkedin ?? "") &bull; \(resume.portfolio ?? "")
            </div>
          </div>

          <div class="meta-block">
            <div>
              <strong>To:</strong> The Hiring Team<br>
              <strong>Company:</strong> \(comp)
            </div>
            <div style="text-align: right;">
              <strong>Date:</strong> \(currentDateString())
            </div>
          </div>

          <div class="subject-banner">
            RE: Application for \(role) at \(comp)
          </div>

          <div class="content">
            \(paragraphs)
          </div>
        </body>
        </html>
        """
    }

    private static func renderModern(resume: ResumeData, config: TemplateConfig) -> String {
        let skillsHtml = resume.skills.map { cat, items in
            let badges = items.map { "<span class=\"badge\">\($0)</span>" }.joined(separator: " ")
            return "<div class=\"skill-category\"><strong>\(cat):</strong> \(badges)</div>"
        }.joined()

        let experienceHtml = resume.experience.map { exp in
            let bullets = exp.highlights.map { "<li>\($0)</li>" }.joined()
            return """
            <div class=\"exp-item\">
              <div class=\"exp-header\">
                <span class=\"exp-role\">\(exp.role)</span>
                <span class=\"exp-period\">\(exp.period)</span>
              </div>
              <div class=\"exp-company\">\(exp.company) \(exp.location != nil ? "• \(exp.location!)" : "")</div>
              <ul class=\"exp-bullets\">\(bullets)</ul>
            </div>
            """
        }.joined()

        let educationHtml = resume.education.map { edu in
            """
            <div class=\"edu-item\">
              <span class=\"edu-degree\">\(edu.degree)</span> &bull; 
              <span class=\"edu-school\">\(edu.institution)</span> 
              <span class=\"edu-period\">(\(edu.period))</span>
            </div>
            """
        }.joined()

        return """
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset=\"utf-8\">
          <title>\(resume.name) - Resume</title>
          <style>
            @page { size: A4; margin: 12mm 15mm 12mm 15mm; }
            body {
              font-family: \(config.fontFamily);
              font-size: \(config.fontSize);
              line-height: \(config.lineHeight);
              color: \(config.textColor);
              margin: 0; padding: 24px 32px;
              background: #fff;
            }
            .header { border-bottom: 2.5px solid \(config.primaryColor); padding-bottom: 12px; margin-bottom: 14px; }
            .name { font-size: 19pt; font-weight: 800; color: #0f172a; margin: 0; letter-spacing: -0.3px; }
            .title { font-size: 12pt; font-weight: 600; color: \(config.primaryColor); margin: 3px 0; }
            .tagline { font-size: 9.5pt; color: #475569; font-style: italic; margin-bottom: 6px; }
            .contacts { font-size: 9pt; color: #64748b; }
            .section { margin-bottom: 13px; }
            .section-title {
              font-size: 11pt; font-weight: 700; color: \(config.primaryColor);
              text-transform: uppercase; letter-spacing: 0.8px;
              border-bottom: 1px solid #e2e8f0; padding-bottom: 3px; margin-bottom: 8px;
            }
            .summary-text { text-align: justify; margin: 0; }
            .exp-item { margin-bottom: 11px; page-break-inside: avoid; }
            .exp-header { display: flex; justify-content: space-between; font-weight: 700; color: #0f172a; }
            .exp-company { font-weight: 600; color: #475569; font-size: 9.5pt; margin-bottom: 4px; }
            .exp-period { font-size: 9pt; color: #64748b; }
            .exp-bullets { margin: 4px 0 0 18px; padding: 0; }
            .exp-bullets li { margin-bottom: 3px; text-align: justify; }
            .skill-category { margin-bottom: 5px; line-height: 1.5; }
            .badge {
              display: inline-block; background: #f1f5f9; color: #334155;
              padding: 1.5px 6px; border-radius: 4px; font-size: 8.5pt; margin: 1px 2px;
              border: 1px solid #e2e8f0; font-weight: 500;
            }
            .edu-item { margin-bottom: 4px; font-size: 9.5pt; }
            .edu-degree { font-weight: 700; color: #0f172a; }
            .edu-school { color: #475569; }
            .edu-period { color: #64748b; font-size: 9pt; }
          </style>
        </head>
        <body>
          <div class=\"header\">
            <h1 class=\"name\">\(resume.name.uppercased())</h1>
            <div class=\"title\">\(resume.title)</div>
            \(resume.tagline != nil ? "<div class=\"tagline\">\(resume.tagline!)</div>" : "")
            <div class=\"contacts\">
              \(resume.location != nil ? "\(resume.location!) &bull; " : "")
              \(resume.email != nil ? "\(resume.email!) &bull; " : "")
              \(resume.linkedin != nil ? "\(resume.linkedin!) &bull; " : "")
              \(resume.portfolio ?? "")
            </div>
          </div>

          <div class=\"section\">
            <div class=\"section-title\">Executive Summary</div>
            <p class=\"summary-text\">\(resume.summary)</p>
          </div>

          <div class=\"section\">
            <div class=\"section-title\">Core Competencies & Technologies</div>
            \(skillsHtml)
          </div>

          <div class=\"section\">
            <div class=\"section-title\">Professional Experience</div>
            \(experienceHtml)
          </div>

          <div class=\"section\">
            <div class=\"section-title\">Education</div>
            \(educationHtml)
          </div>
        </body>
        </html>
        """
    }

    private static func renderExecutive(resume: ResumeData, config: TemplateConfig) -> String {
        return renderModern(resume: resume, config: config)
    }

    private static func renderCompact(resume: ResumeData, config: TemplateConfig) -> String {
        return renderModern(resume: resume, config: config)
    }

    private static func renderExecutiveCV(resume: ResumeData, config: TemplateConfig) -> String {
        var baseHtml = renderModern(resume: resume, config: config)
        if !resume.projects.isEmpty {
            let projectsHtml = resume.projects.map { p in
                """
                <div style=\"margin-bottom: 8px; page-break-inside: avoid;\">
                  <strong>\(p.name)</strong> (\(p.period ?? "Architecture Initiative"))<br>
                  <span style=\"color: #475569;\">\(p.description)</span><br>
                  <span style=\"font-size: 8.5pt; color: #0284c7;\">Stack: \(p.technologies.joined(separator: ", "))</span>
                </div>
                """
            }.joined()

            let projectSection = """
            <div class=\"section\" style=\"page-break-before: auto;\">
              <div class=\"section-title\">Key Architecture Projects & Technical Leadership</div>
              \(projectsHtml)
            </div>
            """
            baseHtml = baseHtml.replacingOccurrences(of: "</body>", with: "\(projectSection)</body>")
        }
        return baseHtml
    }

    private static func currentDateString() -> String {
        let formatter = DateFormatter()
        formatter.dateStyle = .long
        return formatter.string(from: Date())
    }
}
