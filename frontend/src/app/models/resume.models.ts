export interface Availability {
  status?: string;
  target?: string;
  note?: string;
}

export interface ExperienceItem {
  role: string;
  company: string;
  period: string;
  location?: string;
  highlights: string[];
  scope?: string;
  technologies?: string[];
}

export interface EducationItem {
  degree: string;
  institution: string;
  period: string;
}

export interface ProjectItem {
  name: string;
  description: string;
  technologies?: string[];
  role?: string;
  period?: string;
  url?: string;
}

export interface CertificationItem {
  name: string;
  issuer: string;
  year?: string;
  date?: string;
  credential_id?: string;
  url?: string;
}

export interface ResumeData {
  name: string;
  title: string;
  tagline?: string;
  location?: string;
  email?: string;
  phone?: string;
  linkedin?: string;
  github?: string;
  portfolio?: string;
  summary: string;
  availability?: Availability;
  experience: ExperienceItem[];
  education: EducationItem[];
  skills: Record<string, string[]>;
  projects?: ProjectItem[];
  certifications?: CertificationItem[];
  publications?: string[];
  document_type?: 'resume' | 'cv';
  target_role?: string;
  target_company?: string;
  why_company?: string;
  why_fit?: string;
  company_research?: any;
  raw_text?: string;
  additional_sections?: Record<string, any>;
}


export interface HumanGuidance {
  strategy: 'transferable' | 'strict' | 'strict_factual';
  notes?: string;
  candidate_notes?: string;
  confirmed_proceed?: boolean;
}

export interface JobInput {
  job_description?: string;
  linkedin_url?: string;
  target_title?: string;
  document_type?: 'resume' | 'cv';
  strict_one_page?: boolean;
  human_guidance?: HumanGuidance;
}


export interface LLMConfig {
  provider: 'auto' | 'ollama' | 'openai' | 'huggingface' | 'heuristic';
  model_name?: string;
  api_key?: string;
  base_url?: string;
  temperature: number;
}

export interface AlignmentAuditItem {
  check: string;
  status: 'PASSED' | 'WARNING' | 'FAILED';
  details: string;
}

export interface AlignmentReport {
  match_score: number;
  is_low_match?: boolean;
  target_role: string;
  direct_matches: string[];
  transferable_skills: string[];
  unmatched_skills: string[];
  alignment_strategy: string;
  anti_hallucination_audit: AlignmentAuditItem[];
  overall_status: 'PASSED' | 'REJECTED';
}

export interface PreflightReport {
  match_score: number;
  is_low_match: boolean;
  target_role: string;
  direct_matches: string[];
  unmatched_skills: string[];
  transferable_skills: string[];
  message: string;
}

export interface ThoughtLog {
  step: string;
  content: string;
  timestamp: string;
}

export type GeneratorStep = 'idle' | 'analysis' | 'research' | 'audit' | 'synthesis' | 'verification' | 'done';

export interface ResumeTemplate {
  id: string;
  name: string;
  description: string;
  is_default: boolean;
}

export interface TemplateConfig {
  template_id: string;
  primary_color: string;
  accent_color: string;
  text_color: string;
  font_family: string;
  font_size: string;
  line_height: string;
  density: 'compact' | 'normal' | 'comfortable';
  header_layout: 'left' | 'center' | 'split';
  show_tagline: boolean;
  show_icons: boolean;
  show_projects: boolean;
  show_certifications: boolean;
  show_education: boolean;
  strict_one_page?: boolean;
  custom_css?: string;
}

export interface GenerationHistoryItem {
  id: string;
  timestamp: string;
  created_at_label: string;
  company: string;
  role: string;
  document_type: 'resume' | 'cv';
  template_id: string;
  match_score?: number;
  resume: ResumeData;
  html?: string;
  hiring_note?: string;
}
