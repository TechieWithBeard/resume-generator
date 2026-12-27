import { Component, ElementRef, HostListener, ViewChild, effect, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ResumeGeneratorService } from '../../services/resume-generator.service';
import { CardComponent } from '../../shared/components/card/card.component';
import { BadgeComponent } from '../../shared/components/badge/badge.component';

@Component({
  selector: 'app-stream-console',
  standalone: true,
  imports: [CommonModule, CardComponent, BadgeComponent],
  templateUrl: './stream-console.component.html',
  styleUrl: './stream-console.component.scss',
})
export class StreamConsoleComponent {
  private readonly resumeService = inject(ResumeGeneratorService);

  @ViewChild('terminalBox') terminalBox?: ElementRef<HTMLDivElement>;
  @ViewChild('overlayTerminalBox') overlayTerminalBox?: ElementRef<HTMLDivElement>;

  readonly logs = this.resumeService.streamLogs;
  readonly activeStreamingText = this.resumeService.activeStreamingText;
  readonly isStreaming = this.resumeService.isStreaming;
  readonly currentStep = this.resumeService.currentStep;
  readonly documentMode = this.resumeService.documentMode;
  readonly auditReport = this.resumeService.auditReport;
  readonly lastTokens = this.resumeService.lastExecutionTokens;
  readonly isCollapsed = signal<boolean>(true);
  readonly isOverlayOpen = signal<boolean>(false);
  private wasStreaming = false;

  constructor() {
    effect(() => {
      const streaming = this.isStreaming();
      if (streaming && !this.wasStreaming) {
        // Automatically open overlay popup whenever AI Reasoning Stream becomes active
        this.isOverlayOpen.set(true);
      }
      this.wasStreaming = streaming;
    });

    effect(() => {
      this.logs();
      this.activeStreamingText();
      setTimeout(() => {
        if (this.terminalBox) {
          this.terminalBox.nativeElement.scrollTop = this.terminalBox.nativeElement.scrollHeight;
        }
        if (this.overlayTerminalBox) {
          this.overlayTerminalBox.nativeElement.scrollTop = this.overlayTerminalBox.nativeElement.scrollHeight;
        }
      }, 30);
    });
  }

  openOverlay(): void {
    this.isOverlayOpen.set(true);
  }

  closeOverlay(): void {
    this.isOverlayOpen.set(false);
  }

  @HostListener('document:keydown.escape')
  onEscapeKey(): void {
    if (this.isOverlayOpen()) {
      this.closeOverlay();
    }
  }

  toggleCollapse(): void {
    this.isCollapsed.update((c) => !c);
  }

  formatStep(step: string): string {
    const map: Record<string, string> = {
      analysis: 'Deconstruct',
      research: 'Web Research',
      audit: 'Truth Audit',
      synthesis: 'Synthesize',
      verification: 'Guardrail',
    };
    return map[step] || step;
  }

  isPast(step: string): boolean {
    const order = this.documentMode() === 'cv'
      ? ['analysis', 'research', 'audit', 'synthesis', 'verification', 'done']
      : ['analysis', 'audit', 'synthesis', 'verification', 'done'];
    const currentIdx = order.indexOf(this.currentStep());
    const targetIdx = order.indexOf(step);
    return currentIdx > targetIdx;
  }
}
