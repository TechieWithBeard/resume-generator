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
  skill_descriptions?: Record<string, string>;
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
  target_region?: string;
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
  target_region?: 'auto' | 'us' | 'europe' | 'india' | 'global';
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
  region_status?: 'resolved' | 'ambiguous' | 'unclear';
  target_region?: string;
  candidate_regions?: string[];
  region_source?: string;
  region_reason?: string;
  web_location_clues?: string[];
}

export interface ThoughtLog {
  step: string;
  content: string;
  timestamp: string;
}

export type GeneratorStep = 'idle' | 'analysis' | 'research' | 'audit' | 'synthesis' | 'verification' | 'screening' | 'done';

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

export interface TokenExecutionRecord {
  id: string;
  timestamp: string;
  operation: string;
  target: string;
  provider: string;
  model: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  token_source: string;
  duration_ms: number;
}

export interface WebTraceSource {
  title: string;
  url: string;
  snippet: string;
}

export interface ContentSafetyReport {
  screened: boolean;
  passed: boolean;
  action: 'clean' | 'sanitized' | 'blocked';
  categories: string[];
  flagged_count: number;
  screener: string;
  duration_ms: number;
  audit_id?: string;
}

export interface WebTraceRecord {
  id: string;
  timestamp: string;
  operation: string;
  engine: string;
  input: {
    query: string;
    mode: string;
    url?: string;
    role?: string;
    company?: string;
  };
  output: {
    source_count: number;
    sources: WebTraceSource[];
    technical_hints: string[];
    summary_preview: string;
  };
  duration_ms: number;
  content_safety?: ContentSafetyReport;
}

export interface ScreeningLogRecord {
  id: string;
  timestamp: string;
  operation: string;
  target: string;
  passed: boolean;
  action: 'clean' | 'sanitized' | 'blocked';
  categories: string[];
  flagged_count: number;
  screener: string;
  duration_ms: number;
}

export interface TokenObservabilitySummary {
  total_executions: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_tokens: number;
  avg_tokens_per_llm_run: number;
  last_execution: TokenExecutionRecord | null;
  executions: TokenExecutionRecord[];
  total_web_traces?: number;
  chrome_web_traces?: number;
  web_traces?: WebTraceRecord[];
  total_screenings?: number;
  safety_flagged_count?: number;
  safety_pass_rate?: number;
  screening_logs?: ScreeningLogRecord[];
}

export interface JobSourceInfo {
  source_id: string;
  display_name: string;
  base_url: string;
  requires_auth: boolean;
  supports_easy_apply: boolean;
  uses_browser_navigator: boolean;
  is_custom: boolean;
  description: string;
  search_url_template?: string;
  has_saved_credentials: boolean;
  username_masked?: string;
}

export interface DiscoveredJobItem {
  id: string;
  source_id: string;
  source_name: string;
  title: string;
  company: string;
  location: string;
  url: string;
  description: string;
  snippet: string;
  easy_apply: boolean;
  remote: boolean;
  posted_at?: string;
  salary?: string;
  tags: string[];
  needs_full_extraction: boolean;
  match_score: number;
  direct_matches: string[];
  missing_skills: string[];
}

export interface PrefilledJobDraft {
  job_description: string;
  target_title: string;
  linkedin_url?: string;
  apply_url?: string;
  company?: string;
}
