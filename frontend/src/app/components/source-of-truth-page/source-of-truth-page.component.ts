import { Component, effect, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ResumeGeneratorService } from '../../services/resume-generator.service';
import { ExperienceItem, ResumeData } from '../../models/resume.models';

interface CompanyFormatProposal {
  provider: string;
  changes_summary: string;
  original: { scope: string; highlights: string[]; technologies: string[] };
  formatted: { scope: string; highlights: string[]; technologies: string[] };
  diff_items: { before: string; after: string; status: string }[];
  added_technologies: string[];
}

interface BulletRephraseProposal {
  before: string;
  after: string;
  provider: string;
}

interface SkillComponentProposal {
  targetExpIdx: number;
  origin: 'company' | 'skills_tab';
  skill: string;
  technical_components: string[];
  selected_components: string[];
  achievement_task: string;
  suggested_category: string;
  provider: string;
  alsoAddBullet: boolean;
  research_engine?: string;
  research_sources?: { title: string; url: string; snippet: string }[];
  web_hints?: string[];
}

@Component({
  selector: 'app-source-of-truth-page',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './source-of-truth-page.component.html',
  styleUrl: './source-of-truth-page.component.scss',
})
export class SourceOfTruthPageComponent {
  private readonly resumeService = inject(ResumeGeneratorService);

  readonly editMode = signal<'form' | 'skills' | 'raw' | 'json'>('form');
  readonly jsonError = signal<string | null>(null);
  readonly saveSuccessMessage = signal<string | null>(null);
  readonly isSaving = signal<boolean>(false);
  readonly isDirty = signal<boolean>(false);

  readonly isUploading = signal<boolean>(false);
  readonly uploadMessage = signal<string | null>(null);
  readonly uploadIsError = signal<boolean>(false);
  readonly uploadMetadata = signal<any>(null);
  readonly isDragOver = signal<boolean>(false);

  readonly expandedExpIndices = signal<Set<number>>(new Set<number>([0]));
  readonly rephrasingBullets = signal<Set<string>>(new Set<string>());
  readonly rephraseError = signal<string | null>(null);
  readonly bulletProposals = signal<Record<string, BulletRephraseProposal>>({});

  readonly formattingCompanyIndices = signal<Set<number>>(new Set<number>());
  readonly companyFormatProposals = signal<Record<number, CompanyFormatProposal>>({});
  readonly companyFormatError = signal<string | null>(null);

  // Per-company skill entry & global Skill Tab AI auto-filler
  companySkillInputs: Record<number, string> = {};
  readonly generatingCompanySkill = signal<number | null>(null);
  readonly skillTabInput = signal<string>('');
  readonly skillTabTargetCompanyIdx = signal<number>(0);
  readonly isGeneratingSkillTab = signal<boolean>(false);
  readonly skillProposal = signal<SkillComponentProposal | null>(null);
  readonly skillTypoPrompt = signal<{
    targetExpIdx: number;
    origin: 'company' | 'skills_tab';
    mode: 'autofill' | 'manual_company';
    entered_skill: string;
    suggested_skill: string;
    typo_message: string;
  } | null>(null);
  readonly skillError = signal<string | null>(null);

  newCategoryName = '';
  newSkillInputs: Record<string, string> = {};
  editingSkill: { category: string; index: number; value: string } | null = null;

  formData: ResumeData = {
    name: '',
    title: '',
    linkedin: '',
    github: '',
    portfolio: '',
    summary: '',
    experience: [],
    education: [],
    skills: {},
    projects: [],
    certifications: [],
    raw_text: '',
  };
  rawJson = '';

  constructor() {
    effect(() => {
      const base = this.resumeService.baseResume();
      const page = this.resumeService.activePage();
      if (base && page === 'source-of-truth' && !this.isDirty()) {
        this.syncFromBase(base);
      }
    });
  }

  private syncFromBase(base: ResumeData): void {
    const cloned: ResumeData = JSON.parse(JSON.stringify(base));
    cloned.experience = (cloned.experience || []).map((exp) => ({
      ...exp,
      highlights: exp.highlights || [],
      technologies: exp.technologies || [],
      skill_descriptions: exp.skill_descriptions || {},
    }));
    this.formData = cloned;
    this.rawJson = JSON.stringify(cloned, null, 2);
  }

  markDirty(): void {
    this.isDirty.set(true);
    this.saveSuccessMessage.set(null);
  }

  goBackToGenerator(): void {
    this.resumeService.navigateToPage('generator');
  }

  isExpExpanded(index: number): boolean {
    return this.expandedExpIndices().has(index);
  }

  toggleExp(index: number): void {
    const current = new Set(this.expandedExpIndices());
    if (current.has(index)) current.delete(index);
    else current.add(index);
    this.expandedExpIndices.set(current);
  }

  expandAllExp(): void {
    const all = new Set<number>();
    (this.formData.experience || []).forEach((_, i) => all.add(i));
    this.expandedExpIndices.set(all);
  }

  collapseAllExp(): void {
    this.expandedExpIndices.set(new Set<number>());
  }

  addExperience(): void {
    if (!this.formData.experience) this.formData.experience = [];
    this.formData.experience.unshift({
      role: '',
      company: '',
      period: '',
      location: '',
      highlights: [''],
      technologies: [],
      skill_descriptions: {},
    });
    const updated = new Set<number>([0]);
    this.expandedExpIndices().forEach((idx) => updated.add(idx + 1));
    this.expandedExpIndices.set(updated);
    this.markDirty();
  }

  removeExperience(index: number): void {
    if (index >= 0 && index < this.formData.experience.length) {
      this.formData.experience.splice(index, 1);
      const current = new Set<number>();
      this.expandedExpIndices().forEach((i) => {
        if (i < index) current.add(i);
        else if (i > index) current.add(i - 1);
      });
      this.expandedExpIndices.set(current);
      this.markDirty();
    }
  }

  moveExperience(index: number, direction: 'up' | 'down'): void {
    const exps = this.formData.experience;
    const targetIdx = direction === 'up' ? index - 1 : index + 1;
    if (targetIdx < 0 || targetIdx >= exps.length) return;
    const temp = exps[index];
    exps[index] = exps[targetIdx];
    exps[targetIdx] = temp;
    this.markDirty();
  }

  addHighlight(expIndex: number): void {
    const exp = this.formData.experience[expIndex];
    if (exp) {
      if (!exp.highlights) exp.highlights = [];
      exp.highlights.push('');
      this.markDirty();
    }
  }

  removeHighlight(expIndex: number, hIndex: number): void {
    const exp = this.formData.experience[expIndex];
    if (exp && exp.highlights && hIndex >= 0 && hIndex < exp.highlights.length) {
      exp.highlights.splice(hIndex, 1);
      if (exp.highlights.length === 0) exp.highlights.push('');
      this.markDirty();
    }
  }

  moveHighlight(expIndex: number, hIndex: number, direction: 'up' | 'down'): void {
    const exp = this.formData.experience[expIndex];
    if (!exp || !exp.highlights) return;
    const targetIdx = direction === 'up' ? hIndex - 1 : hIndex + 1;
    if (targetIdx < 0 || targetIdx >= exp.highlights.length) return;
    const temp = exp.highlights[hIndex];
    exp.highlights[hIndex] = exp.highlights[targetIdx];
    exp.highlights[targetIdx] = temp;
    this.markDirty();
  }

  // --- Per-Bullet AI Rephrase with Confirmation ---
  isRephrasingBullet(expIndex: number, hIndex: number): boolean {
    return this.rephrasingBullets().has(`${expIndex}:${hIndex}`);
  }

  getBulletProposal(expIndex: number, hIndex: number): BulletRephraseProposal | null {
    return this.bulletProposals()[`${expIndex}:${hIndex}`] || null;
  }

  async rephraseHighlight(expIndex: number, hIndex: number): Promise<void> {
    const exp = this.formData.experience?.[expIndex];
    const current = (exp?.highlights?.[hIndex] || '').trim();
    if (!exp || !current) return;

    const key = `${expIndex}:${hIndex}`;
    const active = new Set(this.rephrasingBullets());
    if (active.has(key)) return;
    active.add(key);
    this.rephrasingBullets.set(active);
    this.rephraseError.set(null);

    try {
      const res = await this.resumeService.rephraseBullet(current, exp.role, exp.company);
      if (res.success && res.rephrased) {
        this.bulletProposals.update((map) => ({
          ...map,
          [key]: {
            before: current,
            after: res.rephrased,
            provider: res.provider || 'auto',
          },
        }));
      } else if (res.error) {
        this.rephraseError.set(res.error);
      }
    } catch (err: any) {
      this.rephraseError.set(err?.message || 'Failed to rephrase bullet point.');
    } finally {
      const updated = new Set(this.rephrasingBullets());
      updated.delete(key);
      this.rephrasingBullets.set(updated);
    }
  }

  confirmBulletProposal(expIndex: number, hIndex: number): void {
    const key = `${expIndex}:${hIndex}`;
    const proposal = this.bulletProposals()[key];
    const exp = this.formData.experience?.[expIndex];
    if (proposal && exp && exp.highlights) {
      exp.highlights[hIndex] = proposal.after;
      this.markDirty();
    }
    this.discardBulletProposal(expIndex, hIndex);
  }

  discardBulletProposal(expIndex: number, hIndex: number): void {
    const key = `${expIndex}:${hIndex}`;
    this.bulletProposals.update((map) => {
      const next = { ...map };
      delete next[key];
      return next;
    });
  }

  // --- Main AI Formatter per Company Work Section (Confirmation Diff Required) ---
  isFormattingCompany(expIndex: number): boolean {
    return this.formattingCompanyIndices().has(expIndex);
  }

  getCompanyFormatProposal(expIndex: number): CompanyFormatProposal | null {
    return this.companyFormatProposals()[expIndex] || null;
  }

  async formatCompanySection(expIndex: number): Promise<void> {
    const exp = this.formData.experience?.[expIndex];
    if (!exp) return;

    const active = new Set(this.formattingCompanyIndices());
    if (active.has(expIndex)) return;
    active.add(expIndex);
    this.formattingCompanyIndices.set(active);
    this.companyFormatError.set(null);

    if (!this.isExpExpanded(expIndex)) {
      this.toggleExp(expIndex);
    }

    try {
      const res = await this.resumeService.formatCompanySection({
        role: exp.role,
        company: exp.company,
        period: exp.period,
        location: exp.location,
        scope: exp.scope,
        highlights: (exp.highlights || []).filter((h) => h.trim().length > 0),
        technologies: exp.technologies || [],
        skill_descriptions: exp.skill_descriptions || {},
      });

      if (res.success && res.original && res.formatted) {
        this.companyFormatProposals.update((map) => ({
          ...map,
          [expIndex]: {
            provider: res.provider || 'auto',
            changes_summary: res.changes_summary || 'Reformatted section.',
            original: res.original!,
            formatted: res.formatted!,
            diff_items: res.diff_items || [],
            added_technologies: res.added_technologies || [],
          },
        }));
      } else {
        this.companyFormatError.set(res.error || 'Failed to format company section.');
      }
    } catch (err: any) {
      this.companyFormatError.set(err?.message || 'Failed to format company section.');
    } finally {
      const updated = new Set(this.formattingCompanyIndices());
      updated.delete(expIndex);
      this.formattingCompanyIndices.set(updated);
    }
  }

  confirmCompanyFormat(expIndex: number): void {
    const proposal = this.companyFormatProposals()[expIndex];
    const exp = this.formData.experience?.[expIndex];
    if (proposal && exp) {
      exp.highlights = [...proposal.formatted.highlights];
      exp.technologies = [...proposal.formatted.technologies];
      if (proposal.formatted.scope) {
        exp.scope = proposal.formatted.scope;
      }
      this.markDirty();
    }
    this.discardCompanyFormat(expIndex);
  }

  discardCompanyFormat(expIndex: number): void {
    this.companyFormatProposals.update((map) => {
      const next = { ...map };
      delete next[expIndex];
      return next;
    });
  }

  // --- Per-Company Skills & Skill-to-Technical-Component Auto-Fill ---
  getCompanySkillDescKeys(exp: ExperienceItem): string[] {
    return Object.keys(exp.skill_descriptions || {});
  }

  async addCompanySkillManual(expIndex: number): Promise<void> {
    const exp = this.formData.experience?.[expIndex];
    const raw = (this.companySkillInputs[expIndex] || '').trim();
    if (!exp || !raw) return;

    const parts = raw.split(',').map((s) => s.trim()).filter(Boolean);
    if (parts.length === 1) {
      try {
        const chk = await this.resumeService.generateSkillComponents({
          skill: parts[0],
          role: exp.role,
          company: exp.company,
          check_only: true,
        });
        if (chk.needs_confirmation && chk.possible_typo && chk.suggested_skill) {
          this.skillTypoPrompt.set({
            targetExpIdx: expIndex,
            origin: 'company',
            mode: 'manual_company',
            entered_skill: chk.entered_skill || parts[0],
            suggested_skill: chk.suggested_skill,
            typo_message: chk.typo_message || `Did you mean "${chk.suggested_skill}" instead of "${parts[0]}"?`,
          });
          return;
        }
      } catch {
        // Proceed with manual add if spellcheck request unavailable
      }
    }

    this.commitManualCompanySkills(expIndex, parts);
    this.companySkillInputs[expIndex] = '';
  }

  private commitManualCompanySkills(expIndex: number, parts: string[]): void {
    const exp = this.formData.experience?.[expIndex];
    if (!exp) return;
    if (!exp.technologies) exp.technologies = [];
    const existingLow = new Set(exp.technologies.map((t) => t.toLowerCase()));
    for (const part of parts) {
      if (!existingLow.has(part.toLowerCase())) {
        exp.technologies.push(part);
        existingLow.add(part.toLowerCase());
      }
    }
    this.markDirty();
  }

  removeCompanySkill(expIndex: number, skillName: string): void {
    const exp = this.formData.experience?.[expIndex];
    if (!exp) return;
    exp.technologies = (exp.technologies || []).filter((t) => t !== skillName);
    if (exp.skill_descriptions && exp.skill_descriptions[skillName] !== undefined) {
      delete exp.skill_descriptions[skillName];
    }
    this.markDirty();
  }

  async autoFillCompanySkill(expIndex: number, overrideSkill?: string, confirmSpelling = false): Promise<void> {
    const exp = this.formData.experience?.[expIndex];
    const skillName = (overrideSkill ?? this.companySkillInputs[expIndex] ?? '').trim();
    if (!exp || !skillName) return;

    this.generatingCompanySkill.set(expIndex);
    this.skillError.set(null);
    this.skillTypoPrompt.set(null);
    this.skillProposal.set(null);

    try {
      const res = await this.resumeService.generateSkillComponents({
        skill: skillName,
        role: exp.role,
        company: exp.company,
        existing_highlights: exp.highlights || [],
        existing_technologies: exp.technologies || [],
        confirm_spelling: confirmSpelling,
      });
      if (res.needs_confirmation && res.possible_typo && res.suggested_skill) {
        this.skillTypoPrompt.set({
          targetExpIdx: expIndex,
          origin: 'company',
          mode: 'autofill',
          entered_skill: res.entered_skill || skillName,
          suggested_skill: res.suggested_skill,
          typo_message: res.typo_message || `Did you mean "${res.suggested_skill}" instead of "${skillName}"?`,
        });
      } else if (res.success && (res.technical_components?.length || res.achievement_task)) {
        const comps = res.technical_components || [];
        this.skillProposal.set({
          targetExpIdx: expIndex,
          origin: 'company',
          skill: res.skill || skillName,
          technical_components: comps,
          selected_components: [...comps],
          achievement_task: res.achievement_task || (comps.join(', ') + '.'),
          suggested_category: res.suggested_category || 'frontendArchitecture',
          provider: res.provider || 'auto',
          alsoAddBullet: false,
          research_engine: res.research_engine,
          research_sources: res.research_sources || [],
          web_hints: res.web_hints || [],
        });
      } else {
        this.skillError.set(res.error || 'Could not auto-fill technical components.');
      }
    } catch (err: any) {
      this.skillError.set(err?.message || 'Failed to generate technical components.');
    } finally {
      this.generatingCompanySkill.set(null);
    }
  }

  async autoFillFromSkillTab(overrideSkill?: string, confirmSpelling = false, forceBrowserResearch = false): Promise<void> {
    const skillName = (overrideSkill ?? this.skillTabInput()).trim();
    const expIdx = this.skillTabTargetCompanyIdx();
    const exp = this.formData.experience?.[expIdx];
    if (!skillName) return;

    this.isGeneratingSkillTab.set(true);
    this.skillError.set(null);
    this.skillTypoPrompt.set(null);
    this.skillProposal.set(null);

    try {
      const res = await this.resumeService.generateSkillComponents({
        skill: skillName,
        role: exp?.role || this.formData.title,
        company: exp?.company || '',
        existing_highlights: exp?.highlights || [],
        existing_technologies: exp?.technologies || [],
        confirm_spelling: confirmSpelling,
        force_browser_research: forceBrowserResearch,
      });
      if (res.needs_confirmation && res.possible_typo && res.suggested_skill) {
        this.skillTypoPrompt.set({
          targetExpIdx: expIdx,
          origin: 'skills_tab',
          mode: 'autofill',
          entered_skill: res.entered_skill || skillName,
          suggested_skill: res.suggested_skill,
          typo_message: res.typo_message || `Did you mean "${res.suggested_skill}" instead of "${skillName}"?`,
        });
      } else if (res.success && (res.technical_components?.length || res.achievement_task)) {
        const comps = res.technical_components || [];
        this.skillProposal.set({
          targetExpIdx: expIdx,
          origin: 'skills_tab',
          skill: res.skill || skillName,
          technical_components: comps,
          selected_components: [...comps],
          achievement_task: res.achievement_task || (comps.join(', ') + '.'),
          suggested_category: res.suggested_category || 'frontendArchitecture',
          provider: res.provider || 'auto',
          alsoAddBullet: false,
          research_engine: res.research_engine,
          research_sources: res.research_sources || [],
          web_hints: res.web_hints || [],
        });
      } else {
        this.skillError.set(res.error || 'Could not auto-fill technical components.');
      }
    } catch (err: any) {
      this.skillError.set(err?.message || 'Failed to generate technical components.');
    } finally {
      this.isGeneratingSkillTab.set(false);
    }
  }

  async resolveSkillTypoPrompt(useSuggested: boolean): Promise<void> {
    const prompt = this.skillTypoPrompt();
    if (!prompt) return;
    const chosenSkill = useSuggested ? prompt.suggested_skill : prompt.entered_skill;
    const expIdx = prompt.targetExpIdx;
    const mode = prompt.mode;
    this.skillTypoPrompt.set(null);

    if (mode === 'manual_company') {
      this.commitManualCompanySkills(expIdx, [chosenSkill]);
      this.companySkillInputs[expIdx] = '';
      return;
    }

    if (this.editMode() === 'skills') {
      this.skillTabInput.set(chosenSkill);
      await this.autoFillFromSkillTab(chosenSkill, true);
    } else {
      this.companySkillInputs[expIdx] = chosenSkill;
      await this.autoFillCompanySkill(expIdx, chosenSkill, true);
    }
  }

  discardSkillTypoPrompt(): void {
    this.skillTypoPrompt.set(null);
  }

  toggleProposalComponent(comp: string): void {
    const prop = this.skillProposal();
    if (!prop) return;
    const exists = prop.selected_components.includes(comp);
    const next = exists
      ? prop.selected_components.filter((c) => c !== comp)
      : [...prop.selected_components, comp];
    this.skillProposal.set({
      ...prop,
      selected_components: next,
      achievement_task: next.length ? `${next.join(', ')}.` : prop.achievement_task,
    });
  }

  isComponentSelected(comp: string): boolean {
    return this.skillProposal()?.selected_components.includes(comp) ?? false;
  }

  confirmSkillProposal(): void {
    const prop = this.skillProposal();
    if (!prop) return;
    const chosenSubSkills = prop.selected_components.length ? prop.selected_components : prop.technical_components;
    const allToAdd = [prop.skill, ...chosenSubSkills].filter((s) => s && s.trim().length > 0);
    const exp = this.formData.experience?.[prop.targetExpIdx];
    if (exp) {
      if (!exp.technologies) exp.technologies = [];
      const existingTechLow = new Set(exp.technologies.map((t) => t.toLowerCase()));
      for (const item of allToAdd) {
        if (!existingTechLow.has(item.toLowerCase())) {
          exp.technologies.push(item);
          existingTechLow.add(item.toLowerCase());
        }
      }
      if (!exp.skill_descriptions) exp.skill_descriptions = {};
      exp.skill_descriptions[prop.skill] = chosenSubSkills.length
        ? chosenSubSkills.join(', ')
        : prop.achievement_task;

      if (prop.alsoAddBullet) {
        if (!exp.highlights) exp.highlights = [];
        const cleanTask = (prop.achievement_task || '').trim();
        if (cleanTask && !exp.highlights.some((h) => h.trim().toLowerCase() === cleanTask.toLowerCase())) {
          exp.highlights = exp.highlights.filter((h) => h.trim().length > 0);
          exp.highlights.push(cleanTask);
        }
      }
    }

    // Ensure parent skill AND confirmed ATS quick-pointer sub-skills exist in global skills taxonomy
    if (!this.formData.skills) this.formData.skills = {};
    const targetCat = prop.suggested_category || this.skillCategories[0] || 'frontendArchitecture';
    if (!this.formData.skills[targetCat]) {
      this.formData.skills[targetCat] = [];
    }
    const allSkillsLow = new Set(
      Object.values(this.formData.skills)
        .flat()
        .map((s) => s.toLowerCase())
    );
    for (const item of allToAdd) {
      if (!allSkillsLow.has(item.toLowerCase())) {
        this.formData.skills[targetCat].push(item);
        allSkillsLow.add(item.toLowerCase());
      }
    }

    if (this.companySkillInputs[prop.targetExpIdx]) {
      this.companySkillInputs[prop.targetExpIdx] = '';
    }
    this.skillTabInput.set('');
    this.skillProposal.set(null);
    this.markDirty();
  }

  discardSkillProposal(): void {
    this.skillProposal.set(null);
  }

  // --- Education / Projects / Global Skills Taxonomy ---
  addProject(): void {
    if (!this.formData.projects) this.formData.projects = [];
    this.formData.projects.unshift({ name: '', description: '', technologies: [] });
    this.markDirty();
  }

  removeProject(index: number): void {
    if (this.formData.projects && index >= 0 && index < this.formData.projects.length) {
      this.formData.projects.splice(index, 1);
      this.markDirty();
    }
  }

  addEducation(): void {
    if (!this.formData.education) this.formData.education = [];
    this.formData.education.unshift({ degree: '', institution: '', period: '' });
    this.markDirty();
  }

  removeEducation(index: number): void {
    if (this.formData.education && index >= 0 && index < this.formData.education.length) {
      this.formData.education.splice(index, 1);
      this.markDirty();
    }
  }

  trackByIndex(index: number): number {
    return index;
  }

  get skillCategories(): string[] {
    return Object.keys(this.formData.skills || {});
  }

  addSkillCategory(): void {
    const clean = this.newCategoryName.trim();
    if (!clean) return;
    if (!this.formData.skills) this.formData.skills = {};
    if (!Object.prototype.hasOwnProperty.call(this.formData.skills, clean)) {
      this.formData.skills[clean] = [];
    }
    this.newCategoryName = '';
    this.markDirty();
  }

  removeSkillCategory(category: string): void {
    if (this.formData.skills && Object.prototype.hasOwnProperty.call(this.formData.skills, category)) {
      delete this.formData.skills[category];
      delete this.newSkillInputs[category];
      if (this.editingSkill?.category === category) this.editingSkill = null;
      this.markDirty();
    }
  }

  renameSkillCategory(oldName: string, event: Event): void {
    const input = event.target as HTMLInputElement;
    const newName = (input.value || '').trim();
    if (!newName || newName === oldName || !this.formData.skills || Object.prototype.hasOwnProperty.call(this.formData.skills, newName)) {
      input.value = oldName;
      return;
    }
    const rebuilt: Record<string, string[]> = {};
    for (const [k, v] of Object.entries(this.formData.skills)) {
      rebuilt[k === oldName ? newName : k] = v;
    }
    this.formData.skills = rebuilt;
    if (this.newSkillInputs[oldName] !== undefined) {
      this.newSkillInputs[newName] = this.newSkillInputs[oldName];
      delete this.newSkillInputs[oldName];
    }
    if (this.editingSkill?.category === oldName) {
      this.editingSkill.category = newName;
    }
    this.markDirty();
  }

  addSkillToCategory(category: string): void {
    const raw = (this.newSkillInputs[category] || '').trim();
    if (!raw) return;
    if (!this.formData.skills) this.formData.skills = {};
    if (!this.formData.skills[category]) this.formData.skills[category] = [];
    const existingLow = new Set(this.formData.skills[category].map((s) => s.trim().toLowerCase()));
    for (const part of raw.split(',').map((s) => s.trim()).filter(Boolean)) {
      if (!existingLow.has(part.toLowerCase())) {
        this.formData.skills[category].push(part);
        existingLow.add(part.toLowerCase());
      }
    }
    this.newSkillInputs[category] = '';
    this.markDirty();
  }

  removeSkillFromCategory(category: string, index: number): void {
    const list = this.formData.skills?.[category];
    if (list && index >= 0 && index < list.length) {
      list.splice(index, 1);
      this.markDirty();
    }
    if (this.editingSkill?.category === category && this.editingSkill?.index === index) {
      this.editingSkill = null;
    }
  }

  startEditSkill(category: string, index: number): void {
    const current = this.formData.skills?.[category]?.[index];
    if (current !== undefined) {
      this.editingSkill = { category, index, value: current };
    }
  }

  commitEditSkill(): void {
    if (!this.editingSkill) return;
    const { category, index, value } = this.editingSkill;
    const trimmed = value.trim();
    const list = this.formData.skills?.[category];
    if (list && index >= 0 && index < list.length) {
      if (trimmed) list[index] = trimmed;
      else list.splice(index, 1);
      this.markDirty();
    }
    this.editingSkill = null;
  }

  cancelEditSkill(): void {
    this.editingSkill = null;
  }

  private flushPendingSkills(): void {
    this.commitEditSkill();
    for (const cat of this.skillCategories) {
      if ((this.newSkillInputs[cat] || '').trim()) {
        this.addSkillToCategory(cat);
      }
    }
    if (this.newCategoryName.trim()) {
      this.addSkillCategory();
    }
  }

  get rawTextWordCount(): number {
    if (!this.formData.raw_text) return 0;
    return this.formData.raw_text.trim().split(/\s+/).filter(Boolean).length;
  }

  get rawTextCharCount(): number {
    return (this.formData.raw_text || '').length;
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    event.stopPropagation();
    this.isDragOver.set(true);
  }

  onDragLeave(event: DragEvent): void {
    event.preventDefault();
    event.stopPropagation();
    this.isDragOver.set(false);
  }

  async onDrop(event: DragEvent): Promise<void> {
    event.preventDefault();
    event.stopPropagation();
    this.isDragOver.set(false);
    if (event.dataTransfer?.files?.length) {
      await this.handleFile(event.dataTransfer.files[0]);
    }
  }

  async onFileSelected(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    if (input.files?.length) {
      await this.handleFile(input.files[0]);
      input.value = '';
    }
  }

  async handleFile(file: File): Promise<void> {
    this.isUploading.set(true);
    this.uploadMessage.set(`Uploading and analyzing ${file.name}...`);
    this.uploadIsError.set(false);

    const result = await this.resumeService.uploadResumeFile(file, false);
    this.isUploading.set(false);

    if (result.success && result.resume) {
      this.syncFromBase(result.resume);
      this.uploadMetadata.set(result.metadata);
      const meta = result.metadata || {};
      const expCount = result.resume.experience?.length || 0;
      const eduCount = result.resume.education?.length || 0;
      const skillCount = Object.values(result.resume.skills || {}).flat().length;
      this.uploadMessage.set(
        `Extracted from ${meta.filename || file.name}: ${expCount} roles, ${eduCount} degrees, ${skillCount} skills (${meta.word_count || 0} words). Review & Save below.`
      );
      this.uploadIsError.set(false);
      this.editMode.set('form');
      this.markDirty();
    } else {
      this.uploadMessage.set(result.error || 'Failed to extract resume content.');
      this.uploadIsError.set(true);
    }
  }

  onSwitchMode(mode: 'form' | 'skills' | 'raw' | 'json'): void {
    if (this.editMode() === 'json' && mode !== 'json') {
      try {
        this.formData = JSON.parse(this.rawJson);
        this.jsonError.set(null);
      } catch (e: any) {
        this.jsonError.set(`Invalid JSON syntax: ${e.message}`);
        return;
      }
    } else if (mode === 'json') {
      this.rawJson = JSON.stringify(this.formData, null, 2);
    }
    this.editMode.set(mode);
  }

  async onReset(): Promise<void> {
    if (confirm('Reset Ground Truth to default baseline profile?')) {
      await this.resumeService.resetBaseResume();
      const base = this.resumeService.baseResume();
      if (base) this.syncFromBase(base);
      this.isDirty.set(false);
      this.saveSuccessMessage.set('Reset to baseline profile.');
    }
  }

  async onSave(): Promise<void> {
    this.isSaving.set(true);
    this.saveSuccessMessage.set(null);
    try {
      let dataToSave: ResumeData;
      if (this.editMode() === 'json') {
        dataToSave = JSON.parse(this.rawJson);
      } else {
        this.flushPendingSkills();
        dataToSave = this.formData;
      }
      await this.resumeService.saveBaseResume(dataToSave);
      this.rawJson = JSON.stringify(dataToSave, null, 2);
      this.isDirty.set(false);
      this.jsonError.set(null);
      this.saveSuccessMessage.set('Source of Truth saved and synced with AI Generator.');
    } catch (e: any) {
      this.jsonError.set(`Invalid JSON: ${e.message}`);
    } finally {
      this.isSaving.set(false);
    }
  }
}
