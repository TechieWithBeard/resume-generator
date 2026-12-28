"""
Unit test suite for the Resume Generator backend.
Tests:
- Base Resume loading & persistence
- HTML template rendering & print styling
- Deterministic anti-hallucination verification
- Stream event generation
"""

import unittest
import asyncio
import importlib
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from backend.app.models.resume import (
    ResumeData,
    ExperienceItem,
    EducationItem,
    JobInput,
    LLMConfig,
    TemplateConfig,
)
from backend.app.services.resume_store import resume_store
from backend.app.services.template_engine import template_engine
from backend.app.services.generator_chain import generator_chain
from backend.app.services.linkedin_extractor import linkedin_extractor


class TestResumeGenerator(unittest.TestCase):

    def setUp(self):
        self.sample_base = ResumeData(
            name="Test Engineer",
            title="Senior Frontend Architect",
            summary="Proven experience building enterprise web systems.",
            experience=[
                ExperienceItem(
                    role="Senior Engineer",
                    company="Alpha Corp",
                    period="2022 – Present",
                    highlights=["Architected Angular monorepo", "Reduced build times by 30%"]
                ),
                ExperienceItem(
                    role="Frontend Developer",
                    company="Beta LLC",
                    period="2019 – 2022",
                    highlights=["Built design system components"]
                )
            ],
            education=[
                EducationItem(
                    degree="B.S. in Computer Science",
                    institution="State University",
                    period="2015 – 2019"
                )
            ],
            skills={
                "frontend": ["Angular", "TypeScript", "Signals"],
                "tooling": ["Git", "Nx"]
            }
        )

    def test_resume_store_loading(self):
        """Verifies base resume can be retrieved and validated."""
        res = resume_store.get_base_resume()
        self.assertIsNotNone(res.name)
        self.assertTrue(len(res.experience) > 0)
        self.assertIn("frontendArchitecture", res.skills)

    def test_template_rendering(self):
        """Verifies HTML templates render valid HTML with required sections."""
        for tmpl in ["modern", "executive", "compact"]:
            html = template_engine.render(self.sample_base, template_id=tmpl)
            self.assertIn("Test Engineer", html)
            self.assertIn("Senior Frontend Architect", html)
            self.assertIn("Alpha Corp", html)
            self.assertIn("State University", html)
            self.assertIn("@media print", html)

    def test_anti_hallucination_guardrails(self):
        """Verifies deterministic anti-hallucination engine catches unauthorized companies and degrees."""
        rogue_resume = self.sample_base.model_copy(deep=True)
        # Attempt to insert a fake company
        rogue_resume.experience.append(
            ExperienceItem(
                role="CTO",
                company="Fake Unicorn Inc.",
                period="2024 – Present",
                highlights=["Fabricated experience"]
            )
        )
        # Attempt to insert a fake degree
        rogue_resume.education[0].institution = "MIT Stanford Fake Institute"

        verified, audit = generator_chain._verify_anti_hallucination(self.sample_base, rogue_resume)

        # Confirm rogue company was reverted or warning logged
        checks = {item.check: item.status for item in audit}
        self.assertIn("Employer Invariance", checks)
        self.assertIn("Education Invariance", checks)
        self.assertEqual(checks["Employer Invariance"], "WARNING")
        self.assertEqual(checks["Education Invariance"], "WARNING")
        # Ensure fake education was reverted
        self.assertEqual(verified.education[0].institution, "State University")

    def test_generator_stream(self):
        """Verifies streaming generator yields all required event types."""
        async def run_stream():
            job_in = JobInput(
                job_description="Seeking a Senior Angular Architect skilled in TypeScript, Signals, and Nx monorepos."
            )
            cfg = LLMConfig(provider="heuristic")
            events = []
            async for ev in generator_chain.generate_stream(job_in, self.sample_base, cfg):
                events.append(ev)
            return events

        events = asyncio.run(run_stream())
        types = [e["type"] for e in events]
        self.assertIn("step", types)
        self.assertIn("thought", types)
        self.assertIn("audit", types)
        self.assertIn("complete", types)

        # Check complete event payload
        complete_event = next(e for e in events if e["type"] == "complete")
        self.assertIn("resume", complete_event)
        self.assertIn("html", complete_event)
        self.assertIn("audit", complete_event)

    def test_linkedin_url_parser(self):
        """Verifies LinkedIn job ID extraction from standard URL formats."""
        url1 = "https://www.linkedin.com/jobs/view/senior-angular-developer-at-tech-corp-4123891045"
        self.assertEqual(linkedin_extractor.extract_job_id(url1), "4123891045")
        url2 = "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=3981726354"
        self.assertEqual(linkedin_extractor.extract_job_id(url2), "3981726354")

    def test_cv_executive_template_rendering(self):
        """Verifies cv_executive template renders projects, certs, publications, role scope, target banner, and page break rules."""
        from backend.app.models.resume import ProjectItem, CertificationItem
        cv_resume = self.sample_base.model_copy(deep=True)
        cv_resume.document_type = "cv"
        cv_resume.target_role = "Senior Frontend Developer"
        cv_resume.target_company = "Rentman"
        cv_resume.experience[0].scope = "Lead Frontend Architect directing architecture across European teams."
        cv_resume.experience[0].technologies = ["Angular 20", "Nx", "TypeScript", "Signals"]
        cv_resume.experience.append(
            ExperienceItem(
                role="Senior Frontend Engineer",
                company="Maistering B.V.",
                period="2019 – 2022",
                highlights=["Delivered enterprise platforms for Netherlands client."],
            )
        )
        cv_resume.projects = [
            ProjectItem(
                name="Enterprise Monorepo Modernization",
                role="Lead Architect",
                period="2023 – 2024",
                description="Engineered microfrontend architecture for global logistics.",
                technologies=["Angular", "Nx", "RxJS"],
                url="https://example.com/project",
            )
        ]
        cv_resume.certifications = [
            CertificationItem(
                name="AWS Certified Solutions Architect",
                issuer="Amazon Web Services",
                year="2023",
                credential_id="AWS-12345",
            )
        ]
        cv_resume.publications = ["High-Scale UI Architecture in Modern Enterprise Web (2024)"]

        html = template_engine.render(cv_resume, template_id="cv_executive")
        self.assertIn("Curriculum Vitae", html)
        self.assertIn("Senior Frontend Developer", html)
        self.assertIn("Rentman", html)
        self.assertIn("TARGET ROLE ALIGNMENT", html)
        self.assertIn("SCOPE &amp; LEADERSHIP" if "&amp;" in html else "SCOPE & LEADERSHIP", html)
        self.assertIn("Lead Frontend Architect directing architecture across European teams", html)
        self.assertIn("Environment:", html)
        self.assertIn("competency-card", html)
        self.assertIn("Enterprise Monorepo Modernization", html)
        self.assertIn("Lead Architect", html)
        self.assertIn("Architecture Stack:", html)
        self.assertIn("AWS Certified Solutions Architect", html)
        self.assertIn("AWS-12345", html)
        self.assertIn("High-Scale UI Architecture in Modern Enterprise Web", html)
        self.assertIn("European Enterprise", html)
        self.assertIn("Netherlands", html)
        self.assertIn("avoid-break", html)
        self.assertIn("@media print", html)
        self.assertNotIn("DIFF VIEW ACTIVE", html)

        # Verify Diff Highlighting Mode
        diff_html = template_engine.render(cv_resume, template_id="cv_executive", highlight_diff=True)
        self.assertIn("DIFF VIEW ACTIVE", diff_html)
        self.assertIn("Tailored Profile", diff_html)

    def test_cv_generator_stream_and_alignment(self):
        """Verifies generator stream produces aligned CV with projects, certs, and cv_executive template."""
        from backend.app.models.resume import ProjectItem, CertificationItem
        cv_resume = self.sample_base.model_copy(deep=True)
        cv_resume.projects = [
            ProjectItem(
                name="Mission-Critical Monorepo",
                description="Large scale industrial SaaS platform",
                technologies=["Angular", "TypeScript"],
            )
        ]
        cv_resume.certifications = [
            CertificationItem(
                name="Angular Enterprise Architect",
                issuer="Angular Institute",
                year="2023",
            )
        ]

        async def run_cv_stream():
            job_in = JobInput(
                job_description="Seeking a Principal Frontend Architect to direct engineering and architecture.",
                target_title="Principal Frontend Architect",
                document_type="cv",
            )
            cfg = LLMConfig(provider="heuristic")
            events = []
            async for ev in generator_chain.generate_stream(job_in, cv_resume, cfg):
                events.append(ev)
            return events

        events = asyncio.run(run_cv_stream())
        complete_event = next(e for e in events if e["type"] == "complete")
        gen_data = complete_event["resume"]
        gen_html = complete_event["html"]

        self.assertEqual(gen_data["document_type"], "cv")
        self.assertEqual(gen_data.get("target_role"), "Principal Frontend Architect")
        self.assertTrue(len(gen_data["projects"]) > 0)
        self.assertTrue(len(gen_data["certifications"]) > 0)
        self.assertTrue(any(exp.get("scope") for exp in gen_data["experience"]))
        self.assertTrue(any(len(exp.get("technologies", [])) > 0 for exp in gen_data["experience"]))
        self.assertIn("Curriculum Vitae", gen_html)
        self.assertIn("Mission-Critical Monorepo", gen_html)
        self.assertIn("Principal Frontend Architect", gen_html)

    def test_resume_score_checker_and_endpoints(self):
        """Verifies 9-dimension Resume Score Checker and /api/resume/score endpoints."""
        from backend.app.services.resume_score_checker import resume_score_checker
        from backend.app.main import app

        # Direct service audit (use canonical sample_resume so test is deterministic regardless of local my_resume.json)
        sample_profile = resume_store.get_sample_resume()
        base = sample_profile.model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Built reusable visualization widgets using Highcharts across 3+ dashboards.")
        html = template_engine.render(base)
        score_data = resume_score_checker.audit(base, rendered_html=html)
        self.assertGreaterEqual(score_data["overall_score"], 85)
        self.assertTrue(score_data["passed"])
        self.assertEqual(len(score_data["dimensions"]), 9)
        for dim in [
            "customization", "spelling_and_grammar", "summary_statement", "measurable_results",
            "word_choice", "formatting", "optimal_length", "contact_information", "comprehensiveness"
        ]:
            self.assertIn(dim, score_data["dimensions"])

        # ASGI GET /api/resume/score
        async def run():
            with patch.object(resume_store, "get_base_resume", return_value=sample_profile):
                rec_get = []
                async def send_get(msg): rec_get.append(msg)
                async def rec_body(): return {"type": "http.request", "body": b"", "more_body": False}
                await app({"type": "http", "method": "GET", "path": "/api/resume/score", "headers": []}, rec_body, send_get)
                body = next(m for m in rec_get if m["type"] == "http.response.body")["body"]
                res = json.loads(body.decode("utf-8"))
                self.assertIn("overall_score", res)
                self.assertGreaterEqual(res["overall_score"], 85)

                # ASGI POST /api/resume/score
                rec_post = []
                async def send_post(msg): rec_post.append(msg)
                p_payload = json.dumps({"target_role": "Senior Frontend Engineer"}).encode("utf-8")
                async def rec_post_body(): return {"type": "http.request", "body": p_payload, "more_body": False}
                await app({"type": "http", "method": "POST", "path": "/api/resume/score", "headers": []}, rec_post_body, send_post)
                p_body = next(m for m in rec_post if m["type"] == "http.response.body")["body"]
                p_res = json.loads(p_body.decode("utf-8"))
                self.assertIn("overall_score", p_res)
                self.assertGreaterEqual(p_res["overall_score"], 85)
                self.assertTrue(p_res["passed"])

        asyncio.run(run())

    def test_skills_preservation_and_zero_synthetic_additions(self):
        """Verifies skills are never dropped and empty certifications in base stay empty."""
        # Test 1: Pydantic normalizes list of skills into category dict
        raw_payload = {
            "name": "Vishnu",
            "title": "Senior Frontend Engineer",
            "summary": "Proven track record in frontend systems.",
            "skills": ["Angular", "TypeScript", "Signals", "Nx"],
            "certifications": [],
            "experience": [
                {
                    "role": "Senior Engineer",
                    "company": "Parnasoft Technologies — Client: AVEVA",
                    "period": "2025 - Present",
                    "highlights": ["Built apps"]
                }
            ]
        }
        res_obj = ResumeData.model_validate(raw_payload)
        self.assertIn("Technical Skills", res_obj.skills)
        self.assertEqual(res_obj.skills["Technical Skills"], ["Angular", "TypeScript", "Signals", "Nx"])

        # Test 2: _verify_anti_hallucination restores skills if generated skills are empty
        empty_skills_gen = res_obj.model_copy(deep=True)
        empty_skills_gen.skills = {}
        empty_skills_gen.certifications = [
            {"name": "Fake Azure 204", "issuer": "Microsoft", "year": "2023"}
        ]
        verified, audit = generator_chain._verify_anti_hallucination(self.sample_base, empty_skills_gen)
        # Skills should be restored from self.sample_base
        self.assertTrue(len(verified.skills) > 0)
        self.assertIn("frontend", verified.skills)
        # Fake certifications should be wiped because self.sample_base.certifications is empty
        self.assertEqual(len(verified.certifications), 0)

        # Test 3: Template engine rendering fallback to base_resume when skills empty
        html = template_engine.render(empty_skills_gen, base_resume=self.sample_base)
        self.assertIn("SKILLS", html)
        self.assertIn("Angular", html)
        self.assertNotIn("CERTIFICATIONS", html)

    def test_contact_url_normalization_and_portfolio_support(self):
        """Verifies LinkedIn, GitHub, and Portfolio URLs are normalized, never resolve locally, and render concurrently."""
        # 1. Test helper URL normalization
        href, label = template_engine._format_url("linkedin/vishnu-thankappan", "linkedin")
        self.assertEqual(href, "https://www.linkedin.com/in/vishnu-thankappan")
        self.assertEqual(label, "linkedin.com/in/vishnu-thankappan")

        href, label = template_engine._format_url("https://www.linkedin.com/in/vishnu-thankappan-7bbb0675/", "linkedin")
        self.assertEqual(href, "https://www.linkedin.com/in/vishnu-thankappan-7bbb0675")
        self.assertEqual(label, "linkedin.com/in/vishnu-thankappan-7bbb0675")

        href, label = template_engine._format_url("www.linkedin.com/in/vishnu-thankappan", "linkedin")
        self.assertEqual(href, "https://www.linkedin.com/in/vishnu-thankappan")
        self.assertEqual(label, "linkedin.com/in/vishnu-thankappan")

        href, label = template_engine._format_url("linkedin.com/in/www.linkedin.com/in/vishnu-thankappan", "linkedin")
        self.assertEqual(href, "https://www.linkedin.com/in/vishnu-thankappan")
        self.assertEqual(label, "linkedin.com/in/vishnu-thankappan")

        href, label = template_engine._format_url("www.github.com/TechieWithBeard", "github")
        self.assertEqual(href, "https://github.com/TechieWithBeard")
        self.assertEqual(label, "github.com/TechieWithBeard")

        href, label = template_engine._format_url("github/TechieWithBeard", "github")
        self.assertEqual(href, "https://github.com/TechieWithBeard")
        self.assertEqual(label, "github.com/TechieWithBeard")

        href, label = template_engine._format_url("techiewithbeard.dev", "portfolio")
        self.assertEqual(href, "https://techiewithbeard.dev")
        self.assertEqual(label, "techiewithbeard.dev")

        # 2. Test ResumeData model with portfolio
        resume = ResumeData(
            name="Vishnu Thankappan",
            title="Senior Frontend Engineer",
            summary="Experienced engineer.",
            linkedin="linkedin/vishnu-thankappan",
            github="https://github.com/TechieWithBeard",
            portfolio="https://techiewithbeard.dev",
            skills={"Frontend": ["Angular", "TypeScript"]},
        )
        self.assertEqual(resume.portfolio, "https://techiewithbeard.dev")

        # 3. Test modern template rendering has both LinkedIn, GitHub, and Portfolio
        html_modern = template_engine.render(resume, template_id="modern")
        self.assertIn('href="https://www.linkedin.com/in/vishnu-thankappan"', html_modern)
        self.assertIn('href="https://github.com/TechieWithBeard"', html_modern)
        self.assertIn('href="https://techiewithbeard.dev"', html_modern)
        self.assertIn('target="_blank"', html_modern)
        self.assertIn('rel="noopener noreferrer"', html_modern)
        self.assertNotIn('href="linkedin/', html_modern)
        self.assertIn('<span class="contact-icon">🔗 </span><a href="https://www.linkedin.com/in/vishnu-thankappan"', html_modern)
        self.assertIn('>linkedin.com/in/vishnu-thankappan</a>', html_modern)

        # 4. Test executive template rendering
        html_exec = template_engine.render(resume, template_id="executive")
        self.assertIn('href="https://www.linkedin.com/in/vishnu-thankappan"', html_exec)
        self.assertIn('href="https://github.com/TechieWithBeard"', html_exec)
        self.assertIn('href="https://techiewithbeard.dev"', html_exec)
        self.assertNotIn('href="linkedin/', html_exec)
        self.assertIn('<span class="contact-icon">🔗 </span><a href="https://www.linkedin.com/in/vishnu-thankappan"', html_exec)

        # 5. Test CV executive template rendering
        html_cv = template_engine.render(resume, template_id="cv_executive")
        self.assertIn('href="https://www.linkedin.com/in/vishnu-thankappan"', html_cv)
        self.assertIn('href="https://github.com/TechieWithBeard"', html_cv)
        self.assertIn('href="https://techiewithbeard.dev"', html_cv)
        self.assertIn("Portfolio", html_cv)
        self.assertNotIn('href="linkedin/', html_cv)
        self.assertIn('<span class="contact-icon">🔗 </span><a href="https://www.linkedin.com/in/vishnu-thankappan"', html_cv)

    def test_company_extraction_clean_name(self):
        """Ensures company extraction extracts concise company names and avoids sentence leakage."""
        lely_jd = """At Lely, we develop software that helps automate dairy farms and supports farmers in their daily work.
Working at Lely means contributing to sustainable progress within one of the most innovative organizations in the Netherlands.
About Lely
Founded in 1948, Lely is committed to a sustainable, profitable, and enjoyable future in agriculture."""
        keywords, role, company, loc = generator_chain._extract_job_keywords(lely_jd, target_title=None)
        self.assertEqual(company, "Lely")

        aligned = generator_chain._align_resume_heuristically(
            self.sample_base,
            generator_chain._perform_competency_audit(self.sample_base, keywords, role),
            target_role="Angular Front-End Developer",
            company=company,
        )
        self.assertEqual(aligned.target_company, "Lely")
        self.assertNotIn("Aligned for", aligned.tagline)
        self.assertTrue(any(term in aligned.tagline for term in ["Software Engineering Architecture", "Enterprise Architecture"]))
        self.assertNotIn("means contributing", aligned.tagline)
        self.assertNotIn("means contributing", aligned.summary)

    def test_job_title_formatting_and_subheading_cleanliness(self):
        """Verifies job title formatting (Proper/Title Casing, acronyms) and clean subheadings without 'Aligned for'."""
        from backend.app.models.resume import format_job_title, ResumeData, JobInput

        # 1. format_job_title unit checks
        self.assertEqual(format_job_title("frontend engineer"), "Frontend Engineer")
        self.assertEqual(format_job_title("frontend engineer "), "Frontend Engineer")
        self.assertEqual(format_job_title("senior ui/ux architect"), "Senior UI/UX Architect")
        self.assertEqual(format_job_title("angular front-end developer"), "Angular Front-End Developer")
        self.assertEqual(format_job_title("head of engineering"), "Head of Engineering")
        self.assertEqual(format_job_title("ai & devops engineer"), "AI & DevOps Engineer")
        self.assertEqual(format_job_title(""), "Senior Frontend Engineer")

        # 2. Pydantic validation sanitization
        job_in = JobInput(target_title="frontend engineer")
        self.assertEqual(job_in.target_title, "Frontend Engineer")

        resume = ResumeData(
            name="Vishnu Thankappan",
            title="frontend engineer ",
            tagline="Enterprise Architecture • Angular, TypeScript, JavaScript • Aligned for AVEVA",
            target_company="AVEVA",
            summary="Experienced engineer.",
            skills={"frontendArchitecture": ["Angular", "TypeScript", "JavaScript"]},
        )
        self.assertEqual(resume.title, "Frontend Engineer")
        self.assertEqual(resume.tagline, "Enterprise Architecture • Angular, TypeScript, JavaScript")
        self.assertNotIn("Aligned for AVEVA", resume.tagline)

        # 3. Template rendering clean subheading verification
        for template_id in ["modern", "executive", "compact", "cv_executive"]:
            html = template_engine.render(resume, template_id=template_id)
            # Must NOT have lowercase "frontend engineer" in headers or subheadings
            self.assertNotIn("frontend engineer •", html)
            # Must NOT have "Aligned for AVEVA" in subheadings or summary headline
            self.assertNotIn("• Aligned for AVEVA", html)
            self.assertNotIn("Aligned for AVEVA</div>", html)
            # Must have properly Title Cased "Frontend Engineer"
            self.assertIn("Frontend Engineer", html)


    def test_anti_hallucination_restores_empty_experience_highlights(self):
        """Verifies that _verify_anti_hallucination restores highlights from ground truth when omitted by LLM."""
        from backend.app.models.resume import ExperienceItem

        # Simulate LLM output where highlights are empty
        stripped_exp = [
            ExperienceItem(
                role=exp.role,
                company=exp.company,
                period=exp.period,
                location=exp.location,
                highlights=[],  # Empty!
            )
            for exp in self.sample_base.experience
        ]
        test_resume = self.sample_base.model_copy(deep=True)
        test_resume.experience = stripped_exp

        verified, audit = generator_chain._verify_anti_hallucination(self.sample_base, test_resume)

        # Assert all highlights are restored
        for idx, exp in enumerate(verified.experience):
            self.assertGreater(len(exp.highlights), 0, f"Employer {exp.company} still has 0 highlights!")
            self.assertEqual(len(exp.highlights), len(self.sample_base.experience[idx].highlights))

        # Check audit item
        highlight_audits = [a for a in audit if a.check == "Experience Highlights Completeness"]
        self.assertTrue(len(highlight_audits) > 0)
        self.assertEqual(highlight_audits[0].status, "WARNING")
        self.assertIn("Restored", highlight_audits[0].details)

    def test_anti_hallucination_restores_omitted_employers(self):
        """Verifies that _verify_anti_hallucination restores employers if an LLM drops any."""
        test_resume = self.sample_base.model_copy(deep=True)
        # Drop the last employer
        test_resume.experience = [self.sample_base.experience[0].model_copy(deep=True)]

        verified, audit = generator_chain._verify_anti_hallucination(self.sample_base, test_resume)
        self.assertEqual(len(verified.experience), len(self.sample_base.experience))

    def test_template_engine_highlights_fallback_renders_bullets(self):
        """Verifies that template engine safely renders base bullets if highlights are missing."""
        from backend.app.models.resume import ExperienceItem

        resume_no_bullets = self.sample_base.model_copy(deep=True)
        for exp in resume_no_bullets.experience:
            exp.highlights = []

        for template_id in ["modern", "executive", "compact", "cv_executive"]:
            html = template_engine.render(resume_no_bullets, template_id=template_id, base_resume=self.sample_base)
            # Must contain bullet points from base resume
            self.assertIn("<li", html, f"Template {template_id} failed to render bullet points!")
            self.assertIn("Angular", html)

    def test_walmart_job_alignment_experience_preserved(self):
        """Verifies that Walmart JD alignment preserves rich experience highlights across templates."""
        walmart_jd = """About the job
Job Description Summary:
Responsible for coding, unit testing, building high performance and scalable applications that meet the needs of millions of Walmart-International customers, in the areas of supply chain management & Customer experience.
Requirements:
React, Redux, Node.js, JavaScript, Cloud, CI/CD, Agile.
"""
        keywords, target_role, comp, loc = generator_chain._extract_job_keywords(walmart_jd, "Software Engineer")
        audit = generator_chain._perform_competency_audit(self.sample_base, keywords, target_role)
        aligned = generator_chain._align_resume_heuristically(
            self.sample_base, audit, target_role=target_role, company=comp
        )

        # 1. Test with sample_base
        self.assertGreater(len(aligned.experience), 0)
        for exp in aligned.experience:
            self.assertGreater(len(exp.highlights), 0, f"Employer {exp.company} has 0 highlights for Walmart JD!")

        html_sample = template_engine.render(aligned, template_id="modern", base_resume=self.sample_base)
        self.assertIn("Alpha Corp", html_sample)
        self.assertIn("Beta LLC", html_sample)
        self.assertIn("class=\"exp-highlights\"", html_sample)
        self.assertIn("<li", html_sample)

        # 2. Test with real ground truth resume from resume_store
        real_base = resume_store.get_base_resume()
        audit_real = generator_chain._perform_competency_audit(real_base, keywords, target_role)
        aligned_real = generator_chain._align_resume_heuristically(
            real_base, audit_real, target_role=target_role, company=comp
        )
        self.assertGreater(len(aligned_real.experience), 0)
        for exp in aligned_real.experience:
            self.assertGreater(len(exp.highlights), 0, f"Employer {exp.company} has 0 highlights!")

        html_real = template_engine.render(aligned_real, template_id="modern", base_resume=real_base)
        self.assertIn("Parnasoft Technologies", html_real)
        self.assertIn("ACI Logistix", html_real)
        self.assertIn("Maistering B.V", html_real)
        self.assertIn("class=\"exp-highlights\"", html_real)
        self.assertIn("<li", html_real)

    def test_generate_hiring_note(self):
        """Verifies generate_hiring_note generates authentic, concise notes for hiring team / LinkedIn Easy Apply."""
        import asyncio
        from backend.app.models.resume import JobInput

        job_input = JobInput(
            job_description="We are looking for a Senior Frontend Architect at Lely to lead automated farm robotics software.",
            target_title="Senior Frontend Architect",
        )

        async def run_test():
            res = await generator_chain.generate_hiring_note(job_input, self.sample_base)
            self.assertTrue(res["success"])
            self.assertIn("Lely", res["note"])
            self.assertIn("Senior Frontend Architect", res["note"])
            self.assertIn(self.sample_base.name, res["note"])
            self.assertGreater(res["word_count"], 60)
            self.assertLess(res["word_count"], 300)

        asyncio.run(run_test())

    def test_asgi_generate_hiring_note_endpoint(self):
        """Verifies ASGI route POST /api/generate/hiring-note returns 200 with valid note."""
        import asyncio
        import json
        from backend.app.main import app

        async def run_asgi():
            body = json.dumps({
                "job_input": {
                    "job_description": "Software Engineer at Walmart International. Requirements: JavaScript, cloud, architecture.",
                    "target_title": "Software Engineer",
                },
                "base_resume": self.sample_base.model_dump(),
            }).encode("utf-8")

            scope = {
                "type": "http",
                "method": "POST",
                "path": "/api/generate/hiring-note",
                "headers": [(b"content-type", b"application/json")],
            }

            response_status = None
            response_body = b""

            async def receive():
                return {"type": "http.request", "body": body, "more_body": False}

            async def send(message):
                nonlocal response_status, response_body
                if message["type"] == "http.response.start":
                    response_status = message["status"]
                elif message["type"] == "http.response.body":
                    response_body += message.get("body", b"")

            await app(scope, receive, send)

            self.assertEqual(response_status, 200)
            data = json.loads(response_body.decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertIn("note", data)
            self.assertIn("Walmart", data["note"])
            self.assertGreater(data["word_count"], 50)

    def test_dynamic_experience_years_extraction(self):
        """Verifies _extract_experience_years correctly parses explicit text or calculates from experience dates."""
        from datetime import datetime

        # Case 1: Explicit 10+ years in summary
        r1 = ResumeData(
            name="Alice",
            title="Senior Architect",
            summary="Principal engineer with 10+ years of scalable systems design.",
            experience=[]
        )
        self.assertEqual(generator_chain._extract_experience_years(r1), "10+ years")

        # Case 2: Explicit 4 years in summary (normalizes to 4+ years)
        r2 = ResumeData(
            name="Bob",
            title="Engineer",
            summary="Software engineer with 4 years experience.",
            experience=[]
        )
        self.assertEqual(generator_chain._extract_experience_years(r2), "4+ years")

        # Case 3: No years in summary, calculated from period (2020 to Present)
        current_year = datetime.now().year
        expected_diff = current_year - 2020
        r3 = ResumeData(
            name="Charlie",
            title="Developer",
            summary="Passionate backend engineer.",
            experience=[
                ExperienceItem(
                    role="Dev",
                    company="Stripe",
                    period="2020 – Present",
                    highlights=["Built payment routing"]
                )
            ]
        )
        self.assertEqual(generator_chain._extract_experience_years(r3), f"{expected_diff}+ years")

    def test_dynamic_hiring_note_no_hardcoded_leak(self):
        """Verifies candidate with unique profile gets dynamic content without any AVEVA or hardcoded stats."""
        import asyncio
        from backend.app.models.resume import JobInput

        custom_candidate = ResumeData(
            name="Devon Vance",
            title="Distributed Systems Engineer",
            summary="Distributed systems specialist with 4+ years scaling Kubernetes clusters and Rust microservices.",
            email="devon@example.com",
            linkedin="linkedin.com/in/devon-vance",
            experience=[
                ExperienceItem(
                    role="Systems Engineer",
                    company="Cloudflare",
                    period="2022 – Present",
                    highlights=["Optimized edge routing throughput by 45%", "Architected geo-distributed caching mesh"]
                ),
                ExperienceItem(
                    role="Junior Developer",
                    company="Datadog",
                    period="2020 – 2022",
                    highlights=["Maintained telemetry ingest pipelines"]
                )
            ],
            skills={"Infrastructure": ["Rust", "Kubernetes", "gRPC"]}
        )

        job_input = JobInput(
            job_description="Looking for a Distributed Systems Engineer at HashiCorp to work on Consul and Nomad.",
            target_title="Distributed Systems Engineer"
        )

        async def run_check():
            res = await generator_chain.generate_hiring_note(job_input, custom_candidate)
            note = res["note"]
            # Must mention HashiCorp and candidate details
            self.assertIn("HashiCorp", note)
            self.assertIn("Devon Vance", note)
            self.assertIn("4+ years", note)
            self.assertIn("Optimized edge routing throughput by 45%", note)
            # MUST NOT contain hardcoded remnants from other profiles
            self.assertNotIn("AVEVA", note)
            self.assertNotIn("7 years", note)
            self.assertNotIn("7+ years", note)
            self.assertNotIn("Nx monorepo", note)
            self.assertNotIn("25–35%", note)

        asyncio.run(run_check())

    def test_dynamic_why_fit_no_hardcoded_leak(self):
        """Verifies _compose_why_fit dynamically incorporates candidate companies and highlights."""
        from backend.app.models.resume import AlignmentReport
        audit = AlignmentReport(
            target_role="Platform Engineer",
            match_score=85,
            direct_matches=["Rust", "Kubernetes"],
            missing_keywords=[]
        )
        custom_candidate = ResumeData(
            name="Devon Vance",
            title="Distributed Systems Engineer",
            summary="Distributed systems specialist with 4+ years scaling Kubernetes clusters.",
            experience=[
                ExperienceItem(
                    role="Systems Engineer",
                    company="Cloudflare",
                    period="2022 – Present",
                    highlights=["Optimized edge routing throughput by 45%"]
                )
            ],
            skills={"Infrastructure": ["Rust", "Kubernetes"]}
        )

        fit_text = generator_chain._compose_why_fit("HashiCorp", "Platform Engineer", custom_candidate, audit)
        self.assertIn("4+ years", fit_text)
        self.assertIn("Cloudflare", fit_text)
        self.assertIn("Optimized edge routing throughput by 45%", fit_text)
        self.assertNotIn("AVEVA", fit_text)
        self.assertNotIn("ACI Logistix", fit_text)
        self.assertNotIn("7 years", fit_text)

    def test_inherent_domain_competencies_preservation_and_alignment(self):
        """Verifies that inherent domain competencies asked in JD are recognized, aligned, and preserved without being purged."""
        walmart_jd = """About the job
Job Description Summary:
Responsible for coding, unit testing, building high performance and scalable applications that meet the needs of millions of Walmart-International customers, in the areas of supply chain management & Customer experience.
Requirements:
Proficient in ReactJs/Redux, javascript, AJAX, HTML5, CSS3, JSON
Hands-on design & development experience in interfacing with Web services platforms
CI/CD development environments/tools & automation tools
Practitioner of Agile (Scrum) methodology
Strong computer science fundamentals: data structures, algorithms, design patterns.
"""
        keywords, target_role, comp, loc = generator_chain._extract_job_keywords(walmart_jd, "Senior Frontend Engineer")
        # Inherent keywords must be extracted
        for kw in ["HTML5", "CSS3", "AJAX", "JSON", "Unit Testing", "CI/CD", "Agile", "Scrum"]:
            self.assertTrue(any(kw.lower() in k.lower() for k in keywords), f"Keyword {kw} was not extracted from JD!")

        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        fa_skills = list(base.skills.get("frontendArchitecture") or [])
        for s in ("React", "Angular", "TypeScript", "Highcharts & Data Visualization"):
            if not any(s.lower() == existing.lower() for existing in fa_skills):
                fa_skills.append(s)
        base.skills["frontendArchitecture"] = fa_skills
        audit = generator_chain._perform_competency_audit(base, keywords, target_role)
        # Direct matches should include inherent matches (HTML5, CSS3, AJAX, JSON, Unit Testing, CI/CD, Agile)
        direct_matches_str = " ".join(audit.direct_matches).lower()
        self.assertIn("html5", direct_matches_str)
        self.assertIn("css3", direct_matches_str)
        self.assertIn("ajax", direct_matches_str)
        self.assertIn("json", direct_matches_str)
        self.assertIn("unit testing", direct_matches_str)
        self.assertGreaterEqual(audit.match_score, 85)

        # Heuristic alignment must enrich skills and highlights
        aligned = generator_chain._align_resume_heuristically(base, audit, target_role, comp)
        all_aligned_skills = [s.lower() for sk_list in aligned.skills.values() for s in sk_list]
        self.assertTrue(any("html5" in s for s in all_aligned_skills), "HTML5 was not enriched in skills!")
        self.assertTrue(any("ajax" in s or "json" in s for s in all_aligned_skills), "AJAX/JSON was not enriched in skills!")
        self.assertTrue(any("unit testing" in s for s in all_aligned_skills), "Unit Testing was not enriched in skills!")

        # Verification gate must PASS without purging inherent skills
        verified, audit_items = generator_chain._verify_anti_hallucination(base, aligned)
        purged_warnings = [item for item in audit_items if item.check == "Strict Skills Non-Fabrication Gate" and item.status == "WARNING"]
        self.assertEqual(len(purged_warnings), 0, f"Inherent skills were erroneously purged: {purged_warnings}")

        # Ensure truly fabricated foreign skills ARE caught and purged
        rogue_resume = aligned.model_copy(deep=True)
        rogue_resume.skills["frontendArchitecture"].append("Solidity Smart Contracts")
        rogue_resume.skills["frontendArchitecture"].append("FreeRTOS Firmware")
        _, rogue_audit = generator_chain._verify_anti_hallucination(base, rogue_resume)
        rogue_gate = next(item for item in rogue_audit if item.check == "Strict Skills Non-Fabrication Gate")
        self.assertEqual(rogue_gate.status, "WARNING")
        self.assertIn("Solidity Smart Contracts", rogue_gate.details)
        self.assertIn("FreeRTOS Firmware", rogue_gate.details)

    def test_capgemini_angular_and_education_preservation(self):
        """Verifies Capgemini JD extraction, Linux/Docker/OOP preservation, and education retention."""
        capgemini_jd = """
        Senior Frontend Angular
        Bangalore

        Apply for this job
        At Capgemini Engineering, the world leader in engineering services, we bring together a global team.

        Your Role
        Design and develop modern, scalable, and maintainable web applications using Angular 21+.
        Build reusable frontend modules, components, and responsive user interfaces.
        Integrate frontend applications with backend systems through REST APIs.
        Contribute to frontend architecture, technical decisions, and engineering best practices.
        Collaborate with developers, QA teams, and support deployment activities in Linux/Docker environments.
        Your Profile
        Total Experience in 9-12 Years. 10+ years of frontend development experience with strong expertise in Angular 21+.
        Strong programming skills in TypeScript, JavaScript, HTML5, and CSS3.
        Solid understanding of Object-Oriented Programming (OOP) principles and reusable component design.
        Experience with REST API integration, Git, and frontend development best practices.
        Hands-on experience with Linux, Docker, Docker Compose, and strong English communication skills.
        """
        keywords, target_role, comp, loc = generator_chain._extract_job_keywords(capgemini_jd)
        self.assertIn("Senior Frontend Angular Engineer", target_role)
        self.assertEqual(comp, "Capgemini Engineering")
        self.assertEqual(loc, "Bangalore")

        # Inherent & core keywords extracted
        for kw in ["Angular 21+", "TypeScript", "JavaScript", "HTML5", "CSS3", "OOP", "Docker", "Linux", "REST APIs"]:
            self.assertTrue(any(kw.lower() in k.lower() for k in keywords), f"{kw} missing from extracted keywords!")

        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        fa_skills = list(base.skills.get("frontendArchitecture") or [])
        for s in ("React", "Angular", "TypeScript", "Highcharts & Data Visualization"):
            if not any(s.lower() == existing.lower() for existing in fa_skills):
                fa_skills.append(s)
        base.skills["frontendArchitecture"] = fa_skills
        audit = generator_chain._perform_competency_audit(base, keywords, target_role)
        direct_matches_str = " ".join(audit.direct_matches).lower()
        self.assertIn("angular", direct_matches_str)
        self.assertIn("docker", direct_matches_str)
        self.assertIn("linux", direct_matches_str)
        self.assertIn("oop", direct_matches_str)

        # Ensure education is NEVER dropped in anti-hallucination verification
        aligned = generator_chain._align_resume_heuristically(base, audit, target_role, comp)
        # Simulate LLM returning empty education
        aligned_no_edu = aligned.model_copy(deep=True)
        aligned_no_edu.education = []
        verified, audit_items = generator_chain._verify_anti_hallucination(base, aligned_no_edu)
        self.assertGreater(len(verified.education), 0, "Education was not restored from base ground truth!")
        self.assertEqual(len(verified.education), len(base.education))

        # Ensure template engine renders education even if resume.education was empty
        html = template_engine.render(aligned_no_edu, template_id="modern", base_resume=base)
        self.assertIn("Education", html)
        self.assertIn(base.education[0].institution, html)

    def test_generation_history_persistence(self):
        """Tests saving, querying, and deleting generation history entries in an isolated directory."""
        resume_store_mod = importlib.import_module("backend.app.services.resume_store")
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_dir = Path(tmpdir)
            tmp_history = tmp_dir / "resume_history.json"
            with patch.object(resume_store_mod, "DATA_DIR", tmp_dir), patch.object(
                resume_store_mod, "HISTORY_PATH", tmp_history
            ):
                # Clean baseline
                resume_store.clear_history()
                self.assertEqual(len(resume_store.get_history()), 0)

                # Save an entry
                entry = {
                    "company": "Capgemini Engineering",
                    "role": "Senior Frontend Angular Engineer",
                    "document_type": "resume",
                    "template_id": "modern",
                    "match_score": 94,
                    "resume": self.sample_base.model_dump(),
                    "html": "<html><body><h1>Vishnu Thankappan</h1></body></html>",
                    "hiring_note": "Dear Hiring Team at Capgemini...",
                }
                saved = resume_store.save_history_entry(entry)
                self.assertIsNotNone(saved.get("id"))
                self.assertEqual(saved["company"], "Capgemini Engineering")

                # Query history
                hist = resume_store.get_history()
                self.assertEqual(len(hist), 1)
                self.assertEqual(hist[0]["company"], "Capgemini Engineering")
                self.assertEqual(hist[0]["role"], "Senior Frontend Angular Engineer")

                # Save second entry
                entry2 = {
                    "company": "Google",
                    "role": "Staff Frontend Engineer",
                    "document_type": "cv",
                    "template_id": "executive",
                    "match_score": 96,
                    "resume": self.sample_base.model_dump(),
                }
                saved2 = resume_store.save_history_entry(entry2)
                hist2 = resume_store.get_history()
                self.assertEqual(len(hist2), 2)
                # Newest entry is first
                self.assertEqual(hist2[0]["company"], "Google")

                # Delete single entry
                deleted = resume_store.delete_history_entry(saved["id"])
                self.assertTrue(deleted)
                hist_after_del = resume_store.get_history()
                self.assertEqual(len(hist_after_del), 1)
                self.assertEqual(hist_after_del[0]["company"], "Google")

                # Clear all
                resume_store.clear_history()
                self.assertEqual(len(resume_store.get_history()), 0)

    def test_thermo_fisher_lead_ui_engineer_alignment(self):
        """Verifies end-to-end alignment for Thermo Fisher Scientific Lead UI Engineer role."""
        thermo_jd = """
        Company logo for, Thermo Fisher Scientific.
        Thermo Fisher Scientific

        Lead UI Engineer 
        Bengaluru East, Karnataka, India

        About the job
        As part of the Thermo Fisher Scientific team, you will design and implement sophisticated solutions.
        Role Overview:
        We are looking for a highly experienced Lead UI Engineer with 12–15 years of software development experience and strong expertise in building scalable, high-performance, and responsive web applications.
        The ideal candidate should have deep hands-on experience with Angular, React, TypeScript, eCharts, frontend integration, and responsive UI development.
        Key Responsibilities:
        - Design and develop scalable, maintainable, and high-performance frontend applications using Angular and React.
        - Define and drive frontend architecture, coding standards, and engineering best practices.
        - Build rich, interactive, and data-driven visualizations using eCharts. Develop dashboards, charts, graphs for complex datasets.
        - Design and implement responsive user interfaces with CSS Grid, Flexbox, SCSS, HTML5.
        - Integrate frontend applications with backend systems through REST APIs, WebSockets.
        - Mentor and provide technical guidance to frontend developers. Conduct code reviews.
        """
        keywords, target_role, comp, loc = generator_chain._extract_job_keywords(thermo_jd)
        self.assertIn("Lead UI Engineer", target_role)
        self.assertEqual(comp, "Thermo Fisher Scientific")

        # Verify critical keywords are extracted
        for expected_kw in ["Angular", "React", "TypeScript", "eCharts", "Data Visualization", "Dashboards", "CSS Grid", "Flexbox", "WebSockets", "Code Reviews"]:
            self.assertTrue(any(expected_kw.lower() in k.lower() for k in keywords), f"{expected_kw} missing from extracted keywords!")

        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        fa_skills = list(base.skills.get("frontendArchitecture") or [])
        for s in ("React", "Angular", "TypeScript", "Highcharts & Data Visualization"):
            if not any(s.lower() == existing.lower() for existing in fa_skills):
                fa_skills.append(s)
        base.skills["frontendArchitecture"] = fa_skills
        audit = generator_chain._perform_competency_audit(base, keywords, target_role)

        # eCharts or Data Visualization should be in direct or transferable matches
        all_matches_str = (" ".join(audit.direct_matches) + " " + " ".join(audit.transferable_skills)).lower()
        self.assertTrue("echart" in all_matches_str or "visualization" in all_matches_str, "eCharts/Visualization missing from audit!")

        # Perform heuristic alignment
        aligned = generator_chain._align_resume_heuristically(base, audit, target_role, comp)

        # 1. Summary mentions Lead role alignment, leadership/governance, and data visualization without promoting headline title
        self.assertEqual(aligned.title, base.title)
        self.assertEqual(aligned.target_role, "Lead UI Engineer")
        self.assertIn("Lead UI Engineer", aligned.summary)
        self.assertFalse(aligned.summary.lower().startswith("accomplished lead ui engineer"))
        self.assertIn("data visualization", aligned.summary.lower())

        # 2. Tagline contains Enterprise Architecture and Data Visualization (no unverified Lead title promotion)
        self.assertIn("Enterprise Architecture", aligned.tagline)
        self.assertIn("Data Visualization", aligned.tagline)

        # 3. Experience highlight for visualization is refactored and ranked high
        p_highlights = aligned.experience[0].highlights
        viz_highlight = next((h for h in p_highlights if "visualization" in h.lower() or "highcharts" in h.lower()), None)
        self.assertIsNotNone(viz_highlight, "Visualization highlight missing from experience!")
        self.assertIn("interactive data visualization", viz_highlight.lower())
        self.assertIn("echarts-compatible", viz_highlight.lower())

        # Should be in top 3 highlights
        viz_rank = p_highlights.index(viz_highlight)
        self.assertLessEqual(viz_rank, 2, f"Visualization highlight ranked too low ({viz_rank})!")

        # 4. Skills contains data visualization & dashboards category
        self.assertIn("data visualization & dashboards", aligned.skills)
        self.assertTrue(any("highcharts" in s.lower() or "echarts" in s.lower() for s in aligned.skills["data visualization & dashboards"]))

    def test_jiohotstar_staff_sde_no_title_promotion(self):
        """Verifies Staff-level JDs extract company (JioHotstar) and never promote candidate title/summary to Staff."""
        jio_jd = """
        Job Summary: As a Staff Software Development Engineer, you will demonstrate strong independence and technical proficiency while collaborating effectively within the team.
        About the team: At JioHotstar, the Viewer Experience (VX) org is at the heart of how millions discover, engage with, and fall in love with our platform.
        Key Responsibilities:
        Design and build applications to deliver a high performance system and highly engaging UI
        Work with the engineering team to optimize applications for performance and scalability across Mobile, Web and Living Room devices
        Skills & Attributes for success:
        Strong experience in JavaScript language, especially React
        Proficient understanding of code versioning tools Git
        Familiarity with front-end build tools, such as Grunt or Gulp
        """
        keywords, target_role, comp, loc = generator_chain._extract_job_keywords(jio_jd)
        self.assertEqual(comp, "JioHotstar")
        self.assertIn("Staff Software Development Engineer", target_role)

        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        audit = generator_chain._perform_competency_audit(base, keywords, "Staff Software Development Engineer - Web")
        aligned = generator_chain._align_resume_heuristically(
            base, audit, target_role="Staff Software Development Engineer - Web", company=comp
        )
        self.assertEqual(aligned.title, base.title)
        self.assertEqual(aligned.target_role, "Staff Software Development Engineer - Web")
        self.assertEqual(aligned.target_company, "JioHotstar")
        self.assertNotIn("Staff Software Development Engineer - Web Architecture", aligned.tagline or "")
        self.assertFalse(aligned.summary.lower().startswith("accomplished staff"))
        self.assertFalse(aligned.summary.lower().startswith("staff software"))

        # Simulate LLM returning promoted title, promoted summary opening, and 'Target Company' placeholder
        llm_promoted = base.model_copy(deep=True)
        llm_promoted.title = "Staff Software Development Engineer - Web"
        llm_promoted.summary = (
            "Staff Software Development Engineer - Web with 7+ years of experience building fast, reliable, "
            "and accessible web platforms at enterprise scale."
        )
        llm_promoted.target_company = "Target Company"

        verified, audit_items = generator_chain._verify_anti_hallucination(
            base,
            llm_promoted,
            target_role="Staff Software Development Engineer - Web",
            company=comp,
        )
        self.assertEqual(verified.title, base.title)
        self.assertEqual(verified.target_company, "JioHotstar")
        self.assertTrue(verified.summary.startswith(base.title))
        self.assertNotIn("Staff Software Development Engineer", verified.summary)
        title_gate = next(a for a in audit_items if a.check == "Title & Seniority Invariance")
        self.assertEqual(title_gate.status, "WARNING")

    def test_promptwatch_company_extraction_and_discipline_honesty(self):
        """Verifies Promptwatch is extracted (not Leidseplein) and unverified Full Stack title is not claimed in summary."""
        promptwatch_jd = """
        As our Senior Full-Stack Developer, you'll own features from start to finish: scope them with product and design.
        About us & our engineering stackPromptwatch is building the leading platform for Generative Engine Optimization (GEO).
        The stack is a TypeScript monorepo (React, Next.js, Fastify, Prisma, tRPC) on Postgres, Elasticsearch, Redis, and ClickHouse.
        Build and run services on Google Cloud (CI/CD), testing (Vitest, Playwright), and code review standards.
        Job requirements:
        5+ years of experience building production web applications
        Strong experience with TypeScript, React, and Node.js
        Nice to have: Embeddings, semantic search, or retrieval (RAG) systems, Data visualization (Recharts, D3, or similar)
        Benefits:
        HQ at Leidseplein, in the heart of Amsterdam
        """
        keywords, target_role, comp, loc = generator_chain._extract_job_keywords(promptwatch_jd, "Senior Full Stack Engineer")
        self.assertEqual(comp, "Promptwatch")
        self.assertEqual(loc, "Amsterdam")

        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        fa_skills = list(base.skills.get("frontendArchitecture") or [])
        for s in ("React", "Angular", "TypeScript", "Highcharts & Data Visualization"):
            if not any(s.lower() == existing.lower() for existing in fa_skills):
                fa_skills.append(s)
        base.skills["frontendArchitecture"] = fa_skills
        audit = generator_chain._perform_competency_audit(base, keywords, target_role)
        aligned = generator_chain._align_resume_heuristically(
            base, audit, target_role=target_role, company=comp
        )
        self.assertEqual(aligned.title, base.title)
        self.assertEqual(aligned.target_company, "Promptwatch")
        self.assertIn("Promptwatch", aligned.summary)
        self.assertNotIn("Leidseplein", aligned.summary)
        self.assertNotIn("Highcharts/eCharts", aligned.tagline or "")
        self.assertIn("React & TypeScript Architecture", aligned.tagline or "")
        self.assertFalse(aligned.summary.lower().startswith("accomplished senior full stack"))

    def test_rephrase_bullet_endpoint(self):
        """Verifies POST /api/resume/rephrase-bullet polishes bullets and validates empty input."""
        import asyncio
        from backend.app.main import app
        from backend.app.services.browser_research import browser_research_tool
        BrowserToolCls = type(browser_research_tool)

        async def run_calls():
            # 1. Empty text returns 400
            msgs_400 = []
            async def send_400(m): msgs_400.append(m)
            async def recv_400():
                return {"type": "http.request", "body": json.dumps({"text": "   "}).encode("utf-8"), "more_body": False}
            await app({"type": "http", "method": "POST", "path": "/api/resume/rephrase-bullet", "headers": []}, recv_400, send_400)
            self.assertEqual(next(m for m in msgs_400 if m["type"] == "http.response.start")["status"], 400)

            # 2. Valid text with heuristic provider returns 200 and clean bullet
            msgs_200 = []
            async def send_200(m): msgs_200.append(m)
            payload = json.dumps({
                "text": "built react dashboard and improved page speed",
                "role": "Senior Frontend Engineer",
                "company": "AVEVA",
                "llm_config": {"provider": "heuristic"},
            }).encode("utf-8")
            async def recv_200():
                return {"type": "http.request", "body": payload, "more_body": False}
            await app({"type": "http", "method": "POST", "path": "/api/resume/rephrase-bullet", "headers": []}, recv_200, send_200)
            self.assertEqual(next(m for m in msgs_200 if m["type"] == "http.response.start")["status"], 200)
            body = json.loads(next(m for m in msgs_200 if m["type"] == "http.response.body")["body"].decode("utf-8"))
            self.assertTrue(body["success"])
            self.assertTrue(body["rephrased"].startswith("Built react dashboard"))
            self.assertTrue(body["rephrased"].endswith("."))

        asyncio.run(run_calls())

    def test_strict_one_page_condenses_bullets_and_layout(self):
        """Verifies strict_one_page condenses multi-page highlights, projects, summary, and injects 1-page CSS."""
        import asyncio
        from backend.app.models.resume import JobInput, LLMConfig

        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        # Ensure base has > 4 bullets on first role to exercise compression
        self.assertGreater(len(base.experience[0].highlights), 4)

        async def run_one_page():
            ji = JobInput(
                job_description="Seeking a Senior Frontend Engineer skilled in TypeScript, React, Angular, Nx, and Playwright.",
                target_title="Senior Frontend Engineer",
                document_type="resume",
                strict_one_page=True,
            )
            cfg = LLMConfig(provider="heuristic")
            events = []
            async for ev in generator_chain.generate_stream(ji, base, cfg, template_id="modern"):
                events.append(ev)
            return next(e for e in events if e["type"] == "complete")

        complete = asyncio.run(run_one_page())
        res = complete["resume"]
        html = complete["html"]
        audit_checks = {item["check"]: item for item in complete["audit"]["anti_hallucination_audit"]}

        expected_role0_max = 5 if len(res.get("projects") or []) > 0 else 7
        expected_role1_max = 3 if len(res.get("projects") or []) > 0 else 4
        expected_role2_max = 2 if len(res.get("projects") or []) > 0 else 3
        self.assertLessEqual(len(res["experience"][0]["highlights"]), expected_role0_max)
        self.assertLessEqual(len(res["experience"][1]["highlights"]), expected_role1_max)
        self.assertLessEqual(len(res["experience"][2]["highlights"]), expected_role2_max)
        for exp in res["experience"]:
            for h in exp["highlights"]:
                self.assertLessEqual(len(h), 180)

        self.assertLessEqual(len(res["summary"]), 480)
        self.assertGreaterEqual(len(res["summary"]), 100)
        self.assertLessEqual(len(res["projects"]), 2)
        self.assertIn("Strict 1-Page Budget", audit_checks)
        self.assertEqual(audit_checks["Strict 1-Page Budget"]["status"], "PASSED")
        self.assertIn("margin: 8mm 10mm", html)
        self.assertIn(".ats-banner {\n                display: none !important;", html)

        # Ensure Executive (single-column) layout also gets 1-page compression and formatted camelCase skills
        exec_cfg = TemplateConfig(template_id="executive", strict_one_page=True)
        exec_html = template_engine.render(
            ResumeData.model_validate(res),
            template_id="executive",
            base_resume=base,
            config=exec_cfg,
        )
        self.assertIn("Frontend Architecture:", exec_html)
        self.assertNotIn("Frontendarchitecture:", exec_html)
        self.assertIn(".sec-heading, .section-title {", exec_html)
        self.assertIn(".skills-block, .education-entry", exec_html)

    def test_compact_bullet_text_no_broken_fragments(self):
        """Verifies _compact_bullet_text preserves metrics and avoids mid-phrase broken endings."""
        b1 = (
            "Took full ownership of a large Nx monorepo supporting 5+ Angular applications — "
            "restructuring CI/CD build pipelines and automation environments to cut build and test times by 25–35%, "
            "enabling faster delivery across multiple teams."
        )
        out1 = generator_chain._compact_bullet_text(b1, max_chars=180)
        self.assertNotRegex(out1, r"\bby\.$")
        self.assertIn("25–35%", out1)

        b2 = (
            "Established a frontend testing strategy (unit, integration, e2e) using Karma, Cypress, "
            "and Playwright, increasing regression confidence and supporting more frequent, stable releases."
        )
        out2 = generator_chain._compact_bullet_text(b2, max_chars=180)
        self.assertLessEqual(len(out2), 180)
        self.assertNotRegex(out2, r"\bstable\.$")
        self.assertTrue(out2.endswith("Playwright.") or out2.endswith("releases."))

    def test_myntra_technical_lead_frontend_extraction_and_jammed_skills(self):
        """Verifies noisy Myntra JD extracts Technical Lead - Frontend, Myntra, and jammed skills."""
        myntra_jd = (
            "Technical Lead- FronetendJob ID 6187376008Bangalore, Karnataka, India6Y - 9YPosted 4 days ago "
            "ApplyAbout the CompanySimilar JobsWho are we?Myntra is India's leading fashion and lifestyle platform.\n"
            "Own the test strategy across layers (unit, contract, end to end). Mentor junior engineers.\n"
            "Strong command of modern HTML, CSS, JavaScript/TypeScript, and React or Angular. "
            "Deep understanding of responsive design, state management, and accessibility. "
            "Required Skills reacta ngular oops UI J avascript Typescript"
        )
        kws, role, comp, loc = generator_chain._extract_job_keywords(myntra_jd)
        self.assertEqual(comp, "Myntra")
        self.assertEqual(role, "Technical Lead - Frontend")
        kws_low = {k.lower() for k in kws}
        for expected in ("react", "angular", "oop", "javascript", "typescript", "responsive design", "unit testing", "e2e testing", "mentoring"):
            self.assertIn(expected, kws_low)

    def test_myntra_react_bullets_preserved_and_raw_text_excluded(self):
        """Verifies stale raw_text is excluded from LLM input and verified React bullets survive alignment + 1-page condensation."""
        base = ResumeData(
            name="Vishnu Thankappan",
            title="Senior Frontend Engineer",
            tagline="Frontend Engineer • Building fast, reliable, and accessible web platforms at enterprise scale",
            location="India",
            email="vishnuthankappan@techiewithbeard.com",
            summary="Senior Frontend Engineer with 7+ years of experience building enterprise Angular web platforms.",
            raw_text="STALE_RAW_TEXT_WITHOUT_REACT_POWER_APPS_XAMARIN",
            skills={
                "frontendArchitecture": ["Angular", "React", "Nx", "TypeScript", "JavaScript", "HTML", "CSS"],
                "stateTesting": ["NgRx", "Playwright", "Cypress"],
            },
            experience=[
                ExperienceItem(
                    role="Senior Frontend Engineer",
                    company="Parnasoft Technologies — Client: AVEVA",
                    period="March 2025 – Present",
                    location="India",
                    highlights=[
                        "Led Angular migration of entire large enterprise application from v15 to v20.",
                        "Took full ownership of a large Nx monorepo supporting 5+ Angular applications — cutting build times by 25-35%.",
                        "Designed and migrated shared widget and UI libraries used across multiple applications, reducing duplicated code by ~30-40%.",
                        "Established a frontend testing strategy (unit, integration, e2e) using Karma, Cypress, and Playwright.",
                        "Refined modular frontend architecture and abstraction boundaries, reducing onboarding time.",
                        "Collaborated closely with distributed teams and stakeholders in a European enterprise environment.",
                        "Engineered reusable telemetry widgets with Highcharts.",
                        "Designed scalable React frontend architectures using functional components, React Hooks, and TypeScript, emphasizing component reusability and maintainability.",
                    ],
                ),
                ExperienceItem(
                    role="Frontend Specialist",
                    company="ACI Logistix",
                    period="March 2022 – March 2025",
                    location="India",
                    highlights=[
                        "Led migration of multiple legacy AngularJS modules to Angular (v14).",
                        "Introduced NgRx-based state management across modules.",
                        "Published and maintained internal npm packages via Azure Artifacts.",
                        "Optimized React rendering and application performance using memoization, lazy loading, and code-splitting strategies.",
                    ],
                ),
                ExperienceItem(
                    role="Senior Frontend Engineer",
                    company="Maistering B.V",
                    period="January 2019 – March 2022",
                    location="India",
                    highlights=[
                        "Developed and maintained frontend applications using Angular and NgRx.",
                        "Worked on full-stack features involving Angular and .NET.",
                    ],
                ),
            ],
            education=[EducationItem(degree="MCA", institution="MAHE", period="2016-2018")],
        )
        keywords = ["React", "Angular", "TypeScript", "JavaScript", "Playwright", "Unit Testing"]
        audit = generator_chain._perform_competency_audit(base, keywords, "Technical Lead - Frontend")

        # 1. Heuristic + 1-page condensation must keep verified React bullets in experience
        aligned = generator_chain._align_resume_heuristically(base, audit, target_role="Technical Lead - Frontend", company="Myntra")
        condensed, _ = asyncio.run(generator_chain._condense_for_one_page(aligned, audit, keywords))
        self.assertTrue(any("react" in h.lower() for h in condensed.experience[0].highlights))
        self.assertTrue(any("react" in h.lower() for h in condensed.experience[1].highlights))
        self.assertIn("React", condensed.tagline)

        # 2. _verify_anti_hallucination restores React bullets dropped by LLM & tailors verbatim tagline/summary
        llm_dropped = aligned.model_copy(deep=True)
        llm_dropped.tagline = base.tagline
        llm_dropped.summary = base.summary
        llm_dropped.experience[0].highlights = [h for h in base.experience[0].highlights if "react" not in h.lower()][:4]
        llm_dropped.experience[1].highlights = [h for h in base.experience[1].highlights if "react" not in h.lower()][:3]

        verified, _ = generator_chain._verify_anti_hallucination(
            base,
            llm_dropped,
            doc_type="resume",
            target_role="Technical Lead - Frontend",
            company="Myntra",
            audit=audit,
            keywords=keywords,
        )
        self.assertTrue(any("react" in h.lower() for h in verified.experience[0].highlights))
        self.assertTrue(any("react" in h.lower() for h in verified.experience[1].highlights))
        self.assertNotEqual(verified.tagline, base.tagline)
        self.assertNotEqual(verified.summary, base.summary)

        # 3. _run_llm_alignment_stream must exclude stale raw_text from LLM prompt payload
        captured_prompts = []

        class FakeChunk:
            def __init__(self, content):
                self.content = content

        class FakeLLM:
            async def astream(self, messages):
                captured_prompts.append(messages[1].content)
                payload = json.dumps(llm_dropped.model_dump(exclude={"raw_text"}))
                yield FakeChunk(f"Phase 1: Aligned.\n```json\n{payload}\n```")

        async def collect_stream():
            events = []
            async for ev in generator_chain._run_llm_alignment_stream(
                FakeLLM(),
                base,
                "Required Skills react angular typescript",
                "Technical Lead - Frontend",
                audit,
                company="Myntra",
                strict_one_page=True,
            ):
                events.append(ev)
            return events

        asyncio.run(collect_stream())
        self.assertTrue(captured_prompts)
        self.assertNotIn("STALE_RAW_TEXT_WITHOUT_REACT_POWER_APPS_XAMARIN", captured_prompts[0])

    def test_jd_bullet_ranking_and_bloated_tagline_cleanup(self):
        """Verifies LLM bullets matching core JD stack/AI rank near the top and bloated prose taglines snap cleanly."""
        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        keywords = ["Angular", "TypeScript", "React", "AI", "LangChain", "Architecture"]
        audit = generator_chain._perform_competency_audit(base, keywords, "Frontend Engineer")

        bloated = base.model_copy(deep=True)
        bloated.tagline = (
            "Building fast, reliable, and accessible web platforms at enterprise scale, "
            "with expertise in AI-powered applications and scalable frontend architecture."
        )
        bloated.summary = "Frontend Engineer with expertise in AI-powered applications and scalable frontend architecture."

        verified, _ = generator_chain._verify_anti_hallucination(
            base,
            bloated,
            doc_type="resume",
            target_role="Frontend Engineer",
            company="Karta",
            audit=audit,
            keywords=keywords,
        )
        top_three = " ".join(verified.experience[0].highlights[:3]).lower()
        self.assertTrue("react" in top_three or "langchain" in top_three, f"Expected React/LangChain in top 3: {verified.experience[0].highlights[:3]}")
        self.assertLessEqual(len(verified.tagline or ""), 95)
        self.assertNotIn("with expertise", (verified.tagline or "").lower())

    def test_skill_components_endpoint_and_auto_populate_in_generation(self):
        """Verifies /api/resume/skill-components and auto-population of company skill_descriptions during generation."""
        from backend.app.main import app
        from backend.app.services.browser_research import browser_research_tool
        BrowserToolCls = type(browser_research_tool)

        async def run_calls():
            async def send_req(payload):
                received = []
                body_bytes = json.dumps(payload).encode("utf-8")

                async def send(msg):
                    received.append(msg)

                async def receive():
                    return {"type": "http.request", "body": body_bytes, "more_body": False}

                scope = {
                    "type": "http",
                    "method": "POST",
                    "path": "/api/resume/skill-components",
                    "headers": [(b"content-type", b"application/json")],
                }
                await app(scope, receive, send)
                start = next(m for m in received if m["type"] == "http.response.start")
                body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
                return start["status"], body

            status_bad, _ = await send_req({"skill": "   "})
            self.assertEqual(status_bad, 400)

            fake_mf_research = {
                "query": "Module Federation",
                "engine_used": "playwright_chrome",
                "sources": [{"title": "Webpack Module Federation", "url": "https://webpack.js.org/concepts/module-federation/", "snippet": "Independent microfrontend remoteEntry.js runtime sharing and shared dependencies."}],
                "summary": "Independent microfrontend remoteEntry.js runtime sharing.",
                "technical_hints": ["Remote Entry", "Shared Dependencies", "Microfrontends", "Dynamic Remotes"],
            }
            with patch.object(BrowserToolCls, "research_skill", return_value=fake_mf_research):
                status_ok, data = await send_req({
                    "skill": "Module Federation",
                    "role": "Senior Frontend Engineer",
                    "company": "Karta Partner",
                    "llm_config": {"provider": "heuristic"},
                })
                self.assertEqual(status_ok, 200)
                self.assertTrue(data["success"])
                self.assertGreaterEqual(len(data["technical_components"]), 3)
                self.assertIn("Microfrontends", data["achievement_task"])
                self.assertEqual(data["provider"], "web (playwright_chrome)")
                self.assertEqual(data["web_hints"], ["Remote Entry", "Shared Dependencies", "Microfrontends", "Dynamic Remotes"])

            fake_ang_research = {
                "query": "Angular",
                "engine_used": "playwright_chrome",
                "sources": [{"title": "Angular Docs", "url": "https://angular.dev/", "snippet": "Signals, Standalone Components, Deferrable Views, SSR Hydration, Zoneless change detection."}],
                "summary": "Modern Angular architecture with Signals, Standalone Components, and Deferrable Views.",
                "technical_hints": ["Angular Signals", "Standalone Components", "Deferrable Views", "Zoneless Change Detection"],
            }
            with patch.object(BrowserToolCls, "research_skill", return_value=fake_ang_research):
                st_ang, data_ang = await send_req({
                    "skill": "Angular",
                    "role": "Senior Frontend Engineer",
                    "company": "AVEVA",
                    "llm_config": {"provider": "heuristic"},
                })
                self.assertEqual(st_ang, 200)
                self.assertGreaterEqual(len(data_ang["technical_components"]), 3)

            # Verify active Web + AI synthesis path runs for ALL skills and mixes web research + LLM reasoning
            class FakeSkillResp:
                content = json.dumps({
                    "technical_components": ["Angular Signals", "Standalone Components", "Deferrable Views", "RxJS Interop", "SSR Hydration", "Lazy Loading"],
                    "achievement_task": "Angular Signals, Standalone Components, Deferrable Views, RxJS Interop, SSR Hydration, Lazy Loading.",
                    "suggested_category": "frontendArchitecture",
                })
                usage_metadata = {"input_tokens": 110, "output_tokens": 45, "total_tokens": 155}

            class FakeSkillLLM:
                model_name = "llama3.1:8b"

                async def ainvoke(self, messages):
                    return FakeSkillResp()

            with patch.object(generator_chain, "_get_llm", return_value=FakeSkillLLM()), \
                 patch.object(BrowserToolCls, "research_skill", return_value=fake_ang_research):
                st_ai, data_ai = await send_req({
                    "skill": "Angular",
                    "role": "Senior Frontend Engineer",
                    "company": "AVEVA",
                    "llm_config": {"provider": "auto"},
                })
                self.assertEqual(st_ai, 200)
                self.assertIn("Deferrable Views", data_ai["technical_components"])
                self.assertIn("web+ai", data_ai["provider"])
                self.assertIn("llama3.1:8b", data_ai["provider"])
                self.assertEqual(data_ai["research_engine"], "playwright_chrome")
                self.assertEqual(len(data_ai["web_hints"]), 4)
                self.assertEqual(data_ai["token_usage"]["total_tokens"], 155)

            # Verify unfamiliar typo confirmation delegates to LLM when not in user's base skills
            class FakeTypoLLM:
                model_name = "llama3.1:8b"

                async def ainvoke(self, messages):
                    class R:
                        content = json.dumps({"is_typo": True, "suggested_skill": "Kubernetes"})
                    return R()

            with patch.object(generator_chain, "_get_llm", return_value=FakeTypoLLM()):
                st_llm_typo, body_llm_typo = await send_req({
                    "skill": "Kubernets",
                    "llm_config": {"provider": "auto"},
                })
                self.assertEqual(st_llm_typo, 200)
                self.assertTrue(body_llm_typo["needs_confirmation"])
                self.assertEqual(body_llm_typo["suggested_skill"], "Kubernetes")

        asyncio.run(run_calls())

        # Verify skill_descriptions auto-populate into tailored resume when JD asks for that skill
        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        base.experience[0].technologies = ["Module Federation", "Angular", "React"]
        base.experience[0].skill_descriptions = {
            "Module Federation": "Structured Microfrontends with Module Federation across independently deployed feature shells."
        }
        keywords = ["Module Federation", "React", "Angular", "TypeScript"]
        audit = generator_chain._perform_competency_audit(base, keywords, "Frontend Engineer")
        aligned = generator_chain._align_resume_heuristically(base, audit, target_role="Frontend Engineer", company="Karta")
        self.assertTrue(
            any("module federation" in h.lower() for h in aligned.experience[0].highlights),
            f"Expected Module Federation task auto-populated into highlights: {aligned.experience[0].highlights}",
        )
        rendered = template_engine.render(aligned, template_id="modern", base_resume=base)
        self.assertIn("Key Stack:", rendered)
        self.assertIn("Module Federation", rendered)

    def test_format_company_section_endpoint_and_conciseness(self):
        """Verifies /api/resume/format-company returns before/after diff, cleaned grammar, and tightened bullets."""
        from backend.app.main import app

        async def run_format():
            received = []
            payload = {
                "role": "Senior Frontend Engineer",
                "company": "AVEVA",
                "highlights": [
                    "Lead Angular migration of entire large enterprise application from v15 to v20.",
                    "Creating reusable visualization widgets using highcharts",
                    "Took full ownership of a large Nx monorepo supporting 5+ Angular applications — cutting build times by 25–35%, enabling faster delivery across multiple teams.",
                ],
                "technologies": ["Highcharts"],
                "llm_config": {"provider": "heuristic"},
            }
            body_bytes = json.dumps(payload).encode("utf-8")

            async def send(msg):
                received.append(msg)

            async def receive():
                return {"type": "http.request", "body": body_bytes, "more_body": False}

            scope = {
                "type": "http",
                "method": "POST",
                "path": "/api/resume/format-company",
                "headers": [(b"content-type", b"application/json")],
            }
            await app(scope, receive, send)
            start = next(m for m in received if m["type"] == "http.response.start")
            body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
            return start["status"], body

        status, body = asyncio.run(run_format())
        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["original"]["highlights"]), 3)
        formatted_hl = body["formatted"]["highlights"]
        self.assertTrue(formatted_hl[0].startswith("Led Angular"))
        self.assertIn("Highcharts.", formatted_hl[1])
        self.assertIn("25–35%", formatted_hl[2])
        self.assertIn("Angular", body["formatted"]["technologies"])
        self.assertIn("Highcharts", body["formatted"]["technologies"])
        self.assertEqual(len(body["diff_items"]), 3)

        # Verify unrestricted generation tightens verbosity cleanly
        base = resume_store.get_base_resume().model_copy(deep=True)
        if base.experience and not any("highcharts" in h.lower() or "visualization" in h.lower() for h in base.experience[0].highlights):
            base.experience[0].highlights.append("Creating reusable visualization widgets using highcharts")
        keywords = ["Angular", "React", "TypeScript", "LangChain", "Playwright"]
        audit = generator_chain._perform_competency_audit(base, keywords, "Frontend Engineer")
        tight = generator_chain._tighten_generated_resume(base, audit, keywords)
        self.assertLessEqual(len(tight.experience[0].highlights), 7)
        for h in tight.experience[0].highlights:
            self.assertLessEqual(len(h), 195)

    def test_skill_typo_confirmation_and_browser_research_tool(self):
        """Verifies skill typos always require confirmation before adding components, and BrowserWebResearchTool API works."""
        from backend.app.main import app
        from backend.app.services.browser_research import browser_research_tool
        BrowserToolCls = type(browser_research_tool)

        async def run_typo_checks():
            from backend.app.services.resume_store import resume_store
            base_with_react = resume_store.get_base_resume().model_copy(deep=True)
            fa_skills = list(base_with_react.skills.get("frontendArchitecture") or [])
            if not any(s.lower() == "react" for s in fa_skills):
                fa_skills.append("React")
            base_with_react.skills["frontendArchitecture"] = fa_skills

            async def post_json(path, payload):
                received = []
                body_bytes = json.dumps(payload).encode("utf-8")

                async def send(msg):
                    received.append(msg)

                async def receive():
                    return {"type": "http.request", "body": body_bytes, "more_body": False}

                scope = {
                    "type": "http",
                    "method": "POST",
                    "path": path,
                    "headers": [(b"content-type", b"application/json")],
                }
                await app(scope, receive, send)
                start = next(m for m in received if m["type"] == "http.response.start")
                body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
                return start["status"], body

            with patch.object(resume_store, "get_base_resume", return_value=base_with_react):
                # 1. Typo "Reakt" must pause for confirmation and NOT auto-generate components yet
                st_typo, body_typo = await post_json("/api/resume/skill-components", {"skill": "Reakt", "llm_config": {"provider": "heuristic"}})
                self.assertEqual(st_typo, 200)
                self.assertTrue(body_typo["needs_confirmation"])
                self.assertTrue(body_typo["possible_typo"])
                self.assertEqual(body_typo["suggested_skill"], "React")
                self.assertNotIn("technical_components", body_typo)

                # 2. Confirming "React" generates technical components cleanly (mocked web research for CI determinism)
                fake_react_res = {
                    "query": "React",
                    "engine_used": "playwright_chrome",
                    "sources": [{"title": "React Docs", "url": "https://react.dev/", "snippet": "React Hooks, Server Components, Concurrent Rendering, Context API, Suspense."}],
                    "summary": "Component-based UI library with React Hooks, Server Components, Suspense, and Concurrent Rendering.",
                    "technical_hints": ["React Hooks", "Server Components", "Concurrent Rendering", "Context API"],
                }
                with patch.object(BrowserToolCls, "research_skill", return_value=fake_react_res):
                    st_confirmed, body_confirmed = await post_json("/api/resume/skill-components", {
                        "skill": "React",
                        "confirm_spelling": True,
                        "llm_config": {"provider": "heuristic"},
                    })
                self.assertEqual(st_confirmed, 200)
                self.assertFalse(body_confirmed.get("possible_typo", False))
                self.assertGreaterEqual(len(body_confirmed["technical_components"]), 3)

                # 3. Exact valid skill like "Java" must NOT falsely trigger "JavaScript" typo warning
                self.assertIsNone(generator_chain._detect_skill_typo("Java"))
                self.assertIsNotNone(generator_chain._detect_skill_typo("Anglar"))

            # 4. /api/research/browser validates empty input and invokes browser research tool cleanly
            st_bad, _ = await post_json("/api/research/browser", {"query": ""})
            self.assertEqual(st_bad, 400)

            fake_browser_res = {
                "engine_used": "playwright_chrome",
                "sources": [{"title": "LangGraph Docs", "url": "https://langchain-ai.github.io/langgraph/", "snippet": "Stateful multi-actor LLM agent workflows with streaming and checkpointing."}],
                "summary": "Stateful multi-actor LLM agent workflows with streaming, state management, and checkpointing.",
            }
            with patch.object(browser_research_tool, "_search_via_playwright_chrome", return_value=fake_browser_res):
                st_res, body_res = await post_json("/api/research/browser", {"query": "LangGraph", "mode": "skill"})
                self.assertEqual(st_res, 200)
                self.assertTrue(body_res["success"])
                self.assertEqual(body_res["engine_used"], "playwright_chrome")
                self.assertEqual(len(body_res["sources"]), 1)

                st_sc, body_sc = await post_json("/api/resume/skill-components", {
                    "skill": "LangGraph",
                    "confirm_spelling": True,
                    "llm_config": {"provider": "heuristic"},
                })
                self.assertEqual(st_sc, 200)
                self.assertEqual(body_sc["research_engine"], "playwright_chrome")
                self.assertEqual(len(body_sc["research_sources"]), 1)

        asyncio.run(run_typo_checks())

    def test_token_observability_tracking_and_endpoints(self):
        """Verifies TokenObservabilityStore extracts provider/estimated tokens and exposes GET/DELETE /api/observability/tokens."""
        from backend.app.main import app
        obs_mod = importlib.import_module("backend.app.services.token_observability")

        class FakeResp:
            usage_metadata = {"input_tokens": 320, "output_tokens": 95, "total_tokens": 415}

        extracted = obs_mod.extract_llm_token_usage("prompt", "out", response_obj=FakeResp())
        self.assertEqual(extracted["total_tokens"], 415)
        self.assertEqual(extracted["token_source"], "provider")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp) / "token_observability.json"
            with patch.object(obs_mod, "DATA_DIR", Path(tmp)), patch.object(obs_mod, "OBSERVABILITY_PATH", tmp_path):
                obs_mod.token_observability.record_execution(
                    operation="resume_generation",
                    target="Karta — Frontend Engineer",
                    provider="ollama",
                    model="llama3.1:8b",
                    prompt_tokens=1500,
                    completion_tokens=420,
                    total_tokens=1920,
                    token_source="provider",
                    duration_ms=2150,
                )

                async def run_api():
                    async def req(method):
                        received = []
                        async def send(msg):
                            received.append(msg)
                        async def receive():
                            return {"type": "http.request", "body": b"", "more_body": False}
                        await app({"type": "http", "method": method, "path": "/api/observability/tokens", "headers": []}, receive, send)
                        st = next(m for m in received if m["type"] == "http.response.start")["status"]
                        body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
                        return st, body

                    st_get, body_get = await req("GET")
                    self.assertEqual(st_get, 200)
                    self.assertEqual(body_get["total_tokens"], 1920)
                    self.assertEqual(body_get["total_executions"], 1)
                    self.assertEqual(body_get["last_execution"]["model"], "llama3.1:8b")

                    st_del, body_del = await req("DELETE")
                    self.assertEqual(st_del, 200)
                    self.assertEqual(body_del["total_tokens"], 0)
                    self.assertEqual(body_del["total_executions"], 0)

                asyncio.run(run_api())

    def test_web_io_tracing_and_content_screening_agent(self):
        """Verifies Chrome/Web input+output tracking and mandatory profanity/explicit content screening across outputs."""
        from backend.app.main import app
        from backend.app.services.browser_research import browser_research_tool
        from backend.app.services.content_screening import content_screening_agent

        obs_mod = importlib.import_module("backend.app.services.token_observability")
        BrowserToolCls = type(browser_research_tool)

        # 1. Verify zero false positives on legitimate technical resume vocabulary (Scunthorpe check)
        clean_sample = "Built Analytics dashboards with Sass, Scrum, Class modules, Shell scripts, Pass assertions, and Puppeteer."
        sanitized_clean, clean_rep = asyncio.run(
            content_screening_agent.screen_text(clean_sample, operation="unit_test", target="clean", record_audit=False)
        )
        self.assertTrue(clean_rep["passed"])
        self.assertEqual(clean_rep["action"], "clean")
        self.assertEqual(sanitized_clean, clean_sample)

        # 2. Verify DuckDuckGo redirect URL normalization
        wrapped_url = "//duckduckgo.com/l/?uddg=https%3A%2F%2Fangular.dev%2Fguide%2Fsignals&rut=abc123"
        self.assertEqual(browser_research_tool._normalize_result_url(wrapped_url), "https://angular.dev/guide/signals")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp) / "token_observability.json"
            with patch.object(obs_mod, "DATA_DIR", Path(tmp)), patch.object(obs_mod, "OBSERVABILITY_PATH", tmp_path):
                # 3. Verify browser search records exact Input+Output and filters NSFW/profane web snippets before AI sees them
                dirty_chrome_res = {
                    "engine_used": "playwright_chrome",
                    "sources": [
                        {"title": "Explicit Porn Spam", "url": "https://spam.example", "snippet": "Hot nude porn xxx explicit content"},
                        {"title": "Angular Signals Guide", "url": "https://angular.dev/guide/signals", "snippet": "Fine-grained reactivity with Signals and bullsh*t free zone-less rendering."},
                    ],
                    "summary": "Fine-grained reactivity with Signals. Explicit nsfw porn spam.",
                }

                async def run_safety_checks():
                    async def post_json(path, payload):
                        received = []
                        body_bytes = json.dumps(payload).encode("utf-8")
                        async def send(msg):
                            received.append(msg)
                        async def receive():
                            return {"type": "http.request", "body": body_bytes, "more_body": False}
                        await app({"type": "http", "method": "POST", "path": path, "headers": [(b"content-type", b"application/json")]}, receive, send)
                        st = next(m for m in received if m["type"] == "http.response.start")["status"]
                        body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
                        return st, body

                    with patch.object(BrowserToolCls, "_search_via_playwright_chrome", return_value=dirty_chrome_res):
                        st_w, body_w = await post_json("/api/research/browser", {
                            "query": "Angular Signals",
                            "mode": "skill",
                            "role": "Frontend Engineer",
                            "company": "AVEVA",
                        })
                        self.assertEqual(st_w, 200)
                        self.assertFalse(body_w["content_safety"]["passed"])
                        # Explicit porn source must be dropped; remaining snippet must not expose raw profanity
                        self.assertEqual(len(body_w["sources"]), 1)
                        self.assertNotIn("porn", body_w["summary"].lower())
                        self.assertIn("web_trace", body_w)
                        self.assertEqual(body_w["web_trace"]["input"]["query"], "Angular Signals core features technical architecture capabilities Frontend Engineer")
                        self.assertEqual(body_w["web_trace"]["engine"], "playwright_chrome")

                    # 4. Verify profanity in AI bullet rewrite output is caught & sanitized by screening agent
                    class DirtyLLMResp:
                        content = "Architected fucking awesome Angular Signals dashboards and shit."
                        usage_metadata = {"input_tokens": 50, "output_tokens": 20, "total_tokens": 70}

                    class DirtyLLM:
                        model_name = "llama3.1:8b"
                        async def ainvoke(self, messages):
                            return DirtyLLMResp()

                    with patch.object(generator_chain, "_get_llm", return_value=DirtyLLM()):
                        st_r, body_r = await post_json("/api/resume/rephrase-bullet", {
                            "text": "Built Angular Signals dashboards.",
                            "role": "Senior Frontend Engineer",
                            "company": "AVEVA",
                        })
                        self.assertEqual(st_r, 200)
                        self.assertFalse(body_r["content_safety"]["passed"])
                        self.assertNotIn("fucking", body_r["rephrased"].lower())
                        self.assertNotIn("shit", body_r["rephrased"].lower())

                    # 5. Check observability GET endpoint reflects BOTH web traces and safety screening logs
                    received = []
                    async def send(msg):
                        received.append(msg)
                    async def receive():
                        return {"type": "http.request", "body": b"", "more_body": False}
                    await app({"type": "http", "method": "GET", "path": "/api/observability/tokens", "headers": []}, receive, send)
                    obs_body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
                    self.assertGreaterEqual(obs_body["total_web_traces"], 1)
                    self.assertGreaterEqual(obs_body["chrome_web_traces"], 1)
                    self.assertGreaterEqual(obs_body["total_screenings"], 2)
                    self.assertGreaterEqual(obs_body["safety_flagged_count"], 2)
                    self.assertEqual(obs_body["web_traces"][0]["input"]["company"], "AVEVA")

                asyncio.run(run_safety_checks())

    def test_job_discovery_pluggable_sources_vault_and_guardrails(self):
        """Verifies pluggable job adapters, encrypted credential vault, SSRF/challenge guardrails, filtering, and JD extraction."""
        from backend.app.main import app

        vault_mod = importlib.import_module("backend.app.services.credential_vault")
        sources_mod = importlib.import_module("backend.app.services.job_sources")
        agent_mod = importlib.import_module("backend.app.services.job_automation_agent")
        obs_mod = importlib.import_module("backend.app.services.token_observability")

        # 1. SSRF guardrail checks
        self.assertFalse(vault_mod.validate_public_https_url("http://linkedin.com/jobs")[0])
        self.assertFalse(vault_mod.validate_public_https_url("https://127.0.0.1:8080/jobs")[0])
        self.assertFalse(vault_mod.validate_public_https_url("https://localhost/admin")[0])
        self.assertFalse(vault_mod.validate_public_https_url("file:///etc/passwd")[0])
        self.assertTrue(vault_mod.validate_public_https_url("https://www.linkedin.com/jobs")[0])

        # 2. Challenge & login-wall guardrail detectors
        self.assertIsNotNone(agent_mod.job_automation_agent._detect_challenge("https://example.com", "Please solve the reCAPTCHA to continue"))
        self.assertIsNotNone(agent_mod.job_automation_agent._detect_challenge("https://example.com", "Enter two-factor authentication OTP"))
        self.assertIsNone(agent_mod.job_automation_agent._detect_challenge("https://example.com/jobs", "Senior Angular Frontend Engineer"))
        # Verify LinkedIn multi-location splitting cleanly builds per-city search URLs
        li_urls = sources_mod.LinkedInJobSource().build_search_urls(
            sources_mod.JobSearchRequirements(role="Frontend Engineer", keywords="Angular, React, TypeScript", location="Netherlands, India, Amsterdam")
        )
        self.assertEqual(len(li_urls), 3)
        self.assertIn("location=Netherlands", li_urls[0])
        self.assertIn("location=India", li_urls[1])
        # Verify off-domain role ("Remote Office Assistant") cannot sneak in at high match score for "Frontend Engineer"
        off_domain_job = sources_mod.DiscoveredJob(
            id="off_1",
            source_id="remotive",
            source_name="Remotive",
            title="Remote Office Assistant",
            company="AdminCo",
            location="Worldwide",
            url="https://remotive.com/remote-jobs/1",
            snippet="Administrative bookkeeping, payroll, git, html, css performance tasks.",
            description="Administrative bookkeeping, payroll, microsoft excel, git, html, css performance tasks.",
            remote=True,
        )
        scored_off = agent_mod.job_automation_agent._score_and_filter_jobs(
            [off_domain_job],
            resume_store.get_base_resume(),
            sources_mod.JobSearchRequirements(role="Frontend Engineer", keywords="Angular, React", min_match_score=50),
        )
        self.assertEqual(len(scored_off), 0)
        self.assertTrue(agent_mod.job_automation_agent._is_login_wall(
            "https://www.linkedin.com/authwall",
            {"inputs": [{"type": "password", "selector": "#pw"}], "job_cards": []},
        ))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            with patch.object(vault_mod, "DATA_DIR", tmp_dir), \
                 patch.object(vault_mod, "VAULT_PATH", tmp_dir / "vault.json"), \
                 patch.object(vault_mod, "SESSIONS_DIR", tmp_dir / "sessions"), \
                 patch.object(vault_mod, "KEY_PATH", tmp_dir / ".vault.key"), \
                 patch.object(sources_mod, "DATA_DIR", tmp_dir), \
                 patch.object(sources_mod, "CUSTOM_SOURCES_PATH", tmp_dir / "sources.json"), \
                 patch.object(obs_mod, "DATA_DIR", tmp_dir), \
                 patch.object(obs_mod, "OBSERVABILITY_PATH", tmp_dir / "obs.json"):

                async def run_job_agent_flow():
                    async def req_json(method, path, payload=None):
                        received = []
                        body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else b""
                        async def send(msg):
                            received.append(msg)
                        async def receive():
                            return {"type": "http.request", "body": body_bytes, "more_body": False}
                        headers = [(b"content-type", b"application/json")] if payload is not None else []
                        if "?" in path:
                            raw_path, raw_qs = path.split("?", 1)
                        else:
                            raw_path, raw_qs = path, ""
                        await app({"type": "http", "method": method, "path": raw_path, "query_string": raw_qs.encode("utf-8"), "headers": headers}, receive, send)
                        st = next(m for m in received if m["type"] == "http.response.start")["status"]
                        body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
                        return st, body

                    # 3. Encrypted vault storage & masked API response
                    with self.assertRaises(ValueError):
                        vault_mod.credential_vault.save_credentials("linkedin", "user@example.com", "Secret!123", consent_to_save=False)

                    st_cred, body_cred = await req_json("POST", "/api/jobs/credentials", {
                        "source_id": "linkedin",
                        "username": "vishnu@example.com",
                        "password": "MyUltraSecretPassword!",
                        "consent_to_save": True,
                    })
                    self.assertEqual(st_cred, 200)
                    self.assertTrue(body_cred["status"]["has_saved_credentials"])
                    raw_vault_disk = (tmp_dir / "vault.json").read_text(encoding="utf-8")
                    self.assertNotIn("MyUltraSecretPassword!", raw_vault_disk)
                    self.assertNotIn("vishnu@example.com", raw_vault_disk)

                    st_list_c, body_list_c = await req_json("GET", "/api/jobs/credentials")
                    self.assertEqual(st_list_c, 200)
                    self.assertNotIn("MyUltraSecretPassword!", json.dumps(body_list_c))
                    self.assertEqual(vault_mod.credential_vault.get_credentials("linkedin"), ("vishnu@example.com", "MyUltraSecretPassword!"))

                    # 4. Pluggable custom source registration & SSRF rejection
                    st_bad_src, _ = await req_json("POST", "/api/jobs/sources", {
                        "display_name": "Evil Local",
                        "base_url": "http://127.0.0.1:9000/jobs",
                    })
                    self.assertEqual(st_bad_src, 400)

                    st_good_src, body_good_src = await req_json("POST", "/api/jobs/sources", {
                        "display_name": "Ashby Tech Board",
                        "base_url": "https://jobs.ashbyhq.com/example",
                        "requires_auth": False,
                    })
                    self.assertEqual(st_good_src, 200)
                    custom_id = body_good_src["source"]["source_id"]

                    # 5. UI Navigator identification & Auth-Wall Pause vs Discovered Job Filtering
                    AgentCls = type(agent_mod.job_automation_agent)
                    ui_snap = {
                        "url": "https://www.linkedin.com/jobs/search/",
                        "inputs": [
                            {"type": "text", "name": "keywords", "selector": "input[name='keywords']"},
                            {"type": "text", "name": "location", "selector": "input[name='location']"},
                        ],
                        "buttons": [{"text": "Search Jobs", "selector": "button[type='submit']"}],
                        "job_cards": [],
                    }
                    ui_plan = await agent_mod.job_automation_agent._identify_ui_with_agent(ui_snap)
                    self.assertEqual(ui_plan["search_selector"], "input[name='keywords']")
                    self.assertEqual(ui_plan["location_selector"], "input[name='location']")

                    async def fake_nav(self_agent, plugin, req, supplied_creds=None, save_credentials=False, llm=None):
                        if plugin.source_id == custom_id:
                            return {
                                "status": "needs_credentials",
                                "auth_source": custom_id,
                                "auth_source_name": plugin.display_name,
                                "auth_message": "Sign in needed.",
                                "jobs": [],
                                "ui_steps": ["Paused at login form."],
                            }
                        return {
                            "status": "ok",
                            "jobs": [
                                sources_mod.DiscoveredJob(
                                    id="li_1",
                                    source_id="linkedin",
                                    source_name="LinkedIn Jobs",
                                    title="Senior Frontend Engineer (Angular & TypeScript)",
                                    company="Acme EU",
                                    location="Amsterdam, Netherlands (Remote)",
                                    url="https://www.linkedin.com/jobs/view/123456/",
                                    description="We are hiring a Senior Frontend Engineer skilled in Angular, TypeScript, Nx, RxJS, and Playwright.",
                                    snippet="Angular, TypeScript, Nx, RxJS, and Playwright.",
                                    easy_apply=True,
                                    remote=True,
                                    needs_full_extraction=False,
                                ),
                                sources_mod.DiscoveredJob(
                                    id="li_2",
                                    source_id="linkedin",
                                    source_name="LinkedIn Jobs",
                                    title="Embedded Firmware C++ Developer",
                                    company="ChipCorp",
                                    location="Austin, TX",
                                    url="https://www.linkedin.com/jobs/view/999999/",
                                    description="RTOS, bare metal C++, embedded Linux kernel drivers.",
                                    snippet="Embedded C++, RTOS, kernel drivers.",
                                    remote=False,
                                    needs_full_extraction=False,
                                ),
                            ],
                            "ui_steps": ["Extracted 2 jobs via LinkedIn UI."],
                        }

                    with patch.object(AgentCls, "_navigate_source_with_playwright", new=fake_nav):
                        st_search, body_search = await req_json("POST", "/api/jobs/search", {
                            "source_ids": ["linkedin", custom_id],
                            "requirements": {
                                "role": "Senior Frontend Engineer",
                                "keywords": "Angular, TypeScript",
                                "remote_only": True,
                                "min_match_score": 25,
                            },
                            "llm_config": {"provider": "heuristic"},
                        })
                        self.assertEqual(st_search, 200)
                        self.assertTrue(body_search["needs_credentials"])
                        self.assertEqual(body_search["auth_prompt"]["source_id"], custom_id)
                        self.assertEqual(body_search["filtered_count"], 1)
                        self.assertEqual(body_search["jobs"][0]["company"], "Acme EU")
                        self.assertIn("Angular", body_search["jobs"][0]["direct_matches"])

                    # 6. Full JD extraction + Content Safety Screening before sending to Tailored Resume
                    st_ext, body_ext = await req_json("POST", "/api/jobs/extract", {
                        "url": "https://www.linkedin.com/jobs/view/123456/",
                        "title": "Senior Frontend Engineer",
                        "company": "Acme EU",
                        "existing_description": "Build Angular & TypeScript web apps at scale with Playwright testing and Design Systems. Fucking amazing shit.",
                        "llm_config": {"provider": "heuristic"},
                    })
                    self.assertEqual(st_ext, 200)
                    self.assertTrue(body_ext["success"])
                    self.assertFalse(body_ext["content_safety"]["passed"])
                    self.assertNotIn("fucking", body_ext["job_description"].lower())
                    self.assertIn("Angular", body_ext["direct_matches"])

                    st_del_s, body_del_s = await req_json("DELETE", f"/api/jobs/sources?id={custom_id}")
                    self.assertEqual(st_del_s, 200)
                    self.assertTrue(body_del_s["success"])

                asyncio.run(run_job_agent_flow())

    def test_regional_resume_tone_and_web_first_detection(self):
        """Verifies automatic region detection (JD -> Web fallback -> Ambiguous/Unclear ask) and regional tone shaping."""
        from backend.app.main import app
        from backend.app.services.browser_research import browser_research_tool

        base = resume_store.get_base_resume()
        BrowserToolCls = type(browser_research_tool)

        # Verify pronoun 'us' ("About us") does not falsely trigger 'us' region
        self.assertEqual(generator_chain._scan_regions_in_text("About us: join us to build modern web apps with us."), {})

        async def run_region_checks():
            async def post_json(path, payload):
                received = []
                body_bytes = json.dumps(payload).encode("utf-8")
                async def send(msg):
                    received.append(msg)
                async def receive():
                    return {"type": "http.request", "body": body_bytes, "more_body": False}
                await app({"type": "http", "method": "POST", "path": path, "headers": [(b"content-type", b"application/json")]}, receive, send)
                st = next(m for m in received if m["type"] == "http.response.start")["status"]
                body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
                return st, body

            # 1. Clear US JD detects 'us' directly without needing ambiguity prompt
            st_us, body_us = await post_json("/api/generate/preflight", {
                "job_input": {
                    "target_title": "Senior Frontend Engineer",
                    "job_description": "Join our San Francisco, CA engineering team! Requires Angular, TypeScript, and React. $180k + 401(k).",
                }
            })
            self.assertEqual(st_us, 200)
            self.assertEqual(body_us["region_status"], "resolved")
            self.assertEqual(body_us["target_region"], "us")

            # 2. Unclear JD with company name -> looks up Web FIRST, auto-resolves single region ('europe')
            fake_eu_web = {
                "engine_used": "playwright_chrome",
                "sources": [{"title": "Adyen HQ", "url": "https://www.adyen.com", "snippet": "Adyen is a Dutch fintech headquartered in Amsterdam, Netherlands."}],
                "summary": "Adyen headquarters in Amsterdam, Netherlands (Europe).",
            }
            with patch.object(BrowserToolCls, "research_job_or_company", return_value=fake_eu_web):
                st_eu, body_eu = await post_json("/api/generate/preflight", {
                    "job_input": {
                        "target_title": "Frontend Engineer",
                        "job_description": "About Adyen: Build modern Angular and TypeScript web applications for global merchants.",
                    }
                })
                self.assertEqual(st_eu, 200)
                self.assertEqual(body_eu["region_status"], "resolved")
                self.assertEqual(body_eu["target_region"], "europe")
                self.assertEqual(body_eu["region_source"], "web_research")

            # 3. Web finds MULTIPLE regions (US + India + Europe) -> marks 'ambiguous' to ASK user!
            fake_multi_web = {
                "engine_used": "playwright_chrome",
                "sources": [{"title": "GlobalCorp Offices", "url": "https://example.com", "snippet": "Offices in San Francisco, London, and Bangalore, India."}],
                "summary": "Offices in New York (US), Amsterdam (Netherlands), and Bengaluru (India).",
            }
            with patch.object(BrowserToolCls, "research_job_or_company", return_value=fake_multi_web):
                st_amb, body_amb = await post_json("/api/generate/preflight", {
                    "job_input": {
                        "target_title": "Frontend Engineer",
                        "job_description": "About GlobalCorp: Build React and TypeScript platforms.",
                    }
                })
                self.assertEqual(st_amb, 200)
                self.assertEqual(body_amb["region_status"], "ambiguous")
                self.assertGreaterEqual(len(body_amb["candidate_regions"]), 2)

            # 4. Completely unclear JD + offline web -> marks 'unclear' so UI asks user
            with patch.object(BrowserToolCls, "research_job_or_company", return_value={"engine_used": "offline", "sources": [], "summary": ""}):
                st_unc, body_unc = await post_json("/api/generate/preflight", {
                    "job_input": {
                        "target_title": "Frontend Engineer",
                        "job_description": "Build modern Angular and TypeScript applications.",
                    }
                })
                self.assertEqual(st_unc, 200)
                self.assertEqual(body_unc["region_status"], "unclear")

            # 5. Regional tone produces distinct US vs Europe vs India framing
            audit = generator_chain._perform_competency_audit(base, ["Angular", "TypeScript", "React", "Playwright"], "Senior Frontend Engineer")
            res_us = generator_chain._align_resume_heuristically(base, audit, "Senior Frontend Engineer", company="Stripe", target_region="us")
            res_eu = generator_chain._align_resume_heuristically(base, audit, "Senior Frontend Engineer", company="Adyen", target_region="europe")
            res_in = generator_chain._align_resume_heuristically(base, audit, "Senior Frontend Engineer", company="Myntra", target_region="india")
            self.assertEqual(res_us.target_region, "us")
            self.assertEqual(res_eu.target_region, "europe")
            self.assertEqual(res_in.target_region, "india")
            self.assertNotEqual(res_us.summary, res_eu.summary)
            self.assertNotEqual(res_eu.summary, res_in.summary)
            self.assertIn("measurable", res_us.summary.lower())
            self.assertIn("maintainable", res_eu.summary.lower())

        asyncio.run(run_region_checks())

    def test_fluid_wording_and_dynamic_skill_rearrangement(self):
        """Verifies Source of Truth factual grounding while dynamically rearranging skill categories/items & preserving fluid LLM phrasing."""
        base = resume_store.get_base_resume().model_copy(deep=True)
        # Target JD emphasizes testing & tooling rather than frontend architecture first
        keywords = ["Playwright", "Cypress", "Unit Testing", "Jasmine", "Karma", "CI/CD", "Docker"]
        audit = generator_chain._perform_competency_audit(base, keywords, "QA & Frontend Quality Engineer")

        aligned = generator_chain._align_resume_heuristically(base, audit, "QA & Frontend Quality Engineer")
        ordered_cats = list(aligned.skills.keys())
        self.assertGreaterEqual(len(ordered_cats), 2)
        # Category with Playwright/Cypress/testing matches should bubble to the very top
        self.assertTrue(
            any(k in ordered_cats[0].lower() for k in ("testing", "state", "quality", "tooling")),
            f"Expected testing/tooling category ranked first for testing JD, got: {ordered_cats}",
        )
        # Verify matched skills inside the category moved to front
        first_cat_low = [s.lower() for s in aligned.skills[ordered_cats[0]]]
        self.assertTrue(
            any(k in first_cat_low[0] for k in ("playwright", "cypress", "jasmine", "karma", "testing", "ci/cd")),
            f"Expected matched skill first in category, got: {aligned.skills[ordered_cats[0]]}",
        )

        # Verify fluid LLM rephrased bullets & Source of Truth skill_descriptions survive _verify_anti_hallucination cleanly
        llm_rephrased = base.model_copy(deep=True)
        llm_rephrased.tagline = "Frontend Quality & Architecture Specialist • Playwright & CI/CD"
        llm_rephrased.summary = "Rebuilt end-to-end verification and modular frontend architecture using verified enterprise stacks."
        llm_rephrased.experience[0].highlights = [
            "Engineered end-to-end browser test suites in Playwright and Cypress alongside React and Angular release pipelines.",
            "Modernized enterprise Nx workspaces to accelerate multi-team CI/CD delivery by 25–35%.",
        ]
        verified, _ = generator_chain._verify_anti_hallucination(
            base,
            llm_rephrased,
            doc_type="resume",
            target_role="QA & Frontend Quality Engineer",
            audit=audit,
            keywords=keywords,
        )
        self.assertIn("Engineered end-to-end browser test suites in Playwright and Cypress", verified.experience[0].highlights[0])
        self.assertIn("Rebuilt end-to-end verification", verified.summary)

    def test_key_stack_excludes_non_stack_concepts_like_csp_and_rag(self):
        """Verifies LLM Stack Validator Agent validates concrete tools vs architectural concepts/policies without hardcoding."""
        import re
        from backend.app.main import app

        sv_mod = importlib.import_module("backend.app.services.stack_validator")
        base = resume_store.get_base_resume().model_copy(deep=True)
        base.experience[0].technologies = ["Angular", "React", "TypeScript", "LangChain", "RAG", "CSP"]

        class FakeStackLLM:
            model_name = "llama3.1:8b"

            async def ainvoke(self, messages):
                class Resp:
                    content = json.dumps({
                        "valid_stack": ["Angular", "React", "TypeScript", "LangChain"],
                        "excluded": [
                            {"term": "RAG", "reason": "AI retrieval pattern, not a standalone software tool"},
                            {"term": "CSP", "reason": "Browser security policy/header, not a framework"},
                        ],
                    })
                    usage_metadata = {"input_tokens": 90, "output_tokens": 35, "total_tokens": 125}
                return Resp()

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            with patch.object(sv_mod, "DATA_DIR", tmp_dir), \
                 patch.object(sv_mod, "CACHE_PATH", tmp_dir / "stack_cache.json"), \
                 patch.object(generator_chain, "_get_llm", return_value=FakeStackLLM()):

                async def run_render():
                    received = []
                    body_bytes = json.dumps({"resume": base.model_dump(), "template_id": "modern"}).encode("utf-8")
                    async def send(msg):
                        received.append(msg)
                    async def receive():
                        return {"type": "http.request", "body": body_bytes, "more_body": False}
                    await app({"type": "http", "method": "POST", "path": "/api/render", "headers": [(b"content-type", b"application/json")]}, receive, send)
                    return next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8")

                html = asyncio.run(run_render())
                self.assertIn("Angular &bull; React &bull; TypeScript &bull; LangChain", html)
                tech_line_m = re.search(r'<div class="exp-tech-line"[^>]*>.*?</div>', html)
                self.assertIsNotNone(tech_line_m)
                self.assertNotIn("CSP", tech_line_m.group(0))
                self.assertNotIn("RAG", tech_line_m.group(0))
                # Verify LLM decision was cached for subsequent instant preview renders
                self.assertTrue((tmp_dir / "stack_cache.json").is_file())

    def test_desktop_security_headers_cors_and_app_token_guard(self):
        """Verifies loopback CORS restriction, security response headers, and per-launch X-App-Token auth."""
        import os
        from backend.app.main import app

        async def call_asgi(method, path, headers=None, body=b""):
            received = []

            async def send(msg):
                received.append(msg)

            async def receive():
                return {"type": "http.request", "body": body, "more_body": False}

            scope = {"type": "http", "method": method, "path": path, "headers": headers or []}
            await app(scope, receive, send)
            start = next(m for m in received if m["type"] == "http.response.start")
            resp_headers = {k.lower().decode("latin-1"): v.decode("latin-1") for k, v in start["headers"]}
            resp_body = b"".join(m.get("body", b"") for m in received if m["type"] == "http.response.body")
            return start["status"], resp_headers, json.loads(resp_body.decode("utf-8")) if resp_body else {}

        async def run_checks():
            with patch.dict(os.environ, {"RESUME_ARCHITECT_APP_TOKEN": "desktop-secret-token-123"}):
                # 1. /api/health stays accessible for desktop sidecar probe
                st_health, hdr_health, body_health = await call_asgi("GET", "/api/health")
                self.assertEqual(st_health, 200)
                self.assertTrue(body_health["desktop_token_required"])
                self.assertEqual(hdr_health.get("x-content-type-options"), "nosniff")
                self.assertEqual(hdr_health.get("referrer-policy"), "no-referrer")
                self.assertEqual(hdr_health.get("x-frame-options"), "SAMEORIGIN")

                # 2. Protected route rejects missing or wrong X-App-Token with 401
                st_no_tok, _, _ = await call_asgi("GET", "/api/security/audit")
                self.assertEqual(st_no_tok, 401)
                st_bad_tok, _, _ = await call_asgi("GET", "/api/security/audit", headers=[(b"x-app-token", b"wrong")])
                self.assertEqual(st_bad_tok, 401)

                # 3. Valid X-App-Token + allowed local Origin succeeds without wildcard CORS
                st_ok, hdr_ok, body_ok = await call_asgi(
                    "GET",
                    "/api/security/audit",
                    headers=[(b"x-app-token", b"desktop-secret-token-123"), (b"origin", b"http://127.0.0.1:4200")],
                )
                self.assertEqual(st_ok, 200)
                self.assertEqual(hdr_ok.get("access-control-allow-origin"), "http://127.0.0.1:4200")
                self.assertTrue(body_ok["success"])
                check_ids = {c["id"] for c in body_ok["checks"]}
                self.assertIn("localhost_binding", check_ids)
                self.assertIn("desktop_session_token", check_ids)

                # 4. External untrusted Origin gets NO Access-Control-Allow-Origin header
                st_evil, hdr_evil, _ = await call_asgi(
                    "GET",
                    "/api/health",
                    headers=[(b"origin", b"https://evil.example.com")],
                )
                self.assertEqual(st_evil, 200)
                self.assertNotIn("access-control-allow-origin", hdr_evil)

        asyncio.run(run_checks())

    def test_agent_config_and_local_models_endpoints(self):
        """Verifies /api/agents/config encrypted API key vaulting and /api/models/local discovery."""
        from backend.app.main import app

        ac_mod = importlib.import_module("backend.app.services.agent_config")
        vault_mod = importlib.import_module("backend.app.services.credential_vault")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            test_vault = vault_mod.CredentialVault()
            with patch.object(vault_mod, "DATA_DIR", tmp_dir), \
                 patch.object(vault_mod, "VAULT_PATH", tmp_dir / "vault.enc"), \
                 patch.object(vault_mod, "KEY_PATH", tmp_dir / ".vault.key"), \
                 patch.object(ac_mod, "credential_vault", test_vault), \
                 patch.object(ac_mod, "DATA_DIR", tmp_dir), \
                 patch.object(ac_mod, "AGENT_CONFIG_PATH", tmp_dir / "agent_config.json"):

                async def run_agent_flow():
                    async def call_api(method, path, payload=None):
                        received = []
                        body = json.dumps(payload).encode("utf-8") if payload is not None else b""

                        async def send(msg):
                            received.append(msg)

                        async def receive():
                            return {"type": "http.request", "body": body, "more_body": False}

                        await app({"type": "http", "method": method, "path": path, "headers": [(b"content-type", b"application/json")]}, receive, send)
                        start = next(m for m in received if m["type"] == "http.response.start")
                        resp_body = b"".join(m.get("body", b"") for m in received if m["type"] == "http.response.body")
                        return start["status"], json.loads(resp_body.decode("utf-8"))

                    st_put, put_res = await call_api("PUT", "/api/agents/config", {
                        "default_provider": "ollama",
                        "default_model": "qwen2.5:7b",
                        "openai_api_key": "sk-test-secret-xyz",
                        "agents": {"stack_validator": {"model": "llama3.1:8b", "enabled": True}},
                    })
                    self.assertEqual(st_put, 200)
                    self.assertTrue(put_res["config"]["has_openai_key"])
                    self.assertEqual(put_res["config"]["default_model"], "qwen2.5:7b")
                    self.assertEqual(put_res["config"]["agents"]["stack_validator"]["model"], "llama3.1:8b")

                    # Plaintext API key must NEVER appear in agent_config.json or GET response
                    raw_cfg = (tmp_dir / "agent_config.json").read_text(encoding="utf-8")
                    self.assertNotIn("sk-test-secret-xyz", raw_cfg)
                    st_get, get_res = await call_api("GET", "/api/agents/config")
                    self.assertEqual(st_get, 200)
                    self.assertNotIn("sk-test-secret-xyz", json.dumps(get_res))
                    self.assertEqual(ac_mod.agent_config_store.get_vaulted_api_key("openai"), "sk-test-secret-xyz")

                    # /api/models/local parses installed Ollama models
                    class FakeResp:
                        def __enter__(self):
                            return self
                        def __exit__(self, *args):
                            return False
                        def read(self):
                            return json.dumps({
                                "models": [{"name": "llama3.1:8b", "size": 4900000000, "details": {"parameter_size": "8B", "family": "llama"}}]
                            }).encode("utf-8")

                    with patch("urllib.request.urlopen", return_value=FakeResp()):
                        st_models, models_res = await call_api("GET", "/api/models/local")
                        self.assertEqual(st_models, 200)
                        self.assertTrue(models_res["ollama_running"])
                        self.assertEqual(models_res["installed_models"][0]["name"], "llama3.1:8b")

                    st_bad_pull, _ = await call_api("POST", "/api/models/pull", {"model": "invalid model!"})
                    self.assertEqual(st_bad_pull, 400)

                asyncio.run(run_agent_flow())

    def test_update_checker_semver_and_endpoint(self):
        """Verifies SemVer ordering, GitHub Releases update detection, and /api/updates/check."""
        from backend.app.main import app
        uc = importlib.import_module("backend.app.services.update_checker")

        self.assertTrue(uc.is_newer_version("1.1.0", "1.0.0"))
        self.assertTrue(uc.is_newer_version("1.10.0", "1.2.0"))
        self.assertTrue(uc.is_newer_version("1.0.0", "1.0.0-rc.1"))
        self.assertFalse(uc.is_newer_version("1.0.0", "1.0.0"))
        self.assertFalse(uc.is_newer_version("0.9.9", "1.0.0"))

        fake_release = {
            "tag_name": "v2.1.0",
            "name": "Resume Architect v2.1.0",
            "html_url": "https://github.com/TechieWithBeard/resume-generator/releases/tag/v2.1.0",
            "published_at": "2026-12-27T10:00:00Z",
            "body": "Added auto-updater and desktop improvements.",
            "draft": False,
            "assets": [
                {
                    "name": "Resume-Architect-2.1.0-arm64.dmg",
                    "browser_download_url": "https://github.com/TechieWithBeard/resume-generator/releases/download/v2.1.0/Resume-Architect-2.1.0-arm64.dmg",
                    "size": 104857600,
                }
            ],
        }

        async def call_updates():
            received = []

            async def send(msg):
                received.append(msg)

            async def receive():
                return {"type": "http.request", "body": b"", "more_body": False}

            with patch.object(uc, "_fetch_latest_release_sync", return_value=fake_release), \
                 patch.object(uc, "get_current_version", return_value="1.0.0"):
                uc._cached_result = None
                await app(
                    {
                        "type": "http",
                        "method": "GET",
                        "path": "/api/updates/check",
                        "query_string": b"force=1",
                        "headers": [],
                    },
                    receive,
                    send,
                )
            start = next(m for m in received if m["type"] == "http.response.start")
            body = json.loads(next(m for m in received if m["type"] == "http.response.body")["body"].decode("utf-8"))
            return start["status"], body

        status, body = asyncio.run(call_updates())
        self.assertEqual(status, 200)
        self.assertTrue(body["update_available"])
        self.assertEqual(body["current_version"], "1.0.0")
        self.assertEqual(body["latest_version"], "2.1.0")
        self.assertEqual(body["download_assets"][0]["size_mb"], 100.0)

    def test_frozen_electron_bundled_root_serves_frontend_index(self):
        """Verifies PyInstaller --onefile sidecar resolves Electron Resources frontend assets over sys._MEIPASS."""
        import os
        import sys
        from backend.app.main import app
        from backend.app.services import app_paths

        with tempfile.TemporaryDirectory() as tmp:
            res_root = Path(tmp) / "Resources"
            browser_dir = res_root / "frontend" / "dist" / "frontend" / "browser"
            browser_dir.mkdir(parents=True, exist_ok=True)
            (browser_dir / "index.html").write_text("<html><title>Resume Architect</title></html>", encoding="utf-8")
            (res_root / "VERSION").write_text("1.0.2\n", encoding="utf-8")
            meipass_dir = Path(tmp) / "_MEI_temp"
            meipass_dir.mkdir(parents=True, exist_ok=True)
            fake_exe = res_root / "backend-bin" / "resume-architect-engine"
            fake_exe.parent.mkdir(parents=True, exist_ok=True)
            fake_exe.write_text("", encoding="utf-8")

            with patch.object(sys, "frozen", True, create=True), \
                 patch.object(sys, "_MEIPASS", str(meipass_dir), create=True), \
                 patch.object(sys, "executable", str(fake_exe)), \
                 patch.dict(os.environ, {"RESUME_ARCHITECT_RESOURCES_DIR": str(res_root)}):
                self.assertEqual(app_paths.get_bundled_root().resolve(), res_root.resolve())

                # Also verify without RESUME_ARCHITECT_RESOURCES_DIR via sys.executable parent.parent
                with patch.dict(os.environ, {"RESUME_ARCHITECT_RESOURCES_DIR": ""}):
                    self.assertEqual(app_paths.get_bundled_root().resolve(), res_root.resolve())

                async def get_root():
                    received = []
                    async def send(msg):
                        received.append(msg)
                    async def receive():
                        return {"type": "http.request", "body": b"", "more_body": False}
                    await app({"type": "http", "method": "GET", "path": "/", "headers": []}, receive, send)
                    st = next(m for m in received if m["type"] == "http.response.start")["status"]
                    body = b"".join(m.get("body", b"") for m in received if m["type"] == "http.response.body").decode("utf-8")
                    return st, body

                st, html_body = asyncio.run(get_root())
                self.assertEqual(st, 200)
                self.assertIn("Resume Architect", html_body)

    def test_verb_diversity_cliche_scrubbing_and_strict_ats_scorer(self):
        """Verifies repeated opening verbs & buzzword clichés are eliminated and ResumeScoreChecker flags weak resumes."""
        from backend.app.models.resume import EducationItem, ExperienceItem, ResumeData
        from backend.app.services.generator_chain import generator_chain
        from backend.app.services.resume_score_checker import resume_score_checker

        noisy_resume = ResumeData(
            name="Jordan Lee",
            title="Frontend Engineer",
            location="Amsterdam",
            email="jordan@example.com",
            linkedin="https://linkedin.com/in/jordan-lee",
            summary="Highly skilled Frontend Engineer with 7+ years of experience building dynamic web platforms.",
            experience=[
                ExperienceItem(
                    role="Senior Frontend Engineer",
                    company="Acme Cloud",
                    period="2023 - Present",
                    location="Amsterdam",
                    highlights=[
                        "Architected scalable React frontend architectures using React Hooks and TypeScript.",
                        "Architected an AI-powered RAG solution using LangChain for monitoring insights.",
                        "Architected and led migration of enterprise portal from Angular v15 to v20.",
                        "Architected a tenant-aware CSP engine with dynamic frame-src policies.",
                    ],
                )
            ],
            education=[EducationItem(degree="M.Sc. Computer Science", institution="Delft University", period="2015-2017")],
            skills={"frontendArchitecture": ["Angular", "React", "TypeScript", "Playwright"]},
        )

        # 1. Strict scorer catches repetition (4x Architected), clichés ('highly skilled', 'dynamic'), and 0% metrics
        raw_audit = resume_score_checker.audit(noisy_resume)
        self.assertLess(raw_audit["dimensions"]["measurable_results"]["score"], 35)
        self.assertLess(raw_audit["dimensions"]["word_choice"]["score"], 85)
        self.assertLess(raw_audit["dimensions"]["summary_statement"]["score"], 95)
        joined_recs = " ".join(raw_audit["recommendations"]).lower()
        self.assertIn("architected", joined_recs)
        self.assertIn("highly skilled", joined_recs)
        self.assertIn("lack numbers/metrics", joined_recs)

        # 2. GeneratorChain scrubber & verb diversifier fix repetition and clichés without fabricating metrics
        cleaned_summary = generator_chain._scrub_cliches_and_typos(noisy_resume.summary)
        self.assertNotIn("highly skilled", cleaned_summary.lower())
        self.assertNotIn("dynamic", cleaned_summary.lower())

        exps_copy = [noisy_resume.experience[0].model_copy(deep=True)]
        swapped = generator_chain._diversify_bullet_openers(exps_copy)
        self.assertGreaterEqual(swapped, 3)
        openers = [h.split()[0].lower() for h in exps_copy[0].highlights]
        self.assertEqual(len(openers), len(set(openers)))
        for h in exps_copy[0].highlights:
            self.assertNotIn("dynamic", h.lower())

        # 3. Participial tail stripping & em-dash / AI-verb elimination while preserving quantified tails
        slop_exps = [
            ExperienceItem(
                role="Frontend Engineer",
                company="Beta Tech",
                period="2022 - 2024",
                highlights=[
                    "Spearheaded React migration — resulting in seamless scalability, ensuring optimal performance across teams.",
                    "Orchestrated CI optimization in Nx, cutting build times by 35%.",
                    "Pioneered Playwright regression suite, leveraging modern standards for enterprise workflows.",
                ],
            )
        ]
        generator_chain._diversify_bullet_openers(slop_exps)
        cleaned_b0, cleaned_b1, cleaned_b2 = slop_exps[0].highlights
        self.assertNotIn("—", cleaned_b0)
        self.assertNotIn("seamless", cleaned_b0.lower())
        self.assertNotIn("ensuring optimal", cleaned_b0.lower())
        self.assertIn("35%", cleaned_b1)  # Metric tail MUST be preserved!
        self.assertNotIn("leveraging", cleaned_b2.lower())
        self.assertFalse(cleaned_b1.lower().startswith("orchestrated"))
        self.assertFalse(cleaned_b2.lower().startswith("pioneered"))


if __name__ == "__main__":
    unittest.main()



