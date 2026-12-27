import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ResumeGeneratorService } from './services/resume-generator.service';
import { HeaderComponent } from './components/header/header.component';
import { JobInputComponent } from './components/job-input/job-input.component';
import { StreamConsoleComponent } from './components/stream-console/stream-console.component';
import { ResumePreviewComponent } from './components/resume-preview/resume-preview.component';
import { SourceOfTruthPageComponent } from './components/source-of-truth-page/source-of-truth-page.component';
import { ObservabilityPageComponent } from './components/observability-page/observability-page.component';
import { JobFinderPageComponent } from './components/job-finder-page/job-finder-page.component';
import { SettingsDrawerComponent } from './components/settings-drawer/settings-drawer.component';
import { TemplateConfigModalComponent } from './components/template-config-modal/template-config-modal.component';
import { HistoryModalComponent } from './components/history-modal/history-modal.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    HeaderComponent,
    JobInputComponent,
    StreamConsoleComponent,
    ResumePreviewComponent,
    SourceOfTruthPageComponent,
    ObservabilityPageComponent,
    JobFinderPageComponent,
    SettingsDrawerComponent,
    TemplateConfigModalComponent,
    HistoryModalComponent,
  ],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  private readonly resumeService = inject(ResumeGeneratorService);
  readonly isFullscreen = this.resumeService.isFullscreen;
  readonly activePage = this.resumeService.activePage;
}

