import { Injectable, computed, signal } from '@angular/core';
import {
  AlignmentReport,
  GenerationHistoryItem,
  GeneratorStep,
  JobInput,
  JobSourceInfo,
  LLMConfig,
  PrefilledJobDraft,
  PreflightReport,
  ResumeData,
  ResumeTemplate,
  TemplateConfig,
  ThoughtLog,
  TokenExecutionRecord,
  TokenObservabilitySummary,
} from '../models/resume.models';

@Injectable({
  providedIn: 'root',
})
export class ResumeGeneratorService {
  private readonly API_BASE = (() => {
    if (typeof window !== 'undefined') {
      const injected = (window as any).__RESUME_ARCHITECT_API_BASE__;
      if (injected && typeof injected === 'string') {
        return injected.replace(/\/+$/, '');
      }
      const origin = window.location?.origin || '';
      if (origin.startsWith('http') && !origin.includes(':4200')) {
        return origin.replace(/\/+$/, '');
      }
    }
    return 'http://127.0.0.1:8000';
  })();

  // Reactive State via Signals
  readonly baseResume = signal<ResumeData | null>(null);
  readonly tailoredResume = signal<ResumeData | null>(null);
  readonly activeResume = computed(() => this.tailoredResume() || this.baseResume());
  readonly renderedHtml = signal<string>('');
  readonly streamLogs = signal<ThoughtLog[]>([]);
  readonly activeStreamingText = signal<string>('');
  readonly currentStep = signal<GeneratorStep>('idle');
  readonly auditReport = signal<AlignmentReport | null>(null);
  readonly isStreaming = signal<boolean>(false);
  readonly streamError = signal<string | null>(null);

  readonly availableTemplates = signal<ResumeTemplate[]>([
    { id: 'modern', name: 'Modern Tech', description: 'Clean, accent styling, skill badges', is_default: true },
    { id: 'executive', name: 'Executive Minimalist', description: 'High-contrast classic ATS layout', is_default: false },
    { id: 'compact', name: 'Compact Classic', description: 'Space-efficient engineering layout', is_default: false },
    { id: 'cv_executive', name: 'Executive CV', description: 'Multi-page comprehensive CV with projects & certs', is_default: false },
  ]);
  readonly selectedTemplate = signal<string>('modern');
  readonly documentMode = signal<'resume' | 'cv'>('resume');
  readonly comparisonMode = signal<boolean>(false);
  readonly viewMode = signal<'single' | 'split' | 'git-diff'>('single');
  readonly baseRenderedHtml = signal<string>('');
  readonly isFullscreen = signal<boolean>(false);
  readonly previewZoom = signal<number>(100);

  readonly defaultTemplateConfig: TemplateConfig = {
    template_id: 'modern',
    primary_color: '#0284c7',
    accent_color: '#0284c7',
    text_color: '#1e293b',
    font_family: 'system-ui, -apple-system, sans-serif',
    font_size: '13px',
    line_height: '1.46',
    density: 'normal',
    header_layout: 'left',
    show_tagline: true,
    show_icons: true,
    show_projects: true,
    show_certifications: true,
    show_education: true,
    strict_one_page: false,
    custom_css: '',
  };

  private loadInitialTemplateConfig(): TemplateConfig {
    try {
      const saved = localStorage.getItem('resume_template_config');
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed.font_size && parseFloat(parsed.font_size) <= 11.6) {
          parsed.font_size = '13px';
        }
        if (parsed.line_height && parseFloat(parsed.line_height) <= 1.37) {
          parsed.line_height = '1.46';
        }
        parsed.strict_one_page = false;
        return { ...this.defaultTemplateConfig, ...parsed };
      }
    } catch (_) {}
    return { ...this.defaultTemplateConfig };
  }

  readonly templateConfig = signal<TemplateConfig>(this.loadInitialTemplateConfig());
  readonly showTemplateConfigModal = signal<boolean>(false);

  readonly llmConfig = signal<LLMConfig>({
    provider: 'auto',
    model_name: 'llama3.1:8b',
    base_url: 'http://localhost:11434',
    temperature: 0.2,
  });

  // Navigation & UI Dialog Controls
  readonly activePage = signal<'generator' | 'source-of-truth' | 'observability' | 'job-finder'>(
    typeof window !== 'undefined' && window.location.pathname === '/source-of-truth'
      ? 'source-of-truth'
      : typeof window !== 'undefined' && window.location.pathname === '/observability'
        ? 'observability'
        : typeof window !== 'undefined' && window.location.pathname === '/job-finder'
          ? 'job-finder'
          : 'generator'
  );
  readonly prefilledJobDraft = signal<PrefilledJobDraft | null>(null);
  readonly tokenObservability = signal<TokenObservabilitySummary | null>(null);
  readonly lastExecutionTokens = signal<TokenExecutionRecord | null>(null);
  readonly showBaseResumeModal = signal<boolean>(false);
  readonly showSettingsDrawer = signal<boolean>(false);
  readonly settingsActiveTab = signal<'models' | 'agents' | 'security'>('models');
  readonly showHistoryModal = signal<boolean>(false);
  readonly updateInfo = signal<{
    current_version: string;
    latest_version: string;
    update_available: boolean;
    release_url: string;
    release_name?: string;
    published_at?: string;
    notes_preview?: string;
    download_assets?: Array<{ name: string; url: string; size_mb: number }>;
    status?: string;
    checked_at?: string;
  } | null>(null);
  readonly dismissedUpdateVersion = signal<string | null>(null);
  readonly generationHistory = signal<GenerationHistoryItem[]>([]);
  readonly agentConfig = signal<any | null>(null);
  readonly localModelsInfo = signal<{
    ollama_running: boolean;
    base_url: string;
    installed_models: Array<{ name: string; size_gb: number; parameter_size?: string; family?: string }>;
    recommended_models: Array<{ name: string; label: string; size_hint: string }>;
    error?: string | null;
  } | null>(null);
  readonly securityAudit = signal<{
    overall: string;
    passed_count: number;
    warning_count: number;
    total_checks: number;
    data_dir: string;
    checks: Array<{ id: string; title: string; status: string; details: string }>;
  } | null>(null);

  constructor() {
    if (typeof window !== 'undefined') {
      window.addEventListener('popstate', () => {
        const p = window.location.pathname;
        const next = p === '/source-of-truth'
          ? 'source-of-truth'
          : p === '/observability'
            ? 'observability'
            : p === '/job-finder'
              ? 'job-finder'
              : 'generator';
        this.activePage.set(next);
      });
    }
    this.init();
  }

  navigateToPage(page: 'generator' | 'source-of-truth' | 'observability' | 'job-finder'): void {
    this.activePage.set(page);
    this.showBaseResumeModal.set(false);
    if (typeof window !== 'undefined') {
      const targetPath = page === 'source-of-truth'
        ? '/source-of-truth'
        : page === 'observability'
          ? '/observability'
          : page === 'job-finder'
            ? '/job-finder'
            : '/';
      if (window.location.pathname !== targetPath) {
        window.history.pushState({ page }, '', targetPath);
      }
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }

  sendJobToStudio(draft: PrefilledJobDraft, autoGenerate = true): void {
    this.prefilledJobDraft.set(draft);
    this.navigateToPage('generator');
    if (autoGenerate && draft.job_description && this.baseResume()) {
      this.startGeneration({
        job_description: draft.job_description,
        linkedin_url: draft.linkedin_url,
        target_title: draft.target_title || undefined,
        document_type: this.documentMode(),
        strict_one_page: false,
      });
    }
  }

  async init() {
    await this.loadAgentConfig();
    await this.loadBaseResume();
    await this.loadTemplates();
    await this.loadTemplateConfig();
    await this.loadHistory();
    await this.loadTokenObservability();
    this.checkForUpdates(false);
  }

  async checkForUpdates(force = false): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/updates/check${force ? '?force=1' : ''}`);
      if (res.ok) {
        const data = await res.json();
        this.updateInfo.set(data);
      }
    } catch {
      // ignore offline update check errors
    }
  }

  async loadAgentConfig(): Promise<any | null> {
    try {
      const res = await fetch(`${this.API_BASE}/api/agents/config`);
      if (res.ok) {
        const data = await res.json();
        if (data?.config) {
          this.agentConfig.set(data.config);
          this.llmConfig.update((curr) => ({
            ...curr,
            provider: data.config.default_provider || curr.provider,
            model_name: data.config.default_model || curr.model_name,
            base_url: data.config.ollama_base_url || curr.base_url,
            temperature:
              typeof data.config.temperature === 'number' ? data.config.temperature : curr.temperature,
          }));
          return data.config;
        }
      }
    } catch {
      // ignore offline boot
    }
    return null;
  }

  async saveAgentConfig(payload: Record<string, any>): Promise<any> {
    const res = await fetch(`${this.API_BASE}/api/agents/config`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok || !data?.success) {
      throw new Error(data?.error || 'Failed to save agent configuration.');
    }
    this.agentConfig.set(data.config);
    this.llmConfig.update((curr) => ({
      ...curr,
      provider: data.config.default_provider || curr.provider,
      model_name: data.config.default_model || curr.model_name,
      base_url: data.config.ollama_base_url || curr.base_url,
      temperature:
        typeof data.config.temperature === 'number' ? data.config.temperature : curr.temperature,
    }));
    return data.config;
  }

  async loadLocalModels(baseUrl?: string): Promise<void> {
    const qs = baseUrl ? `?base_url=${encodeURIComponent(baseUrl)}` : '';
    const res = await fetch(`${this.API_BASE}/api/models/local${qs}`);
    if (res.ok) {
      const data = await res.json();
      this.localModelsInfo.set(data);
    }
  }

  async pullLocalModel(modelName: string, baseUrl?: string): Promise<{ success: boolean; error?: string; message?: string }> {
    const res = await fetch(`${this.API_BASE}/api/models/pull`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model: modelName, base_url: baseUrl }),
    });
    const data = await res.json();
    if (data?.success) {
      await this.loadLocalModels(baseUrl);
    }
    return data;
  }

  async loadSecurityAudit(): Promise<void> {
    const res = await fetch(`${this.API_BASE}/api/security/audit`);
    if (res.ok) {
      const data = await res.json();
      this.securityAudit.set(data);
    }
  }

  async loadTokenObservability(): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/observability/tokens`);
      if (res.ok) {
        const summary: TokenObservabilitySummary = await res.json();
        this.tokenObservability.set(summary);
        if (summary.last_execution) {
          this.lastExecutionTokens.set(summary.last_execution);
        }
      }
    } catch {
      // ignore initial offline state
    }
  }

  async clearTokenObservability(): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/observability/tokens`, { method: 'DELETE' });
      if (res.ok) {
        const summary: TokenObservabilitySummary = await res.json();
        this.tokenObservability.set(summary);
        this.lastExecutionTokens.set(null);
      }
    } catch {
      // ignore
    }
  }

  private recordClientTokenUsage(usage?: TokenExecutionRecord): void {
    if (!usage) return;
    this.lastExecutionTokens.set(usage);
    this.loadTokenObservability();
  }

  async loadBaseResume(): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/resume/base`);
      if (res.ok) {
        const data: ResumeData = await res.json();
        this.baseResume.set(data);
        await this.renderBaseResume();
        if (!this.tailoredResume()) {
          await this.renderResume(data, this.selectedTemplate(), false);
        }
      }
    } catch (err) {
      console.warn('Could not connect to backend API, using initial sample.', err);
    }
  }

  async saveBaseResume(updated: ResumeData): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/resume/base`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(updated),
      });
      if (res.ok) {
        const saved: ResumeData = await res.json();
        this.baseResume.set(saved);
        if (!this.tailoredResume()) {
          await this.renderResume(saved, this.selectedTemplate(), false);
        }
      }
    } catch (err) {
      console.error('Failed to save base resume:', err);
    }
  }

  async resetBaseResume(): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/resume/reset`, { method: 'POST' });
      if (res.ok) {
        const data: ResumeData = await res.json();
        this.baseResume.set(data);
        this.tailoredResume.set(null);
        await this.renderResume(data, this.selectedTemplate(), false);
      }
    } catch (err) {
      console.error('Failed to reset base resume:', err);
    }
  }

  async uploadResumeFile(
    file: File,
    autoSave: boolean = false
  ): Promise<{ success: boolean; resume?: ResumeData; metadata?: any; error?: string }> {
    try {
      const base64Content = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result as string);
        reader.onerror = (err) => reject(err);
        reader.readAsDataURL(file);
      });

      const payload = {
        filename: file.name,
        file_data: base64Content,
        save: autoSave,
        llm_config: this.llmConfig(),
      };

      const res = await fetch(`${this.API_BASE}/api/resume/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });


      const data = await res.json();
      if (res.ok && data.success) {
        if (autoSave && data.resume) {
          this.baseResume.set(data.resume);
          if (!this.tailoredResume()) {
            await this.renderResume(data.resume, this.selectedTemplate(), false);
          }
        }
        return {
          success: true,
          resume: data.resume,
          metadata: data.metadata,
        };
      } else {
        return {
          success: false,
          error: data.error || 'Failed to extract resume content.',
        };
      }
    } catch (err: any) {
      console.error('Resume upload error:', err);
      return {
        success: false,
        error: err.message || 'Network error uploading resume file.',
      };
    }
  }

  async loadTemplates(): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/templates`);
      if (res.ok) {
        const data: ResumeTemplate[] = await res.json();
        this.availableTemplates.set(data);
      }
    } catch (err) {
      console.warn('Failed to load templates from server:', err);
    }
  }

  async loadTemplateConfig(): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/template/config`);
      if (res.ok) {
        const data: TemplateConfig = await res.json();
        const normalized: TemplateConfig = {
          ...data,
          font_size: data.font_size && parseFloat(data.font_size) <= 11.6 ? '13px' : data.font_size,
          line_height: data.line_height && parseFloat(data.line_height) <= 1.37 ? '1.46' : data.line_height,
          strict_one_page: false,
        };
        this.templateConfig.set(normalized);
        localStorage.setItem('resume_template_config', JSON.stringify(normalized));
      }
    } catch (err) {
      console.warn('Could not fetch template config from server, using local defaults:', err);
    }
  }

  async saveTemplateConfig(cfg: TemplateConfig): Promise<void> {
    this.templateConfig.set(cfg);
    if (cfg.template_id) {
      this.selectedTemplate.set(cfg.template_id);
    }
    localStorage.setItem('resume_template_config', JSON.stringify(cfg));
    try {
      await fetch(`${this.API_BASE}/api/template/config`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cfg),
      });
    } catch (err) {
      console.warn('Failed to sync template config to server:', err);
    }
    const active = this.activeResume();
    if (active) {
      await this.renderResume(active, cfg.template_id || this.selectedTemplate(), this.comparisonMode());
    }
    await this.renderBaseResume();
  }

  async renderPreviewWithConfig(resume: ResumeData, templateId: string, cfg: TemplateConfig): Promise<string> {
    try {
      const res = await fetch(`${this.API_BASE}/api/render`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          resume,
          template_id: templateId,
          highlight_diff: false,
          base_resume: this.baseResume(),
          template_config: cfg,
        }),
      });
      if (res.ok) {
        return await res.text();
      }
    } catch (err) {
      console.error('Failed to render preview with config:', err);
    }
    return '';
  }

  async renderResume(resume: ResumeData, templateId: string, highlightDiff: boolean): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/render`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          resume,
          template_id: templateId,
          highlight_diff: highlightDiff,
          base_resume: this.baseResume(),
          template_config: this.templateConfig(),
        }),
      });
      if (res.ok) {
        const html = await res.text();
        this.renderedHtml.set(html);
      }
    } catch (err) {
      console.error('Failed to render resume template:', err);
    }
  }

  async renderBaseResume(): Promise<string> {
    const base = this.baseResume();
    if (!base) return '';
    try {
      const res = await fetch(`${this.API_BASE}/api/render`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          resume: base,
          template_id: this.selectedTemplate(),
          highlight_diff: false,
          base_resume: null,
          template_config: this.templateConfig(),
        }),
      });
      if (res.ok) {
        const html = await res.text();
        this.baseRenderedHtml.set(html);
        return html;
      }
    } catch (err) {
      console.error('Failed to render base resume:', err);
    }
    return '';
  }

  async setViewMode(mode: 'single' | 'split' | 'git-diff'): Promise<void> {
    this.viewMode.set(mode);
    if (mode === 'split') {
      await this.renderBaseResume();
      this.comparisonMode.set(true);
      const tailored = this.tailoredResume();
      if (tailored) {
        await this.renderResume(tailored, this.selectedTemplate(), true);
      }
    }
  }

  zoomIn(): void {
    this.previewZoom.update((z) => Math.min(140, z + 10));
  }

  zoomOut(): void {
    this.previewZoom.update((z) => Math.max(65, z - 10));
  }

  resetZoom(): void {
    this.previewZoom.set(100);
  }

  toggleFullscreen(): void {
    this.isFullscreen.update((f) => !f);
  }

  async selectTemplate(templateId: string): Promise<void> {
    this.selectedTemplate.set(templateId);
    const cfg = { ...this.templateConfig(), template_id: templateId };
    this.templateConfig.set(cfg);
    if (this.viewMode() === 'split') {
      await this.renderBaseResume();
    }
    const active = this.activeResume();
    if (active) {
      await this.renderResume(active, templateId, this.comparisonMode());
    }
  }

  async setDocumentMode(mode: 'resume' | 'cv'): Promise<void> {
    this.documentMode.set(mode);
    if (mode === 'cv' && this.selectedTemplate() === 'modern') {
      this.selectedTemplate.set('cv_executive');
    } else if (mode === 'resume' && this.selectedTemplate() === 'cv_executive') {
      this.selectedTemplate.set('modern');
    }
    if (this.viewMode() === 'split') {
      await this.renderBaseResume();
    }
    const active = this.activeResume();
    if (active) {
      await this.renderResume(active, this.selectedTemplate(), this.comparisonMode());
    }
  }

  async toggleComparisonMode(): Promise<void> {
    const newMode = !this.comparisonMode();
    this.comparisonMode.set(newMode);
    const active = this.activeResume();
    if (active) {
      await this.renderResume(active, this.selectedTemplate(), newMode);
    }
  }

  async extractFromLinkedIn(url: string): Promise<any> {
    try {
      const res = await fetch(`${this.API_BASE}/api/extract/linkedin`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url }),
      });
      return await res.json();
    } catch (err: any) {
      return { success: false, error: err.message || 'Network connection failed' };
    }
  }

  /**
   * Fast preflight evaluation to detect role/competency mismatch before generation begins.
   */
  async checkPreflight(jobInput: JobInput): Promise<PreflightReport | null> {
    try {
      const enrichedInput: JobInput = {
        ...jobInput,
        document_type: jobInput.document_type || this.documentMode(),
      };
      const res = await fetch(`${this.API_BASE}/api/generate/preflight`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_input: enrichedInput,
          base_resume: this.baseResume(),
        }),
      });
      if (res.ok) {
        return await res.json();
      }
    } catch (err) {
      console.warn('Preflight check failed, proceeding to direct generation:', err);
    }
    return null;
  }

  /**
   * Generates a concise, high-impact 'Message to the Hiring Team' tailored to the job description
   * explaining why the candidate is interested in working there (fits LinkedIn Easy Apply / Greenhouse).
   */
  async rephraseBullet(
    text: string,
    role?: string,
    company?: string
  ): Promise<{ success: boolean; rephrased: string; provider?: string; error?: string }> {
    const res = await fetch(`${this.API_BASE}/api/resume/rephrase-bullet`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text,
        role: role || '',
        company: company || '',
        llm_config: this.llmConfig(),
      }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.error || `Failed to rephrase bullet (status ${res.status})`);
    }

    const data = await res.json();
    this.recordClientTokenUsage(data?.token_usage);
    return data;
  }

  async generateSkillComponents(params: {
    skill: string;
    role?: string;
    company?: string;
    existing_highlights?: string[];
    existing_technologies?: string[];
    confirm_spelling?: boolean;
    check_only?: boolean;
    use_browser_research?: boolean;
    force_browser_research?: boolean;
  }): Promise<{
    success: boolean;
    needs_confirmation?: boolean;
    possible_typo?: boolean;
    entered_skill?: string;
    suggested_skill?: string;
    typo_message?: string;
    skill?: string;
    technical_components?: string[];
    web_hints?: string[];
    achievement_task?: string;
    suggested_category?: string;
    provider?: string;
    research_engine?: string;
    research_sources?: { title: string; url: string; snippet: string }[];
    error?: string;
  }> {
    const res = await fetch(`${this.API_BASE}/api/resume/skill-components`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...params,
        llm_config: this.llmConfig(),
      }),
    });
    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.error || `Failed to generate skill components (status ${res.status})`);
    }
    const data = await res.json();
    this.recordClientTokenUsage(data?.token_usage);
    return data;
  }

  async researchWithBrowser(params: {
    query: string;
    mode?: 'skill' | 'job' | 'company' | 'url';
    role?: string;
    company?: string;
    url?: string;
  }): Promise<{
    success: boolean;
    query?: string;
    engine_used?: string;
    sources?: { title: string; url: string; snippet: string }[];
    summary?: string;
    technical_hints?: string[];
    error?: string;
  }> {
    const res = await fetch(`${this.API_BASE}/api/research/browser`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    });
    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.error || `Browser research failed (status ${res.status})`);
    }
    const data = await res.json();
    this.loadTokenObservability();
    return data;
  }

  async formatCompanySection(params: {
    role?: string;
    company?: string;
    period?: string;
    location?: string;
    scope?: string;
    highlights: string[];
    technologies?: string[];
    skill_descriptions?: Record<string, string>;
  }): Promise<{
    success: boolean;
    provider?: string;
    original?: { scope: string; highlights: string[]; technologies: string[] };
    formatted?: { scope: string; highlights: string[]; technologies: string[] };
    diff_items?: { before: string; after: string; status: string }[];
    added_technologies?: string[];
    changes_summary?: string;
    error?: string;
  }> {
    const res = await fetch(`${this.API_BASE}/api/resume/format-company`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...params,
        llm_config: this.llmConfig(),
      }),
    });
    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.error || `Failed to format company section (status ${res.status})`);
    }
    const data = await res.json();
    this.recordClientTokenUsage(data?.token_usage);
    return data;
  }

  async generateHiringNote(jobInput: JobInput): Promise<{
    success: boolean;
    note: string;
    target_company: string;
    target_role: string;
    word_count: number;
    char_count: number;
  }> {
    const payload = {
      job_input: {
        ...jobInput,
        document_type: jobInput.document_type || this.documentMode(),
      },
      base_resume: this.baseResume(),
      llm_config: this.llmConfig(),
    };

    const res = await fetch(`${this.API_BASE}/api/generate/hiring-note`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      throw new Error(`Failed to generate message to hiring team (status ${res.status})`);
    }

    const data = await res.json();
    this.recordClientTokenUsage(data?.token_usage);
    return data;
  }

  // ── Pluggable Job Discovery & Quick-Apply Automation APIs ──
  async listJobSources(): Promise<JobSourceInfo[]> {
    const res = await fetch(`${this.API_BASE}/api/jobs/sources`);
    if (!res.ok) return [];
    const data = await res.json();
    return data.sources || [];
  }

  async registerJobSource(payload: {
    display_name: string;
    base_url: string;
    search_url_template?: string;
    requires_auth?: boolean;
    supports_easy_apply?: boolean;
    description?: string;
  }): Promise<{ success: boolean; source?: JobSourceInfo; error?: string }> {
    const res = await fetch(`${this.API_BASE}/api/jobs/sources`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return await res.json();
  }

  async deleteJobSource(sourceId: string): Promise<void> {
    await fetch(`${this.API_BASE}/api/jobs/sources?id=${encodeURIComponent(sourceId)}`, { method: 'DELETE' });
  }

  async saveJobCredentials(payload: {
    source_id: string;
    username: string;
    password: string;
    consent_to_save: boolean;
  }): Promise<any> {
    const res = await fetch(`${this.API_BASE}/api/jobs/credentials`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || 'Failed to save credentials.');
    }
    return data;
  }

  async deleteJobCredentials(sourceId: string): Promise<void> {
    await fetch(`${this.API_BASE}/api/jobs/credentials?source_id=${encodeURIComponent(sourceId)}`, {
      method: 'DELETE',
    });
  }

  async searchDiscoveredJobs(payload: {
    requirements: Record<string, any>;
    source_ids: string[];
    credentials?: { source_id: string; username: string; password: string; save_credentials: boolean };
  }): Promise<any> {
    const res = await fetch(`${this.API_BASE}/api/jobs/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...payload,
        base_resume: this.baseResume(),
        llm_config: this.llmConfig(),
      }),
    });
    const data = await res.json();
    this.loadTokenObservability();
    return data;
  }

  async extractFullJob(payload: {
    url: string;
    source_id?: string;
    title?: string;
    company?: string;
    location?: string;
    existing_description?: string;
    credentials?: { source_id: string; username: string; password: string; save_credentials: boolean };
  }): Promise<any> {
    const res = await fetch(`${this.API_BASE}/api/jobs/extract`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...payload,
        llm_config: this.llmConfig(),
      }),
    });
    const data = await res.json();
    this.loadTokenObservability();
    return data;
  }

  /**
   * Starts Server-Sent Events (SSE) streaming pipeline.
   * Decodes streaming chunks in real-time, feeding signals reactively.
   */
  async startGeneration(jobInput: JobInput): Promise<void> {
    this.isStreaming.set(true);
    this.streamError.set(null);
    this.streamLogs.set([]);
    this.activeStreamingText.set('');
    this.currentStep.set('analysis');

    const enrichedInput: JobInput = {
      ...jobInput,
      document_type: jobInput.document_type || this.documentMode(),
    };

    if (this.documentMode() === 'cv' && this.selectedTemplate() === 'modern') {
      this.selectedTemplate.set('cv_executive');
    }

    const strictOnePage = Boolean(enrichedInput.strict_one_page && (enrichedInput.document_type || 'resume') !== 'cv');
    const currentCfg = { ...this.templateConfig(), strict_one_page: strictOnePage };
    this.templateConfig.set(currentCfg);

    const payload = {
      job_input: enrichedInput,
      llm_config: this.llmConfig(),
      base_resume: this.baseResume(),
      template_id: this.selectedTemplate(),
      template_config: currentCfg,
    };


    try {
      const response = await fetch(`${this.API_BASE}/api/generate/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok || !response.body) {
        throw new Error(`Server returned status ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n\n');
        buffer = lines.pop() || '';

        for (const block of lines) {
          if (!block.trim()) continue;

          let eventType = 'message';
          let dataStr = '';

          for (const line of block.split('\n')) {
            if (line.startsWith('event: ')) {
              eventType = line.slice(7).trim();
            } else if (line.startsWith('data: ')) {
              dataStr = line.slice(6).trim();
            }
          }

          if (!dataStr) continue;

          try {
            const data = JSON.parse(dataStr);
            this.handleStreamEvent(eventType, data);
          } catch (e) {
            console.warn('Failed to parse SSE JSON payload:', dataStr);
          }
        }
      }

      this.currentStep.set('done');
    } catch (err: any) {
      console.error('Streaming error:', err);
      this.streamError.set(err.message || 'Failed to complete generation stream.');
    } finally {
      this.isStreaming.set(false);
    }
  }

  private handleStreamEvent(type: string, data: any): void {
    if (type === 'step') {
      this.currentStep.set(data.step as GeneratorStep);
    } else if (type === 'thought_stream' || type === 'token') {
      const chunk = data.content || '';
      // Ignore bare dot characters from any legacy stream tasks
      if (chunk.trim() === '.' && (this.activeStreamingText().endsWith('.') || !this.activeStreamingText().trim())) {
        return;
      }
      this.activeStreamingText.update((text) => text + chunk);
    } else if (type === 'thought') {
      // If there was active streaming text accumulated, commit it to logs
      const currentStream = this.activeStreamingText().trim();
      if (currentStream) {
        this.streamLogs.update((logs) => [
          ...logs,
          {
            step: 'synthesis',
            content: currentStream,
            timestamp: new Date().toLocaleTimeString(),
          },
        ]);
        this.activeStreamingText.set('');
      }

      this.streamLogs.update((logs) => [
        ...logs,
        {
          step: data.step,
          content: data.content,
          timestamp: data.timestamp || new Date().toLocaleTimeString(),
        },
      ]);
    } else if (type === 'audit') {
      this.auditReport.set(data.data || data);
    } else if (type === 'token_usage') {
      this.recordClientTokenUsage(data.data || data);
    } else if (type === 'complete') {
      if (data.token_usage) {
        this.recordClientTokenUsage(data.token_usage);
      } else {
        this.loadTokenObservability();
      }
      if (data.content_safety) {
        const s = data.content_safety;
        const safetyStatus = s.passed
          ? `Clean (${s.screener})`
          : `${String(s.action || 'sanitized').toUpperCase()} (${(s.categories || []).join(', ') || 'policy'}) via ${s.screener}`;
        this.streamLogs.update((logs) => [
          ...logs,
          {
            step: 'screening',
            content: `🛡️ Profanity & Explicit Content Screening Agent: ${safetyStatus}`,
            timestamp: data.timestamp || new Date().toLocaleTimeString(),
          },
        ]);
      }
      const currentStream = this.activeStreamingText().trim();
      if (currentStream) {
        this.streamLogs.update((logs) => [
          ...logs,
          {
            step: 'synthesis',
            content: currentStream,
            timestamp: new Date().toLocaleTimeString(),
          },
        ]);
        this.activeStreamingText.set('');
      }
      if (data.resume) {
        this.tailoredResume.set(data.resume);
      }
      if (data.html) {
        this.renderedHtml.set(data.html);
      }
      if (data.audit) {
        this.auditReport.set(data.audit);
      }

      // Auto-save generation into History
      const tailored = data.resume || this.tailoredResume();
      if (tailored) {
        const company = tailored.target_company || 'Company';
        const role = tailored.target_role || 'Target Role';
        const score = data.audit?.match_score || this.auditReport()?.match_score;
        this.saveHistoryItem({
          company,
          role,
          document_type: this.documentMode(),
          template_id: this.selectedTemplate(),
          match_score: score,
          resume: tailored,
          html: data.html || this.renderedHtml(),
        }).catch((err) => console.warn('Could not auto-save generation history:', err));
      }
    } else if (type === 'error') {
      this.streamError.set(data.error || 'Generation error occurred.');
    }
  }

  // Export & Download Actions
  downloadPdf(): void {
    const html = this.renderedHtml();
    if (!html) return;

    const sanitize = (s: string) => s.replace(/[/\\?%*:|"<>]/g, '').trim();
    const resume = this.activeResume();
    const name = sanitize(resume?.name || 'Resume');
    const company = sanitize(resume?.target_company || '');
    const pdfTitle = company ? `${name}-${company}` : `${name}-Resume`;

    // Create an isolated hidden iframe loaded exclusively with the resume HTML
    // This ensures only the resume document is converted to PDF without web application UI bleed
    const printFrame = document.createElement('iframe');
    printFrame.style.position = 'fixed';
    printFrame.style.right = '0';
    printFrame.style.bottom = '0';
    printFrame.style.width = '0';
    printFrame.style.height = '0';
    printFrame.style.border = '0';
    printFrame.setAttribute('aria-hidden', 'true');
    document.body.appendChild(printFrame);

    const frameDoc = printFrame.contentWindow?.document;
    if (frameDoc) {
      frameDoc.open();
      frameDoc.write(html);
      frameDoc.close();

      // Ensure the frame document title reflects {name}-{company} for browser PDF save dialog
      if (printFrame.contentWindow) {
        printFrame.contentWindow.document.title = pdfTitle;
      }

      // Temporarily set the top-level document title to ensure browsers that derive PDF filename
      // from window.top (e.g. some Chromium builds) also default to {name}-{company}
      const previousDocTitle = document.title;
      document.title = pdfTitle;

      setTimeout(() => {
        try {
          if (printFrame.contentWindow) {
            printFrame.contentWindow.document.title = pdfTitle;
            printFrame.contentWindow.focus();
            printFrame.contentWindow.print();
          }
        } catch (err) {
          console.error('Failed to invoke print on isolated iframe:', err);
        } finally {
          setTimeout(() => {
            document.title = previousDocTitle;
            if (document.body.contains(printFrame)) {
              document.body.removeChild(printFrame);
            }
          }, 2000);
        }
      }, 300);
    }
  }

  downloadHtml(): void {
    const html = this.renderedHtml();
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const sanitize = (s: string) => s.replace(/[/\\?%*:|"<>]/g, '').trim();
    const resume = this.activeResume();
    const name = sanitize(resume?.name || 'Profile');
    const company = sanitize(resume?.target_company || '');
    const docSuffix = this.documentMode() === 'cv' ? 'Custom_CV' : 'Tailored_Resume';
    a.download = company ? `${name}-${company}.html` : `${name}_${docSuffix}.html`;
    a.click();
    URL.revokeObjectURL(url);
  }

  downloadJson(): void {
    const resume = this.activeResume();
    if (!resume) return;
    const jsonStr = JSON.stringify(resume, null, 2);
    const blob = new Blob([jsonStr], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const sanitize = (s: string) => s.replace(/[/\\?%*:|"<>]/g, '').trim();
    const name = sanitize(resume.name || 'Profile');
    const company = sanitize(resume.target_company || '');
    const docSuffix = this.documentMode() === 'cv' ? 'Custom_CV' : 'Tailored_Resume';
    a.download = company ? `${name}-${company}.json` : `${name}_${docSuffix}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  downloadHiringNotePdf(noteText: string, targetCompany?: string, targetRole?: string): void {
    if (!noteText) return;
    const resume = this.activeResume();
    const sanitize = (s: string) => s.replace(/[/\\?%*:|"<>]/g, '').trim();
    const name = sanitize(resume?.name || 'Candidate');
    const company = sanitize(targetCompany || resume?.target_company || '');
    const role = sanitize(targetRole || resume?.target_role || 'Target Role');
    const pdfTitle = company ? `${name}-${company}` : `${name}-Cover_Letter`;

    const todayStr = new Date().toLocaleDateString('en-US', {
      month: 'long',
      day: 'numeric',
      year: 'numeric',
    });

    const candidateName = resume?.name || 'Candidate';
    const candidateTitle = resume?.title || 'Senior Software Engineer';

    // Parse note text into clean structural blocks
    const rawBlocks = noteText
      .split(/\n\s*\n/)
      .map((b) => b.trim())
      .filter((b) => b.length > 0);

    let closingSalutation = 'Sincerely';
    const bodyParagraphs: string[] = [];

    const closingWordRegex = /^(?:best regards|warm regards|kind regards|sincerely|respectfully|with appreciation|yours truly|yours sincerely|regards|thank you)[,\.]?$/i;

    for (let i = 0; i < rawBlocks.length; i++) {
      const block = rawBlocks[i];
      const lines = block
        .split('\n')
        .map((l) => l.trim())
        .filter((l) => l.length > 0);
      if (lines.length === 0) continue;

      // Detect closing salutations (usually in the last 1 or 2 blocks)
      if (i >= rawBlocks.length - 2) {
        const closingIdx = lines.findIndex((l) => {
          const clean = l.replace(/[,\.]*$/, '').trim();
          return closingWordRegex.test(clean);
        });

        if (closingIdx >= 0) {
          const matchClosing = lines[closingIdx].match(
            /^(best regards|warm regards|kind regards|sincerely|respectfully|with appreciation|yours truly|yours sincerely|regards|thank you)[,\.]?/i
          );
          if (matchClosing) {
            closingSalutation =
              matchClosing[1].charAt(0).toUpperCase() + matchClosing[1].slice(1).toLowerCase();
          }

          // If there were preceding sentences before the closing in this block, keep them as body paragraph
          if (closingIdx > 0) {
            const precedingText = lines.slice(0, closingIdx).join(' ');
            if (precedingText) {
              bodyParagraphs.push(`<p class="body-p">${precedingText}</p>`);
            }
          }
          // The rest of this block is the sign-off; do not add as a body paragraph
          continue;
        }

        // Check if block consists solely of candidate's name or contact info lines (trailing signature dump)
        const isOnlyContactsOrName = lines.every(
          (l) =>
            l.toLowerCase().includes(candidateName.toLowerCase()) ||
            l.includes('@') ||
            l.includes('linkedin.com') ||
            l.includes('http') ||
            l.includes('|') ||
            l.includes('•') ||
            l.length < 40
        );
        if (isOnlyContactsOrName && i === rawBlocks.length - 1 && bodyParagraphs.length > 0) {
          continue;
        }
      }

      // Check for opening salutation (e.g., "Hi Capgemini Engineering Hiring Team,", "Dear Hiring Manager,")
      const isGreeting =
        /^((?:hi|hello|dear|to the hiring)\b)/i.test(lines[0]) && lines.length === 1;
      if (isGreeting) {
        bodyParagraphs.push(`<p class="salutation">${lines[0]}</p>`);
      } else {
        const cleanParagraph = lines.join(' ');
        bodyParagraphs.push(`<p class="body-p">${cleanParagraph}</p>`);
      }
    }

    const contactItems: string[] = [];
    if (resume?.email) contactItems.push(`✉ ${resume.email}`);
    if (resume?.phone) contactItems.push(`📞 ${resume.phone}`);
    if (resume?.linkedin) contactItems.push(`🔗 ${resume.linkedin.replace(/^https?:\/\//, '')}`);
    if (resume?.portfolio) contactItems.push(`🌐 ${resume.portfolio.replace(/^https?:\/\//, '')}`);
    if (resume?.location) contactItems.push(`📍 ${resume.location}`);
    const contactBarHtml = contactItems.join(' &nbsp;•&nbsp; ');

    const html = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>${pdfTitle}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Merriweather:ital,wght@0,300;0,400;0,700;1,300&display=swap" rel="stylesheet">
<style>
  @page {
    size: A4;
    margin: 14mm 18mm 16mm 18mm;
  }
  *, *::before, *::after { box-sizing: border-box; }
  body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    color: #1e293b;
    background: transparent;
    margin: 0;
    padding: 0;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
  .paper {
    max-width: 800px;
    margin: 0 auto;
    background: #ffffff;
    padding: 36px 48px;
    box-shadow: 0 4px 20px rgba(0,0,0,0.06);
    border-radius: 8px;
    border: 1px solid #e2e8f0;
  }
  .header {
    border-bottom: 2px solid #0284c7;
    padding-bottom: 12px;
    margin-bottom: 20px;
  }
  .candidate-name {
    font-size: 19pt;
    font-weight: 800;
    color: #0f172a;
    letter-spacing: 0.3px;
    margin: 0 0 3px 0;
    text-transform: uppercase;
  }
  .candidate-title {
    font-size: 10.5pt;
    font-weight: 600;
    color: #0284c7;
    margin: 0 0 6px 0;
  }
  .contacts {
    font-size: 8.8pt;
    color: #64748b;
    line-height: 1.4;
  }
  .meta-section {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 18px;
    font-size: 9.5pt;
    color: #475569;
  }
  .addressee {
    line-height: 1.45;
  }
  .addressee strong {
    color: #0f172a;
    font-size: 10pt;
  }
  .date {
    font-weight: 500;
    color: #64748b;
  }
  .subject-line {
    background: #f8fafc;
    border-left: 3px solid #0284c7;
    padding: 7px 12px;
    font-size: 9.5pt;
    font-weight: 700;
    color: #0f172a;
    margin-bottom: 18px;
  }
  .letter-body {
    font-size: 10pt;
    line-height: 1.62;
    color: #1e293b;
    margin-bottom: 20px;
  }
  .letter-body .salutation {
    margin: 0 0 12px 0;
    font-weight: 600;
    color: #0f172a;
    text-align: left !important;
  }
  .letter-body .body-p {
    margin: 0 0 12px 0;
    text-align: justify;
    text-justify: inter-word;
    hyphens: auto;
  }
  .sign-off {
    font-size: 10pt;
    line-height: 1.5;
    color: #1e293b;
    text-align: left !important;
    margin-top: 20px;
  }
  .sign-off .closing {
    margin-bottom: 22px;
    color: #1e293b;
  }
  .sign-off .name {
    font-weight: 700;
    font-size: 11pt;
    color: #0f172a;
    margin-bottom: 2px;
  }
  .sign-off .title {
    font-size: 9.2pt;
    font-weight: 500;
    color: #64748b;
  }
  .letter-footer {
    margin-top: 28px;
    padding-top: 8px;
    border-top: 1px solid #e2e8f0;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 8pt;
    color: #94a3b8;
  }
  @media print {
    body { background: #fff !important; }
    .paper {
      box-shadow: none !important;
      border: none !important;
      padding: 0 !important;
      max-width: 100% !important;
    }
  }
</style>
</head>
<body>
<div class="paper">
  <div class="header">
    <div class="candidate-name">${candidateName}</div>
    <div class="candidate-title">${candidateTitle}</div>
    <div class="contacts">${contactBarHtml}</div>
  </div>

  <div class="meta-section">
    <div class="addressee">
      <strong>The Hiring Team</strong><br>
      ${company ? company + '<br>' : ''}
      Regarding: Application for ${role}
    </div>
    <div class="date">${todayStr}</div>
  </div>

  <div class="subject-line">
    RE: Application for ${role}${company ? ' at ' + company : ''}
  </div>

  <div class="letter-body">
    ${bodyParagraphs.join('\n')}
  </div>

  <div class="sign-off">
    <div class="closing">${closingSalutation},</div>
    <div class="name">${candidateName}</div>
    <div class="title">${candidateTitle}</div>
  </div>

  <div class="letter-footer">
    <span>Application for ${role}${company ? ' &bull; ' + company : ''}</span>
    <span>${todayStr}</span>
  </div>
</div>
</body>
</html>`;

    const printFrame = document.createElement('iframe');
    printFrame.style.position = 'fixed';
    printFrame.style.right = '0';
    printFrame.style.bottom = '0';
    printFrame.style.width = '0';
    printFrame.style.height = '0';
    printFrame.style.border = '0';
    printFrame.setAttribute('aria-hidden', 'true');
    document.body.appendChild(printFrame);

    const frameDoc = printFrame.contentWindow?.document;
    if (frameDoc) {
      frameDoc.open();
      frameDoc.write(html);
      frameDoc.close();

      if (printFrame.contentWindow) {
        printFrame.contentWindow.document.title = pdfTitle;
      }

      const previousDocTitle = document.title;
      document.title = pdfTitle;

      setTimeout(() => {
        try {
          if (printFrame.contentWindow) {
            printFrame.contentWindow.document.title = pdfTitle;
            printFrame.contentWindow.focus();
            printFrame.contentWindow.print();
          }
        } catch (err) {
          console.error('Failed to print hiring note iframe:', err);
        } finally {
          setTimeout(() => {
            document.title = previousDocTitle;
            if (document.body.contains(printFrame)) {
              document.body.removeChild(printFrame);
            }
          }, 2000);
        }
      }, 300);
    }
  }

  // ==========================================
  // Generation History Management
  // ==========================================

  async loadHistory(): Promise<void> {
    try {
      const res = await fetch(`${this.API_BASE}/api/history`);
      if (res.ok) {
        const data = await res.json();
        const items: GenerationHistoryItem[] = data.history || [];
        this.generationHistory.set(items);
        try {
          localStorage.setItem('resume_generator_history', JSON.stringify(items));
        } catch (_) {}
        return;
      }
    } catch (err) {
      console.warn('Could not load history from API, falling back to local cache.', err);
    }

    // Local fallback
    try {
      const cached = localStorage.getItem('resume_generator_history');
      if (cached) {
        this.generationHistory.set(JSON.parse(cached));
      }
    } catch (_) {}
  }

  async saveHistoryItem(entry: Partial<GenerationHistoryItem>): Promise<GenerationHistoryItem | null> {
    if (!entry.company) {
      entry.company = entry.resume?.target_company || 'Company';
    }
    if (!entry.role) {
      entry.role = entry.resume?.target_role || 'Target Role';
    }
    if (!entry.document_type) {
      entry.document_type = this.documentMode();
    }
    if (!entry.template_id) {
      entry.template_id = this.selectedTemplate();
    }

    let savedItem: GenerationHistoryItem | null = null;
    try {
      const res = await fetch(`${this.API_BASE}/api/history`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(entry),
      });
      if (res.ok) {
        const data = await res.json();
        savedItem = data.entry;
      }
    } catch (err) {
      console.warn('Could not save history to API, saving locally.', err);
    }

    if (!savedItem) {
      const now = new Date();
      savedItem = {
        id: entry.id || `hist_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
        timestamp: entry.timestamp || now.toISOString(),
        created_at_label: entry.created_at_label || now.toLocaleDateString('en-US', {
          month: 'short',
          day: 'numeric',
          year: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        }),
        company: entry.company || 'Company',
        role: entry.role || 'Target Role',
        document_type: entry.document_type || 'resume',
        template_id: entry.template_id || 'modern',
        match_score: entry.match_score,
        resume: entry.resume || (this.tailoredResume() || this.baseResume()!),
        html: entry.html,
        hiring_note: entry.hiring_note,
      };
    }

    this.generationHistory.update((existing) => {
      const index = existing.findIndex((item) => item.id === savedItem!.id);
      let updated: GenerationHistoryItem[];
      if (index >= 0) {
        updated = [...existing];
        updated[index] = savedItem!;
      } else {
        const recentSameCompanyIndex = existing.findIndex(
          (item) => item.company.toLowerCase() === savedItem!.company.toLowerCase() &&
                    item.role.toLowerCase() === savedItem!.role.toLowerCase()
        );
        if (recentSameCompanyIndex >= 0) {
          updated = [...existing];
          updated[recentSameCompanyIndex] = savedItem!;
        } else {
          updated = [savedItem!, ...existing];
        }
      }
      try {
        localStorage.setItem('resume_generator_history', JSON.stringify(updated));
      } catch (_) {}
      return updated;
    });

    return savedItem;
  }

  async deleteHistoryItem(id: string): Promise<boolean> {
    try {
      await fetch(`${this.API_BASE}/api/history?id=${encodeURIComponent(id)}`, {
        method: 'DELETE',
      });
    } catch (err) {
      console.warn('API delete history failed, updating local state.', err);
    }

    this.generationHistory.update((existing) => {
      const updated = existing.filter((item) => item.id !== id);
      try {
        localStorage.setItem('resume_generator_history', JSON.stringify(updated));
      } catch (_) {}
      return updated;
    });
    return true;
  }

  async clearHistory(): Promise<boolean> {
    try {
      await fetch(`${this.API_BASE}/api/history`, {
        method: 'DELETE',
      });
    } catch (err) {
      console.warn('API clear history failed, clearing local state.', err);
    }

    this.generationHistory.set([]);
    try {
      localStorage.removeItem('resume_generator_history');
    } catch (_) {}
    return true;
  }

  async loadHistoryItem(item: GenerationHistoryItem): Promise<void> {
    if (item.resume) {
      this.tailoredResume.set(item.resume);
    }
    if (item.template_id) {
      this.selectedTemplate.set(item.template_id);
    }
    if (item.document_type) {
      this.documentMode.set(item.document_type);
    }

    if (item.html) {
      this.renderedHtml.set(item.html);
    } else if (item.resume) {
      await this.renderResume(item.resume, item.template_id || 'modern', false);
    }

    this.showHistoryModal.set(false);
  }

  async downloadHistoryItemPdf(item: GenerationHistoryItem): Promise<void> {
    let html = item.html;
    if (!html && item.resume) {
      try {
        const res = await fetch(`${this.API_BASE}/api/template/render`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            resume: item.resume,
            template_id: item.template_id || 'modern',
            config: this.templateConfig(),
          }),
        });
        if (res.ok) {
          const data = await res.json();
          html = data.html;
        }
      } catch (err) {
        console.warn('Failed to render HTML for history item download:', err);
      }
    }
    if (!html) return;

    const sanitize = (s: string) => s.replace(/[/\\?%*:|"<>]/g, '').trim();
    const name = sanitize(item.resume?.name || 'Resume');
    const company = sanitize(item.company || 'Company');
    const pdfTitle = company ? `${name}-${company}` : `${name}-Resume`;

    const printFrame = document.createElement('iframe');
    printFrame.style.position = 'fixed';
    printFrame.style.right = '0';
    printFrame.style.bottom = '0';
    printFrame.style.width = '0';
    printFrame.style.height = '0';
    printFrame.style.border = '0';
    printFrame.setAttribute('aria-hidden', 'true');
    document.body.appendChild(printFrame);

    const frameDoc = printFrame.contentWindow?.document;
    if (frameDoc) {
      frameDoc.open();
      frameDoc.write(html);
      frameDoc.close();

      if (printFrame.contentWindow) {
        printFrame.contentWindow.document.title = pdfTitle;
      }

      const previousDocTitle = document.title;
      document.title = pdfTitle;

      setTimeout(() => {
        try {
          if (printFrame.contentWindow) {
            printFrame.contentWindow.document.title = pdfTitle;
            printFrame.contentWindow.focus();
            printFrame.contentWindow.print();
          }
        } catch (err) {
          console.error('Failed to print history item iframe:', err);
        } finally {
          setTimeout(() => {
            document.title = previousDocTitle;
            if (document.body.contains(printFrame)) {
              document.body.removeChild(printFrame);
            }
          }, 2000);
        }
      }, 300);
    }
  }

  attachHiringNoteToHistory(company: string, note: string): void {
    if (!company || !note) return;
    const norm = company.trim().toLowerCase();
    const history = this.generationHistory();
    const match = history.find((h) => h.company.trim().toLowerCase() === norm);
    if (match) {
      this.saveHistoryItem({ ...match, hiring_note: note });
    }
  }
}
