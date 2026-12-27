import { test, expect } from '@playwright/test';

test.describe('Resume Architect - End-to-End User Flows', () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to root application
    await page.goto('/');
    // Wait for Angular app and base resume to initialize
    await expect(page.locator('app-header')).toBeVisible({ timeout: 15000 });
  });

  test('Flow 1: App Initialization and Ground Truth Verification', async ({ page }) => {
    // Check header branding and ATS badge
    await expect(page.getByRole('heading', { name: 'Resume Architect' })).toBeVisible();
    await expect(page.locator('app-badge').filter({ hasText: 'ATS Engine' })).toBeVisible();

    // Check Ground Truth status in header
    const headerGroundTruthBtn = page.locator('header button').filter({ hasText: 'Source of Truth' });
    await expect(headerGroundTruthBtn).toBeVisible();
    await expect(headerGroundTruthBtn).toContainText(/(Alex Mercer|Vishnu Thankappan)/);

    // Check Source of Truth card in Job Input
    const truthCard = page.locator('div').filter({ hasText: 'Source of Truth' }).first();
    await expect(truthCard).toBeVisible();
    await expect(page.getByText('✓ Loaded & Grounded')).toBeVisible();
    await expect(page.getByText(/(Alex Mercer|Vishnu Thankappan) • \d+ verified roles/)).toBeVisible();

    // Check preview iframe has rendered
    const previewIframe = page.frameLocator('iframe[title="Resume Live Preview"]');
    await expect(previewIframe.locator('body')).toBeVisible({ timeout: 10000 });
    await expect(previewIframe.getByText(/(Alex Mercer|Vishnu Thankappan)/)).toBeVisible();
  });

  test('Flow 2: Ground Truth Page - Inspect, Tab Navigation, and Back Navigation', async ({ page }) => {
    // Navigate to dedicated Source of Truth page via header button
    await page.locator('header [data-testid="source-of-truth-nav-btn"]').click();

    const sotPage = page.locator('app-source-of-truth-page');
    await expect(sotPage).toBeVisible();
    await expect(sotPage.getByText('Candidate Ground Truth (Source of Truth)')).toBeVisible();

    // Verify candidate name input
    const nameInput = sotPage.locator('input[type="text"]').first();
    await expect(nameInput).toHaveValue(/(Alex Mercer|Vishnu Thankappan)/);

    // Test tab navigation
    await sotPage.getByRole('button', { name: /Raw Knowledge Base/ }).click();
    await expect(sotPage.locator('textarea').first()).toBeVisible();

    await sotPage.getByRole('button', { name: /JSON Schema/ }).click();
    await expect(sotPage.locator('textarea').first()).toBeVisible();

    await sotPage.getByRole('button', { name: /Skills & Technical Components/ }).click();
    await expect(sotPage.getByText(/Skills/i).first()).toBeVisible();

    // Return to Resume Studio
    await sotPage.getByRole('button', { name: /Back to Resume Studio/ }).click();
    await expect(page.locator('app-job-input')).toBeVisible();
  });

  test('Flow 3: Document Paradigm Switcher (Resume vs Custom CV)', async ({ page }) => {
    // Initially on Targeted Resume mode
    const resumeModeBtn = page.getByRole('button', { name: /Targeted Resume/ }).first();
    const cvModeBtn = page.getByRole('button', { name: /Custom CV/ }).first();

    await expect(resumeModeBtn).toBeVisible();
    await expect(cvModeBtn).toBeVisible();

    // Switch to Custom CV
    await cvModeBtn.click();
    await expect(page.locator('span').filter({ hasText: 'Executive CV' }).first()).toBeVisible();
    await expect(page.getByText('Bespoke executive CV with company research')).toBeVisible();

    // Switch back to Targeted Resume
    await resumeModeBtn.click();
    await expect(page.locator('span').filter({ hasText: 'Targeted Resume' }).first()).toBeVisible();
    await expect(page.getByText('Condensed 1–2 page ATS profile')).toBeVisible();
  });

  test('Flow 4: Job Input Tabs & Preflight HITL Role Mismatch Detection', async ({ page }) => {
    // Test tab switching: Paste Job Content vs LinkedIn Job URL
    const linkedinTab = page.getByRole('button', { name: /LinkedIn Job URL/ });
    const pasteTab = page.getByRole('button', { name: /Paste Job Content/ });

    await linkedinTab.click();
    await expect(page.locator('#linkedinUrl')).toBeVisible();
    await expect(page.getByRole('button', { name: /Extract/ })).toBeDisabled();

    // Switch back to Paste Job Content
    await pasteTab.click();
    const jdTextarea = page.locator('#jobDesc');
    await expect(jdTextarea).toBeVisible();

    // Type a role with severe mismatch (embedded firmware / hardware kernel)
    const mismatchedJD = `
      Embedded Systems Kernel Engineer:
      Required Qualifications:
      - 5+ years writing low-level bare-metal firmware in C and Assembly
      - Experience with RTOS internals, FPGA synthesis, Verilog, and VHDL
      - Device drivers for PCIe, I2C, SPI, and microcontroller peripheral registers
      - Hardware board bring-up, oscilloscope signal debugging, and JTAG flashing
    `;
    await jdTextarea.fill(mismatchedJD);
    await page.locator('#targetTitle').fill('Embedded Firmware Engineer');

    // Generate button is now enabled
    const generateBtn = page.locator('button[data-testid="generate-btn"]');
    await expect(generateBtn).toBeEnabled();
    await generateBtn.click();

    // Expect Preflight HITL modal to appear
    const mismatchModal = page.locator('div[role="dialog"]').filter({ hasText: 'Preflight Guidance & Region Tone' });
    await expect(mismatchModal).toBeVisible({ timeout: 15000 });

    // Verify modal elements
    await expect(mismatchModal.getByText(/Match/)).toBeVisible();
    await expect(mismatchModal.getByText('Strict Zero-Fabrication Invariant')).toBeVisible();
    await expect(mismatchModal.getByText('Pivot & Transferable Engineering Strengths')).toBeVisible();
    await expect(mismatchModal.locator('label[for="stratStrict"]')).toBeVisible();

    // Select Strict Factual Grounding strategy
    await mismatchModal.locator('#stratStrict').click();
    await expect(mismatchModal.locator('#stratStrict')).toBeChecked();

    // Enter guidance notes
    const notesInput = mismatchModal.locator('#candidateNotes');
    await notesInput.fill('Focus on scalable distributed systems and performance profiling.');
    await expect(notesInput).toHaveValue('Focus on scalable distributed systems and performance profiling.');

    // Cancel / Revise Job Requirements button closes dialog
    await mismatchModal.getByRole('button', { name: 'Revise Job Requirements' }).click();
    await expect(mismatchModal).not.toBeVisible();
  });

  test('Flow 5: End-to-End Resume Generation with Real-Time Streaming', async ({ page, request }) => {
    // Use deterministic heuristic mode for predictable sub-5s CI & local runtime even when Ollama is running
    await request.put('http://localhost:8000/api/agents/config', {
      data: { default_provider: 'heuristic' },
    });
    await page.reload();
    await expect(page.locator('app-header')).toBeVisible({ timeout: 15000 });

    try {
      // Fill relevant Frontend / Full-Stack Job Description with explicit location
      const targetJD = `
        Senior Staff Frontend Engineer (Web Applications) — San Francisco, CA (United States):
        We are looking for an experienced Senior Frontend Engineer in the United States to architect performant web applications.
        Key Responsibilities:
        - Design scalable web architecture using modern TypeScript, Angular, and React
        - Optimize client-side bundle size, Core Web Vitals (LCP, INP), and state synchronization
        - Establish robust unit, component, and end-to-end automated testing pipelines
        - Collaborate with product designers and backend engineers on RESTful and streaming APIs
      `;
      const jdTextarea = page.locator('#jobDesc');
      await jdTextarea.fill(targetJD);

      // Provide optional target role title
      const titleInput = page.locator('#targetTitle');
      await titleInput.fill('Senior Staff Frontend Engineer');

      // Trigger generation (select US region chip explicitly to bypass ambiguous region modal)
      const usBtn = page.locator('app-job-input button').filter({ hasText: 'US' }).first();
      if (await usBtn.isVisible()) {
        await usBtn.click();
      }
      const generateBtn = page.locator('button[data-testid="generate-btn"]');
      await generateBtn.click();

      // Verify Stream Console overlay opens automatically or via overlay button
      const streamConsole = page.locator('app-stream-console');
      await expect(streamConsole).toBeVisible();

      const overlay = page.locator('[data-testid="stream-overlay-modal"]');
      await expect(overlay).toBeVisible({ timeout: 10000 });

      // Check pipeline steps inside overlay
      await expect(overlay.getByText('Job Analysis')).toBeVisible();
      await expect(overlay.getByText('Truth Audit')).toBeVisible();
      await expect(overlay.getByText('Synthesis')).toBeVisible();
      await expect(overlay.getByText('Guardrail')).toBeVisible();

      // Wait for generation to complete
      await expect(generateBtn).not.toContainText('Streaming Real-Time', { timeout: 30000 });

      // Close overlay if open so preview is unobstructed
      const closeOverlayBtn = overlay.locator('[data-testid="close-stream-overlay-btn"]');
      if (await closeOverlayBtn.isVisible()) {
        await closeOverlayBtn.click();
      }

      // Verify preview iframe contains updated tailored resume
      const previewIframe = page.frameLocator('iframe[title="Resume Live Preview"]');
      await expect(previewIframe.locator('body')).toBeVisible();
      await expect(previewIframe.getByText(/(Alex Mercer|Vishnu Thankappan)/)).toBeVisible();
    } finally {
      await request.put('http://localhost:8000/api/agents/config', {
        data: { default_provider: 'auto' },
      });
    }
  });

  test('Flow 6: View Mode Switcher (Single, Split Comparison, and Git Diff)', async ({ page }) => {
    // Click 'Compare with Base'
    await page.getByRole('button', { name: /Compare with Base/ }).click();

    // Verify side-by-side view renders both iframes
    await expect(page.getByText('Profile Comparison:')).toBeVisible();
    await expect(page.getByText('Base Profile (Original)', { exact: true })).toBeVisible();
    await expect(page.getByText('Tailored Application', { exact: true })).toBeVisible();

    const baseIframe = page.frameLocator('iframe[title="Base Resume Source of Truth"]');
    await expect(baseIframe.locator('body')).toBeVisible();
    await expect(baseIframe.getByText(/(Alex Mercer|Vishnu Thankappan)/)).toBeVisible();

    // Click 'Text Diff'
    await page.getByRole('button', { name: /Text Diff/ }).click();

    // Verify Git Diff Viewer is mounted
    const diffViewer = page.locator('app-git-diff-viewer');
    await expect(diffViewer).toBeVisible();
    await expect(diffViewer.getByText('compare:')).toBeVisible();
    await expect(diffViewer.getByText('base/ground-truth')).toBeVisible();

    // Switch back to 'Single View'
    await page.getByRole('button', { name: /Single View/ }).click();
    await expect(page.frameLocator('iframe[title="Resume Live Preview"]').locator('body')).toBeVisible();
  });

  test('Flow 7: Template Studio & Style Customizer Modal', async ({ page }) => {
    // Open Template Studio
    await page.getByRole('button', { name: /Styling/ }).click();

    const studioModal = page.locator('app-template-config-modal app-modal');
    await expect(studioModal).toBeVisible();

    // Check color palettes
    await expect(studioModal.getByText('2. Color Palette')).toBeVisible();
    await expect(studioModal.getByText('Sapphire Tech')).toBeVisible();
    await expect(studioModal.getByText('Emerald Enterprise')).toBeVisible();

    // Select Emerald Enterprise palette
    await studioModal.getByRole('button', { name: 'Emerald Enterprise' }).click();

    // Select Compact Classic template
    await studioModal.getByRole('button', { name: /Compact Classic/ }).click();

    // Save and apply template
    await studioModal.getByRole('button', { name: /Save & Apply Template/ }).click();
    await expect(studioModal).not.toBeVisible();

    // Template selector reflects selection
    const templateSelect = page.locator('select').first();
    await expect(templateSelect).toHaveValue('compact');
  });

  test('Flow 8: Keyword Highlight Toggle and Zoom Controls', async ({ page }) => {
    // Highlight Keywords toggle
    const highlightBtn = page.getByRole('button', { name: /Highlight/ });
    await expect(highlightBtn).toBeVisible();
    await highlightBtn.click();
    await expect(page.getByRole('button', { name: 'Keywords Highlighted' })).toBeVisible();

    // Zoom Controls: Zoom In (+)
    const zoomInBtn = page.getByRole('button', { name: '+', exact: true });
    const zoomResetBtn = page.getByTitle('Reset zoom to 100%');

    await expect(zoomResetBtn).toHaveText('100%');
    await zoomInBtn.click();
    await expect(zoomResetBtn).toHaveText('110%');

    // Zoom Out (-)
    const zoomOutBtn = page.getByRole('button', { name: '−', exact: true });
    await zoomOutBtn.click();
    await expect(zoomResetBtn).toHaveText('100%');
  });

  test('Flow 9: AI Settings Drawer Configuration', async ({ page }) => {
    // Click Settings button in Header
    const settingsBtn = page.locator('header button').filter({ hasText: /⚙️/ });
    await settingsBtn.click();

    // Drawer opens and wait for async settings refresh to settle
    await expect(page.getByText('Local Models, Agents & Security Controls')).toBeVisible();
    await expect(page.locator('app-settings-drawer').getByText(/Ollama (Online|Offline)/)).toBeVisible({ timeout: 10000 });

    // Change provider to heuristic and save
    const providerSelect = page.locator('app-settings-drawer select').first();
    await providerSelect.selectOption('heuristic');

    await page.getByRole('button', { name: 'Save Configuration' }).click();
    await expect(page.getByText('Local models, agent routing, and security protocols saved.')).toBeVisible({ timeout: 10000 });

    // Restore auto so local/CI config remains clean
    await providerSelect.selectOption('auto');
    await page.getByRole('button', { name: 'Save Configuration' }).click();
    await expect(page.getByText('Local models, agent routing, and security protocols saved.')).toBeVisible({ timeout: 10000 });

    // Close drawer
    await page.locator('app-settings-drawer button[title="Close"]').click();
    await expect(page.getByText('Local Models, Agents & Security Controls')).not.toBeVisible();
  });

  test('Flow 10: 9-Dimension Resume Score Checker API Response Verification', async ({ request }) => {
    // Validate score checker endpoint directly via Playwright API testing
    const response = await request.get('/api/resume/score');
    expect(response.ok()).toBeTruthy();

    const data = await response.json();
    expect(data).toHaveProperty('overall_score');
    expect(data.overall_score).toBeGreaterThanOrEqual(0);
    expect(data.overall_score).toBeLessThanOrEqual(100);

    // Verify each of the 9 required dimensions
    const dimensions = data.dimensions || {};
    const requiredDims = [
      'contact_information',
      'summary_statement',
      'word_choice',
      'measurable_results',
      'formatting',
      'optimal_length',
      'spelling_and_grammar',
      'comprehensiveness',
      'customization',
    ];

    for (const dim of requiredDims) {
      expect(dimensions, `Missing dimension: ${dim}`).toHaveProperty(dim);
      expect(dimensions[dim]).toHaveProperty('score');
      expect(dimensions[dim]).toHaveProperty('passed');
      expect(dimensions[dim]).toHaveProperty('feedback');
    }
  });

  test('Flow 11: Message to the Hiring Team Modal & Note Generation', async ({ page }) => {
    // Fill relevant Job Description
    const targetJD = `
      Senior Frontend Architect:
      We are looking for a Senior Frontend Architect to lead enterprise web applications.
      Key Responsibilities:
      - Architect scalable frontend platforms using TypeScript and Angular
      - Optimize CI/CD pipelines and design systems
    `;
    await page.locator('#jobDesc').fill(targetJD);
    await page.locator('#targetTitle').fill('Senior Frontend Architect');

    // Click Message to the Hiring Team button
    const hiringNoteBtn = page.locator('button[data-testid="generate-hiring-note-btn"]');
    await expect(hiringNoteBtn).toBeVisible();
    await expect(hiringNoteBtn).toBeEnabled();
    await hiringNoteBtn.click();

    // Verify modal appears
    const modal = page.locator('[data-testid="hiring-note-modal"]');
    await expect(modal).toBeVisible({ timeout: 25000 });

    // Verify modal contents: textarea, role tag, copy button
    const noteTextarea = modal.locator('textarea');
    await expect(noteTextarea).toBeVisible();
    const noteContent = await noteTextarea.inputValue();
    expect(noteContent.length).toBeGreaterThan(50);

    // Test Download PDF button presence
    const downloadPdfBtn = modal.locator('[data-testid="download-hiring-note-pdf-btn"]');
    await expect(downloadPdfBtn).toBeVisible();
    await expect(downloadPdfBtn).toContainText('Download PDF');

    // Test Copy button
    const copyBtn = modal.getByRole('button', { name: /Copy Message/ });
    await expect(copyBtn).toBeVisible();
    await copyBtn.click();
    await expect(modal.getByText('✓ Copied to Clipboard!')).toBeVisible();

    // Close modal
    await modal.getByRole('button', { name: 'Close' }).click();
    await expect(modal).not.toBeVisible();
  });

  test('Flow 12: Generation History Modal - Search, Filter, Load & Preview, and Download PDF', async ({ page, request }) => {
    // Seed a known history entry via backend API
    const testCompany = 'Acme Global Robotics';
    const testRole = 'Principal Angular Architect';
    const seedRes = await request.post('http://localhost:8000/api/history', {
      data: {
        company: testCompany,
        role: testRole,
        document_type: 'resume',
        template_id: 'modern',
        match_score: 95,
        hiring_note: 'Dear Hiring Team at Acme Robotics, I am excited to apply...',
        resume: {
          name: 'Vishnu Thankappan',
          title: testRole,
          summary: 'Expert in mission-critical Angular platforms.',
          experience: [
            {
              role: testRole,
              company: testCompany,
              period: '2023 – Present',
              highlights: ['Architected cutting-edge robotics telemetry dashboard in Angular']
            }
          ],
          education: [
            {
              degree: 'Bachelor of Technology',
              institution: 'Model Engineering College',
              period: '2011 – 2015'
            }
          ],
          skills: {
            frontend: ['Angular', 'TypeScript', 'RxJS']
          }
        },
        html: `<!DOCTYPE html><html><head><title>Vishnu Thankappan-${testCompany}</title></head><body><h1>Vishnu Thankappan</h1><p>${testRole}</p></body></html>`
      }
    });
    expect(seedRes.ok()).toBeTruthy();
    const seedJson = await seedRes.json();
    const entryId = seedJson.entry.id;

    // Reload page to ensure signals load seeded history
    await page.reload();
    await expect(page.locator('app-header')).toBeVisible({ timeout: 15000 });

    // Verify history counter badge appears in header
    const historyBtn = page.locator('[data-testid="history-modal-btn"]');
    await expect(historyBtn).toBeVisible();
    await historyBtn.click();

    // Verify history modal opens
    const historyModal = page.locator('app-history-modal app-modal');
    await expect(historyModal).toBeVisible();
    await expect(historyModal.getByText('Generation History & Company Versions')).toBeVisible();

    // Verify the seeded company card appears
    const companyCard = page.locator('[data-testid="history-card"]').filter({ hasText: testCompany });
    await expect(companyCard).toBeVisible();
    await expect(companyCard.locator('[data-testid="history-company-name"]')).toContainText(testCompany);
    await expect(companyCard.locator('[data-testid="history-role-name"]')).toContainText(testRole);
    await expect(companyCard.getByText('95% Match')).toBeVisible();
    await expect(companyCard.getByText('✉️ Cover Letter')).toBeVisible();

    // Test Search Filtering
    const searchInput = page.locator('[data-testid="history-search-input"]');
    await searchInput.fill('NonExistentCompanyXYZ');
    await expect(companyCard).not.toBeVisible();
    await expect(page.getByText('No records match "NonExistentCompanyXYZ"')).toBeVisible();

    // Clear search
    await searchInput.fill('');
    await expect(companyCard).toBeVisible();

    // Test Load & Preview action
    const loadBtn = companyCard.locator('[data-testid="history-load-btn"]');
    await expect(loadBtn).toBeVisible();
    await loadBtn.click();

    // Modal should close automatically on load
    await expect(historyModal).not.toBeVisible();

    // Preview iframe should now reflect loaded resume data
    const previewIframe = page.frameLocator('iframe[title="Resume Live Preview"]');
    await expect(previewIframe.getByText(testRole).first()).toBeVisible({ timeout: 10000 });

    // Clean up seeded history item
    await request.delete(`http://localhost:8000/api/history?id=${entryId}`);
  });
});
