import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ResumeGeneratorService } from '../../services/resume-generator.service';
import { DiscoveredJobItem, JobSourceInfo } from '../../models/resume.models';

@Component({
  selector: 'app-job-finder-page',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './job-finder-page.component.html',
  styleUrl: './job-finder-page.component.scss',
})
export class JobFinderPageComponent implements OnInit {
  private readonly resumeService = inject(ResumeGeneratorService);

  readonly baseResume = this.resumeService.baseResume;

  // Pluggable sources state
  readonly sources = signal<JobSourceInfo[]>([]);
  readonly selectedSourceIds = signal<string[]>(['remotive', 'arbeitnow', 'linkedin']);
  readonly showAddSourceForm = signal<boolean>(false);

  // New pluggable source inputs
  newSourceName = '';
  newSourceUrl = '';
  newSourceSearchTemplate = '';
  newSourceRequiresAuth = false;
  newSourceDesc = '';
  readonly sourceFormError = signal<string | null>(null);

  // Search requirement inputs
  searchRole = 'Senior Frontend Engineer';
  searchKeywords = 'Angular, TypeScript, React';
  searchLocation = '';
  remoteOnly = false;
  minMatchScore = 30;
  maxPerSource = 6;
  customPortalUrl = '';

  // Discovery execution & UI trace state
  readonly isSearching = signal<boolean>(false);
  readonly searchError = signal<string | null>(null);
  readonly jobs = signal<DiscoveredJobItem[]>([]);
  readonly totalDiscovered = signal<number>(0);
  readonly sourceReports = signal<any[]>([]);
  readonly safetySummary = signal<any>(null);
  readonly expandedJobIds = signal<Set<string>>(new Set<string>());
  readonly extractingJobId = signal<string | null>(null);
  readonly tailoringJobId = signal<string | null>(null);

  // Guardrail alerts & interactive credential prompt
  readonly challengeAlert = signal<{ source_id: string; source_name: string; message: string } | null>(null);
  readonly credentialModal = signal<{
    source_id: string;
    source_name: string;
    message: string;
    pendingAction: 'search' | 'extract' | 'manage';
    pendingJob?: DiscoveredJobItem;
  } | null>(null);
  credUsername = '';
  credPassword = '';
  credSaveConsent = true;
  readonly credError = signal<string | null>(null);
  readonly isSavingCred = signal<boolean>(false);

  readonly selectedCount = computed(() => this.selectedSourceIds().length);

  ngOnInit(): void {
    this.loadSources();
    const base = this.baseResume();
    if (base?.title) {
      this.searchRole = base.title;
    }
    const topSkills = Object.values(base?.skills || {}).flat().slice(0, 4);
    if (topSkills.length > 0) {
      this.searchKeywords = topSkills.join(', ');
    }
  }

  goBack(): void {
    this.resumeService.navigateToPage('generator');
  }

  async loadSources(): Promise<void> {
    try {
      const list = await this.resumeService.listJobSources();
      this.sources.set(list);
    } catch {
      // keep existing
    }
  }

  isSourceSelected(sourceId: string): boolean {
    return this.selectedSourceIds().includes(sourceId);
  }

  toggleSource(sourceId: string): void {
    const curr = this.selectedSourceIds();
    if (curr.includes(sourceId)) {
      if (curr.length > 1) {
        this.selectedSourceIds.set(curr.filter((s) => s !== sourceId));
      }
    } else if (curr.length < 5) {
      this.selectedSourceIds.set([...curr, sourceId]);
    }
  }

  async addCustomSource(): Promise<void> {
    this.sourceFormError.set(null);
    if (!this.newSourceName.trim() || !this.newSourceUrl.trim()) {
      this.sourceFormError.set('Display name and HTTPS base URL are required.');
      return;
    }
    try {
      const res = await this.resumeService.registerJobSource({
        display_name: this.newSourceName.trim(),
        base_url: this.newSourceUrl.trim(),
        search_url_template: this.newSourceSearchTemplate.trim(),
        requires_auth: this.newSourceRequiresAuth,
        description: this.newSourceDesc.trim(),
      });
      if (res.success && res.source) {
        this.newSourceName = '';
        this.newSourceUrl = '';
        this.newSourceSearchTemplate = '';
        this.newSourceDesc = '';
        this.newSourceRequiresAuth = false;
        this.showAddSourceForm.set(false);
        await this.loadSources();
        if (!this.isSourceSelected(res.source.source_id)) {
          this.selectedSourceIds.update((arr) => [...arr.slice(0, 4), res.source!.source_id]);
        }
      } else {
        this.sourceFormError.set(res.error || 'Could not register pluggable source.');
      }
    } catch (err: any) {
      this.sourceFormError.set(err?.message || 'Failed to add job source.');
    }
  }

  async removeCustomSource(sourceId: string, event: Event): Promise<void> {
    event.stopPropagation();
    await this.resumeService.deleteJobSource(sourceId);
    this.selectedSourceIds.update((arr) => arr.filter((s) => s !== sourceId));
    await this.loadSources();
  }

  openCredentialManager(src: JobSourceInfo, event?: Event): void {
    event?.stopPropagation();
    this.credUsername = '';
    this.credPassword = '';
    this.credSaveConsent = true;
    this.credError.set(null);
    this.credentialModal.set({
      source_id: src.source_id,
      source_name: src.display_name,
      message: `Manage encrypted login credentials for ${src.display_name}. Passwords are encrypted at rest and never logged.`,
      pendingAction: 'manage',
    });
  }

  async deleteSavedCredential(sourceId: string): Promise<void> {
    await this.resumeService.deleteJobCredentials(sourceId);
    await this.loadSources();
    this.credentialModal.set(null);
  }

  async runSearch(oneTimeCreds?: { source_id: string; username: string; password: string; save_credentials: boolean }): Promise<void> {
    this.isSearching.set(true);
    this.searchError.set(null);
    this.challengeAlert.set(null);

    try {
      const res = await this.resumeService.searchDiscoveredJobs({
        requirements: {
          role: this.searchRole,
          keywords: this.searchKeywords,
          location: this.searchLocation,
          remote_only: this.remoteOnly,
          min_match_score: this.minMatchScore,
          max_per_source: this.maxPerSource,
          target_url: this.customPortalUrl,
        },
        source_ids: this.selectedSourceIds(),
        credentials: oneTimeCreds,
      });

      this.jobs.set(res.jobs || []);
      this.totalDiscovered.set(res.total_discovered || 0);
      this.sourceReports.set(res.source_reports || []);
      this.safetySummary.set(res.content_safety || null);

      if (res.challenge_detected && res.challenge_alert) {
        this.challengeAlert.set(res.challenge_alert);
      }

      if (res.needs_credentials && res.auth_prompt) {
        this.credUsername = '';
        this.credPassword = '';
        this.credSaveConsent = true;
        this.credError.set(null);
        this.credentialModal.set({
          source_id: res.auth_prompt.source_id,
          source_name: res.auth_prompt.source_name,
          message: res.auth_prompt.message,
          pendingAction: 'search',
        });
      }
      await this.loadSources();
    } catch (err: any) {
      this.searchError.set(err?.message || 'Job search automation failed.');
    } finally {
      this.isSearching.set(false);
    }
  }

  async submitCredentialModal(): Promise<void> {
    const modal = this.credentialModal();
    if (!modal) return;
    if (!this.credUsername.trim() || !this.credPassword) {
      this.credError.set('Username/email and password are required.');
      return;
    }

    this.isSavingCred.set(true);
    this.credError.set(null);
    try {
      if (modal.pendingAction === 'manage') {
        await this.resumeService.saveJobCredentials({
          source_id: modal.source_id,
          username: this.credUsername.trim(),
          password: this.credPassword,
          consent_to_save: true,
        });
        await this.loadSources();
        this.credentialModal.set(null);
        return;
      }

      const credsPayload = {
        source_id: modal.source_id,
        username: this.credUsername.trim(),
        password: this.credPassword,
        save_credentials: this.credSaveConsent,
      };
      this.credentialModal.set(null);
      if (modal.pendingAction === 'extract' && modal.pendingJob) {
        await this.extractAndExpandJob(modal.pendingJob, credsPayload);
      } else {
        await this.runSearch(credsPayload);
      }
    } catch (err: any) {
      this.credError.set(err?.message || 'Failed to save or use credentials.');
    } finally {
      this.isSavingCred.set(false);
    }
  }

  isExpanded(jobId: string): boolean {
    return this.expandedJobIds().has(jobId);
  }

  toggleExpandJob(jobId: string): void {
    this.expandedJobIds.update((s) => {
      const next = new Set(s);
      if (next.has(jobId)) next.delete(jobId);
      else next.add(jobId);
      return next;
    });
  }

  async extractAndExpandJob(
    job: DiscoveredJobItem,
    creds?: { source_id: string; username: string; password: string; save_credentials: boolean }
  ): Promise<DiscoveredJobItem | null> {
    if (!job.needs_full_extraction && job.description.length >= 260) {
      this.expandedJobIds.update((s) => new Set(s).add(job.id));
      return job;
    }

    this.extractingJobId.set(job.id);
    this.searchError.set(null);
    try {
      const res = await this.resumeService.extractFullJob({
        url: job.url,
        source_id: job.source_id,
        title: job.title,
        company: job.company,
        location: job.location,
        existing_description: job.description,
        credentials: creds,
      });

      if (res.challenge_detected) {
        this.challengeAlert.set({
          source_id: job.source_id,
          source_name: job.source_name,
          message: res.error || 'Security challenge detected.',
        });
        return null;
      }
      if (res.needs_credentials) {
        this.credentialModal.set({
          source_id: res.auth_source || job.source_id,
          source_name: job.source_name,
          message: res.error || `Login required to extract full job details from ${job.source_name}.`,
          pendingAction: 'extract',
          pendingJob: job,
        });
        return null;
      }
      if (res.success && res.job_description) {
        const updated: DiscoveredJobItem = {
          ...job,
          title: res.title || job.title,
          company: res.company || job.company,
          location: res.location || job.location,
          description: res.job_description,
          match_score: res.match_score ?? job.match_score,
          direct_matches: res.direct_matches || job.direct_matches,
          missing_skills: res.missing_skills || job.missing_skills,
          needs_full_extraction: false,
        };
        this.jobs.update((list) => list.map((j) => (j.id === job.id ? updated : j)));
        this.expandedJobIds.update((s) => new Set(s).add(job.id));
        return updated;
      }
      this.searchError.set(res.error || 'Failed to extract full job description.');
    } catch (err: any) {
      this.searchError.set(err?.message || 'Job extraction failed.');
    } finally {
      this.extractingJobId.set(null);
    }
    return null;
  }

  async sendToTailorResume(job: DiscoveredJobItem, autoGenerate = true): Promise<void> {
    this.tailoringJobId.set(job.id);
    try {
      const readyJob = await this.extractAndExpandJob(job);
      if (!readyJob || !readyJob.description) return;

      this.resumeService.sendJobToStudio(
        {
          job_description: readyJob.description,
          target_title: readyJob.title,
          linkedin_url: readyJob.url.includes('linkedin.com') ? readyJob.url : undefined,
          apply_url: readyJob.url,
          company: readyJob.company,
        },
        autoGenerate
      );
    } finally {
      this.tailoringJobId.set(null);
    }
  }
}
