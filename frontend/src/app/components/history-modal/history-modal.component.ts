import { Component, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ResumeGeneratorService } from '../../services/resume-generator.service';
import { ModalComponent } from '../../shared/components/modal/modal.component';
import { GenerationHistoryItem } from '../../models/resume.models';

@Component({
  selector: 'app-history-modal',
  standalone: true,
  imports: [CommonModule, FormsModule, ModalComponent],
  templateUrl: './history-modal.component.html',
  styleUrl: './history-modal.component.scss',
})
export class HistoryModalComponent {
  private readonly resumeService = inject(ResumeGeneratorService);

  readonly isOpen = this.resumeService.showHistoryModal;
  readonly historyList = this.resumeService.generationHistory;

  readonly searchQuery = signal<string>('');
  readonly filterType = signal<'all' | 'resume' | 'cv'>('all');
  readonly activeNotePreview = signal<{ company: string; role: string; note: string } | null>(null);

  readonly filteredHistory = computed(() => {
    const list = this.historyList();
    const query = this.searchQuery().trim().toLowerCase();
    const mode = this.filterType();

    return list.filter((item) => {
      // Type filter
      if (mode !== 'all' && item.document_type !== mode) {
        return false;
      }

      // Search filter
      if (!query) return true;

      const compMatch = item.company?.toLowerCase().includes(query);
      const roleMatch = item.role?.toLowerCase().includes(query);
      const templateMatch = item.template_id?.toLowerCase().includes(query);
      const summaryMatch = item.resume?.summary?.toLowerCase().includes(query);

      return compMatch || roleMatch || templateMatch || summaryMatch;
    });
  });

  readonly resumeCount = computed(() => {
    return this.historyList().filter((item) => item.document_type === 'resume').length;
  });

  readonly cvCount = computed(() => {
    return this.historyList().filter((item) => item.document_type === 'cv').length;
  });

  close(): void {
    this.resumeService.showHistoryModal.set(false);
    this.activeNotePreview.set(null);
  }

  loadAndPreview(item: GenerationHistoryItem): void {
    this.resumeService.loadHistoryItem(item);
  }

  downloadPdf(item: GenerationHistoryItem, event: Event): void {
    event.stopPropagation();
    this.resumeService.downloadHistoryItemPdf(item);
  }

  downloadCoverLetter(item: GenerationHistoryItem, event: Event): void {
    event.stopPropagation();
    if (item.hiring_note) {
      this.resumeService.downloadHiringNotePdf(item.hiring_note, item.company, item.role);
    }
  }

  downloadActiveNotePreview(event: Event): void {
    event.stopPropagation();
    const preview = this.activeNotePreview();
    if (preview && preview.note) {
      this.resumeService.downloadHiringNotePdf(preview.note, preview.company, preview.role);
    }
  }

  previewCoverLetter(item: GenerationHistoryItem, event: Event): void {
    event.stopPropagation();
    if (item.hiring_note) {
      this.activeNotePreview.set({
        company: item.company,
        role: item.role,
        note: item.hiring_note,
      });
    }
  }

  closeNotePreview(): void {
    this.activeNotePreview.set(null);
  }

  async deleteItem(item: GenerationHistoryItem, event: Event): Promise<void> {
    event.stopPropagation();
    await this.resumeService.deleteHistoryItem(item.id);
  }

  async clearAll(): Promise<void> {
    if (confirm('Are you sure you want to delete all saved generation history? This action cannot be undone.')) {
      await this.resumeService.clearHistory();
    }
  }
}
