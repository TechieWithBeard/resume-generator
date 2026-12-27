import { CommonModule } from '@angular/common';
import { Component, effect, inject, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { LLMConfig } from '../../models/resume.models';
import { ResumeGeneratorService } from '../../services/resume-generator.service';

@Component({
  selector: 'app-settings-drawer',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './settings-drawer.component.html',
})
export class SettingsDrawerComponent {
  private readonly resumeService = inject(ResumeGeneratorService);

  readonly isOpen = this.resumeService.showSettingsDrawer;
  readonly localModelsInfo = this.resumeService.localModelsInfo;
  readonly securityAudit = this.resumeService.securityAudit;
  readonly updateInfo = this.resumeService.updateInfo;

  readonly activeTab = this.resumeService.settingsActiveTab;
  readonly isSaving = signal<boolean>(false);
  readonly isPullingModel = signal<boolean>(false);
  readonly isCheckingSecurity = signal<boolean>(false);
  readonly isCheckingUpdates = signal<boolean>(false);
  readonly statusBanner = signal<{ type: 'success' | 'error'; text: string } | null>(null);

  config: LLMConfig = { ...this.resumeService.llmConfig() };
  pullModelName = '';
  openaiApiKeyInput = '';
  hfApiKeyInput = '';
  hasVaultedOpenAI = false;
  hasVaultedHF = false;
  private hasUserEdited = false;

  agentsDraft: Record<string, any> = {
    resume_strategist: { enabled: true, model: '', temperature: 0.2, description: '' },
    stack_validator: { enabled: true, model: '', use_cache: true, description: '' },
    content_screening: { enabled: true, mode: 'hybrid', model: '', description: '' },
    web_research: { enabled: true, use_playwright_chrome: true, timeout_seconds: 6.5, description: '' },
    job_navigator: { enabled: true, model: '', max_per_source: 6, stop_on_challenge: true, description: '' },
  };

  securityDraft: Record<string, boolean> = {
    strict_localhost_only: true,
    require_explicit_auth_consent: true,
    stop_on_security_challenge: true,
    screen_web_results: true,
    screen_all_outputs: true,
  };

  readonly agentOrder = [
    { id: 'resume_strategist', label: 'Resume & CV Strategist Agent' },
    { id: 'stack_validator', label: 'LLM Stack Validator Agent' },
    { id: 'content_screening', label: 'Profanity & Content Screening Agent' },
    { id: 'web_research', label: 'Chrome / Web Research Agent' },
    { id: 'job_navigator', label: 'Job UI Navigator & Extractor Agent' },
  ];

  constructor() {
    effect(() => {
      if (this.isOpen()) {
        untracked(() => {
          this.hasUserEdited = false;
          this.statusBanner.set(null);
          this.refreshAll();
        });
      }
    });
  }

  markEdited(): void {
    this.hasUserEdited = true;
  }

  async refreshAll(): Promise<void> {
    this.config = { ...this.resumeService.llmConfig() };
    const cfg = await this.resumeService.loadAgentConfig();
    if (cfg && !this.hasUserEdited) {
      this.config.provider = cfg.default_provider || this.config.provider;
      this.config.model_name = cfg.default_model || this.config.model_name;
      this.config.base_url = cfg.ollama_base_url || this.config.base_url;
      this.config.temperature = typeof cfg.temperature === 'number' ? cfg.temperature : this.config.temperature;
      this.hasVaultedOpenAI = Boolean(cfg.has_openai_key);
      this.hasVaultedHF = Boolean(cfg.has_hf_key);
      if (cfg.agents) {
        for (const key of Object.keys(this.agentsDraft)) {
          if (cfg.agents[key]) {
            this.agentsDraft[key] = { ...this.agentsDraft[key], ...cfg.agents[key] };
          }
        }
      }
      if (cfg.security) {
        this.securityDraft = { ...this.securityDraft, ...cfg.security };
      }
    } else if (cfg) {
      this.hasVaultedOpenAI = Boolean(cfg.has_openai_key);
      this.hasVaultedHF = Boolean(cfg.has_hf_key);
    }
    await Promise.all([
      this.resumeService.loadLocalModels(this.config.base_url),
      this.resumeService.loadSecurityAudit(),
    ]);
  }

  close(): void {
    this.resumeService.showSettingsDrawer.set(false);
  }

  selectTab(tab: 'models' | 'agents' | 'security'): void {
    this.activeTab.set(tab);
    if (tab === 'security') {
      this.runSecurityCheck();
    } else if (tab === 'models') {
      this.resumeService.loadLocalModels(this.config.base_url);
    }
  }

  selectInstalledModel(modelName: string): void {
    this.config.model_name = modelName;
    if (this.config.provider === 'heuristic') {
      this.config.provider = 'ollama';
    }
  }

  async pullModel(nameOverride?: string): Promise<void> {
    const target = (nameOverride || this.pullModelName || '').trim();
    if (!target) return;
    this.isPullingModel.set(true);
    this.statusBanner.set(null);
    try {
      const res = await this.resumeService.pullLocalModel(target, this.config.base_url);
      if (res.success) {
        this.config.model_name = target;
        this.pullModelName = '';
        this.statusBanner.set({
          type: 'success',
          text: res.message || `Pulled local model '${target}' and selected it as default.`,
        });
      } else {
        this.statusBanner.set({
          type: 'error',
          text: res.error || `Could not pull '${target}'. Ensure Ollama is running locally.`,
        });
      }
    } catch (err: any) {
      this.statusBanner.set({ type: 'error', text: err?.message || 'Failed to pull model.' });
    } finally {
      this.isPullingModel.set(false);
    }
  }

  async runSecurityCheck(): Promise<void> {
    this.isCheckingSecurity.set(true);
    try {
      await this.resumeService.loadSecurityAudit();
    } finally {
      this.isCheckingSecurity.set(false);
    }
  }

  async checkUpdatesNow(): Promise<void> {
    this.isCheckingUpdates.set(true);
    try {
      await this.resumeService.checkForUpdates(true);
    } finally {
      this.isCheckingUpdates.set(false);
    }
  }

  dismissUpdateNotice(): void {
    const latest = this.updateInfo()?.latest_version;
    if (latest) {
      this.resumeService.dismissedUpdateVersion.set(latest);
    }
  }

  async clearVaultKey(provider: 'openai' | 'hf'): Promise<void> {
    this.isSaving.set(true);
    try {
      await this.resumeService.saveAgentConfig(
        provider === 'openai' ? { clear_openai_key: true } : { clear_hf_key: true }
      );
      if (provider === 'openai') {
        this.hasVaultedOpenAI = false;
        this.openaiApiKeyInput = '';
      } else {
        this.hasVaultedHF = false;
        this.hfApiKeyInput = '';
      }
      this.statusBanner.set({ type: 'success', text: 'API key removed from encrypted Credential Vault.' });
    } catch (err: any) {
      this.statusBanner.set({ type: 'error', text: err?.message || 'Failed to remove key.' });
    } finally {
      this.isSaving.set(false);
    }
  }

  async save(): Promise<void> {
    this.isSaving.set(true);
    this.statusBanner.set(null);
    try {
      const payload: Record<string, any> = {
        default_provider: this.config.provider,
        ollama_base_url: this.config.base_url,
        default_model: this.config.model_name,
        temperature: this.config.temperature,
        agents: this.agentsDraft,
        security: this.securityDraft,
      };
      if (this.openaiApiKeyInput.trim()) {
        payload['openai_api_key'] = this.openaiApiKeyInput.trim();
      }
      if (this.hfApiKeyInput.trim()) {
        payload['hf_api_key'] = this.hfApiKeyInput.trim();
      }
      const saved = await this.resumeService.saveAgentConfig(payload);
      this.hasVaultedOpenAI = Boolean(saved?.has_openai_key);
      this.hasVaultedHF = Boolean(saved?.has_hf_key);
      this.openaiApiKeyInput = '';
      this.hfApiKeyInput = '';
      // Keep runtime LLMConfig clean (secrets remain in backend encrypted Credential Vault)
      this.resumeService.llmConfig.set({
        provider: this.config.provider,
        model_name: this.config.model_name,
        base_url: this.config.base_url,
        temperature: this.config.temperature,
      });
      await this.resumeService.loadSecurityAudit();
      this.statusBanner.set({
        type: 'success',
        text: 'Local models, agent routing, and security protocols saved.',
      });
    } catch (err: any) {
      this.statusBanner.set({ type: 'error', text: err?.message || 'Failed to save settings.' });
    } finally {
      this.isSaving.set(false);
    }
  }
}
