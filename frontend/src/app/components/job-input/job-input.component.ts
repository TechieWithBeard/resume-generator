import { Component, effect, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ResumeGeneratorService } from '../../services/resume-generator.service';
import { CardComponent } from '../../shared/components/card/card.component';
import { HumanGuidance, PreflightReport } from '../../models/resume.models';

@Component({
  selector: 'app-job-input',
  standalone: true,
  imports: [CommonModule, FormsModule, CardComponent],
  templateUrl: './job-input.component.html',
  styleUrl: './job-input.component.scss',
})
export class JobInputComponent {
  private readonly resumeService = inject(ResumeGeneratorService);

  readonly activeTab = signal<'linkedin' | 'text'>('text');
  readonly isExtracting = signal<boolean>(false);
  readonly extractMessage = signal<string | null>(null);
  readonly extractIsError = signal<boolean>(false);

  // Human-in-the-Loop Mismatch Guidance Signals
  readonly isCheckingPreflight = signal<boolean>(false);
  readonly showMismatchModal = signal<boolean>(false);
  readonly preflightReport = signal<PreflightReport | null>(null);
  readonly selectedStrategy = signal<'transferable' | 'strict_factual'>('transferable');
  readonly candidateNotes = signal<string>('');

  // Message to the Hiring Team Signals
  readonly isGeneratingNote = signal<boolean>(false);
  readonly showHiringNoteModal = signal<boolean>(false);
  readonly hiringNote = signal<{ note: string; target_company: string; target_role: string; word_count: number; char_count: number } | null>(null);
  readonly editedNote = signal<string>('');
  readonly noteCopied = signal<boolean>(false);

  linkedinUrl = '';
  jobDescription = '';
  targetTitle = '';
  readonly targetRegion = signal<'auto' | 'us' | 'europe' | 'india' | 'global'>('auto');
  readonly chosenModalRegion = signal<'us' | 'europe' | 'india' | 'global'>('europe');
  readonly resolvedRegionBanner = signal<string | null>(null);
  readonly strictOnePage = signal<boolean>(false);

  readonly isStreaming = this.resumeService.isStreaming;
  readonly documentMode = this.resumeService.documentMode;
  readonly baseResume = this.resumeService.baseResume;

  constructor() {
    effect(() => {
      const draft = this.resumeService.prefilledJobDraft();
      if (draft) {
        if (draft.job_description) this.jobDescription = draft.job_description;
        if (draft.target_title) this.targetTitle = draft.target_title;
        if (draft.linkedin_url) this.linkedinUrl = draft.linkedin_url;
        this.activeTab.set('text');
        if (draft.company) {
          this.extractMessage.set(`✓ Loaded from Job Finder: "${draft.target_title || 'Target Role'}" at ${draft.company}`);
          this.extractIsError.set(false);
        }
      }
    });
  }

  setDocumentMode(mode: 'resume' | 'cv'): void {
    this.resumeService.setDocumentMode(mode);
  }

  toggleStrictOnePage(): void {
    this.strictOnePage.update((v) => !v);
  }

  hasBaseResume(): boolean {
    const base = this.baseResume();
    return Boolean(base && base.name && base.experience && base.experience.length > 0);
  }

  hasJobRequirements(): boolean {
    return Boolean((this.jobDescription && this.jobDescription.trim().length > 30) || this.linkedinUrl);
  }

  canGenerate(): boolean {
    return this.hasBaseResume() && this.hasJobRequirements();
  }

  openSourceOfTruthModal(): void {
    this.resumeService.navigateToPage('source-of-truth');
  }

  async onExtractLinkedIn(): Promise<void> {
    if (!this.linkedinUrl) return;
    this.isExtracting.set(true);
    this.extractMessage.set(null);
    this.extractIsError.set(false);

    const result = await this.resumeService.extractFromLinkedIn(this.linkedinUrl);
    this.isExtracting.set(false);

    if (result.success) {
      this.jobDescription = result.job_description || '';
      if (result.title) this.targetTitle = result.title;
      this.extractMessage.set(`✓ Extracted: "${result.title}" at ${result.company || 'Target Company'}`);
      this.extractIsError.set(false);
      this.activeTab.set('text');
    } else {
      this.extractMessage.set(result.error || 'Failed to extract job.');
      this.extractIsError.set(true);
    }
  }

  regionLabel(code?: string | null): string {
    const map: Record<string, string> = {
      us: '🇺🇸 United States (Impact-First)',
      europe: '🇪🇺 Europe / EU / UK (Craftsmanship & Rigor)',
      india: '🇮🇳 India (Enterprise Scale & Depth)',
      global: '🌐 Global / Neutral',
      auto: '🌍 Auto-Detect (JD + Web)',
    };
    return map[(code || 'global').toLowerCase()] || String(code || 'Global');
  }

  async onGenerate(): Promise<void> {
    if (!this.hasBaseResume()) {
      this.openSourceOfTruthModal();
      return;
    }
    if (!this.hasJobRequirements()) return;

    const jobInput = {
      job_description: this.jobDescription,
      linkedin_url: this.linkedinUrl,
      target_title: this.targetTitle || undefined,
      document_type: this.documentMode(),
      strict_one_page: false,
      target_region: this.targetRegion(),
    };

    // Run Preflight Check to detect role mismatch AND resolve hiring region (JD + Web lookup)
    this.isCheckingPreflight.set(true);
    this.resolvedRegionBanner.set(null);
    const preflight = await this.resumeService.checkPreflight(jobInput);
    this.isCheckingPreflight.set(false);

    const needsRegionChoice = Boolean(
      preflight && (preflight.region_status === 'ambiguous' || preflight.region_status === 'unclear')
    );

    if (preflight && (preflight.is_low_match || needsRegionChoice)) {
      this.preflightReport.set(preflight);
      const prefReg = (preflight.target_region || 'europe').toLowerCase();
      if (prefReg === 'us' || prefReg === 'europe' || prefReg === 'india' || prefReg === 'global') {
        this.chosenModalRegion.set(prefReg);
      } else {
        this.chosenModalRegion.set('europe');
      }
      this.showMismatchModal.set(true);
      return;
    }

    const finalRegion = (preflight?.target_region as any) || this.targetRegion();
    if (preflight?.target_region && preflight.region_source) {
      this.resolvedRegionBanner.set(
        `Tone: ${this.regionLabel(preflight.target_region)} (${preflight.region_source.replace('_', ' ')})`
      );
    }

    // High/moderate alignment & clear region: proceed directly
    this.resumeService.startGeneration({
      ...jobInput,
      target_region: finalRegion,
    });
  }

  confirmMismatchProceed(): void {
    const preflight = this.preflightReport();
    const guidance: HumanGuidance | undefined = preflight?.is_low_match
      ? {
          strategy: this.selectedStrategy(),
          candidate_notes: this.candidateNotes().trim() || undefined,
          confirmed_proceed: true,
        }
      : undefined;

    const selectedReg = (preflight?.region_status === 'ambiguous' || preflight?.region_status === 'unclear')
      ? this.chosenModalRegion()
      : ((preflight?.target_region as any) || this.targetRegion());

    this.resolvedRegionBanner.set(`Tone: ${this.regionLabel(selectedReg)}`);
    this.showMismatchModal.set(false);
    this.resumeService.startGeneration({
      job_description: this.jobDescription,
      linkedin_url: this.linkedinUrl,
      target_title: this.targetTitle || undefined,
      document_type: this.documentMode(),
      strict_one_page: false,
      target_region: selectedReg,
      human_guidance: guidance,
    });
  }

  cancelMismatch(): void {
    this.showMismatchModal.set(false);
  }

  async onGenerateHiringNote(): Promise<void> {
    if (!this.canGenerate()) return;
    this.isGeneratingNote.set(true);
    try {
      const res = await this.resumeService.generateHiringNote({
        job_description: this.jobDescription,
        linkedin_url: this.linkedinUrl,
        target_title: this.targetTitle || undefined,
        document_type: this.documentMode(),
      });
      if (res && res.note) {
        this.hiringNote.set(res);
        this.editedNote.set(res.note);
        this.noteCopied.set(false);
        this.showHiringNoteModal.set(true);

        const company = res.target_company || this.resumeService.tailoredResume()?.target_company || '';
        if (company) {
          this.resumeService.attachHiringNoteToHistory(company, res.note);
        }
      }
    } catch (err) {
      console.error('Failed to generate hiring note:', err);
    } finally {
      this.isGeneratingNote.set(false);
    }
  }

  async copyNoteToClipboard(): Promise<void> {
    const textToCopy = this.editedNote() || this.hiringNote()?.note || '';
    if (!textToCopy) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(textToCopy);
      }
      this.noteCopied.set(true);
      setTimeout(() => this.noteCopied.set(false), 2500);
    } catch (e) {
      console.warn('Failed to copy to clipboard via navigator:', e);
      this.noteCopied.set(true);
      setTimeout(() => this.noteCopied.set(false), 2500);
    }
  }

  downloadHiringNotePdf(): void {
    const text = this.editedNote() || this.hiringNote()?.note || '';
    if (!text) return;
    this.resumeService.downloadHiringNotePdf(
      text,
      this.hiringNote()?.target_company,
      this.hiringNote()?.target_role
    );
  }

  closeHiringNoteModal(): void {
    this.showHiringNoteModal.set(false);
  }
}
