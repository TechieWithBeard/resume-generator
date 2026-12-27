import { Component, computed, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ResumeGeneratorService } from '../../services/resume-generator.service';
import { BadgeComponent } from '../../shared/components/badge/badge.component';

@Component({
  selector: 'app-header',
  standalone: true,
  imports: [CommonModule, BadgeComponent],
  templateUrl: './header.component.html',
  styleUrl: './header.component.scss',
})
export class HeaderComponent {
  private readonly resumeService = inject(ResumeGeneratorService);

  readonly activeResume = this.resumeService.activeResume;
  readonly llmConfig = this.resumeService.llmConfig;
  readonly activePage = this.resumeService.activePage;
  readonly historyCount = computed(() => this.resumeService.generationHistory().length);
  readonly tokenSummary = this.resumeService.tokenObservability;
  readonly lastTokens = this.resumeService.lastExecutionTokens;
  readonly badgeTokenCount = computed(
    () => this.lastTokens()?.total_tokens ?? this.tokenSummary()?.total_tokens ?? 0
  );
  readonly totalTokensCount = computed(() => this.tokenSummary()?.total_tokens ?? 0);
  readonly updateInfo = this.resumeService.updateInfo;
  readonly hasAvailableUpdate = computed(() => {
    const info = this.updateInfo();
    return Boolean(info?.update_available && info.latest_version !== this.resumeService.dismissedUpdateVersion());
  });

  openGeneratorPage(): void {
    this.resumeService.navigateToPage('generator');
  }

  openJobFinderPage(): void {
    this.resumeService.navigateToPage('job-finder');
  }

  openBaseResumeModal(): void {
    this.resumeService.navigateToPage('source-of-truth');
  }

  openObservabilityPage(): void {
    this.resumeService.navigateToPage('observability');
  }

  openSettingsDrawer(tab: 'models' | 'agents' | 'security' = 'models'): void {
    this.resumeService.settingsActiveTab.set(tab);
    this.resumeService.showSettingsDrawer.set(true);
  }

  openHistoryModal(): void {
    this.resumeService.showHistoryModal.set(true);
  }
}
