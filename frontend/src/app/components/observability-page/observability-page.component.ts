import { Component, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ResumeGeneratorService } from '../../services/resume-generator.service';

@Component({
  selector: 'app-observability-page',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './observability-page.component.html',
  styleUrl: './observability-page.component.scss',
})
export class ObservabilityPageComponent {
  private readonly resumeService = inject(ResumeGeneratorService);

  readonly activeTab = signal<'all' | 'web' | 'safety' | 'tokens'>('all');
  readonly expandedTraceId = signal<string | null>(null);

  readonly summary = this.resumeService.tokenObservability;
  readonly lastExec = computed(() => this.summary()?.last_execution || this.resumeService.lastExecutionTokens());
  readonly executions = computed(() => this.summary()?.executions || []);
  readonly webTraces = computed(() => this.summary()?.web_traces || []);
  readonly screeningLogs = computed(() => this.summary()?.screening_logs || []);

  goBack(): void {
    this.resumeService.navigateToPage('generator');
  }

  async refresh(): Promise<void> {
    await this.resumeService.loadTokenObservability();
  }

  async clearLogs(): Promise<void> {
    if (confirm('Clear stored observability, Chrome/web trace, and safety screening logs?')) {
      await this.resumeService.clearTokenObservability();
    }
  }

  toggleTraceDetails(id: string): void {
    this.expandedTraceId.set(this.expandedTraceId() === id ? null : id);
  }

  formatOp(op: string): string {
    const labels: Record<string, string> = {
      resume_generation: 'Resume Gen',
      cv_generation: 'CV Gen',
      bullet_rephrase: 'Bullet Rewrite',
      company_format: 'Company Format',
      skill_components: 'Skill Auto-Fill',
      hiring_note: 'Hiring Note',
      skill_research: 'Skill Web Lookup',
      job_company_research: 'Job / Co Web Lookup',
      company_web_lookup: 'Company Web Lookup',
      stack_validation: 'Stack Validator',
      company_research: 'Company Intel',
      web_research_output: 'Web Output',
      linkedin_extract: 'LinkedIn Extract',
      resume_upload: 'Resume Upload',
    };
    return labels[op] || op;
  }

  formatTime(ts: string): string {
    if (!ts) return '';
    try {
      return new Date(ts).toLocaleString();
    } catch {
      return ts;
    }
  }
}
