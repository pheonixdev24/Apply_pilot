export interface Education {
  institution: string;
  degree: string;
  specialization: string;
  graduation_year: number | null;
  notes: string;
}

export interface Skill {
  name: string;
  category: string;
}

export interface Experience {
  company: string;
  title: string;
  kind: "job" | "internship";
  start_date: string;
  end_date: string;
  description: string;
}

export interface Project {
  name: string;
  description: string;
  technologies: string;
  url: string;
}

export interface ProfileDraft {
  full_name: string;
  email: string;
  phone: string;
  city: string;
  state: string;
  country: string;
  educations: Education[];
  skills: Skill[];
  experiences: Experience[];
  projects: Project[];
}

export interface Profile extends ProfileDraft {
  id: number;
  confirmed: boolean;
  confirmed_at: string | null;
}

export interface Resume {
  id: number;
  original_filename: string;
  file_type: string;
  size_bytes: number;
  uploaded_at: string;
}

export interface Extraction {
  resume_id: number;
  emails: string[];
  phones: string[];
  sections: Record<string, string>;
  detected_skills: Skill[];
  raw_text: string;
  warnings: string[];
}

export type AiProvider = "local" | "ollama" | "gemini" | "openai_compatible";

export interface BotSettingsBase {
  target_roles: string;
  preferred_locations: string;
  remote_only: boolean;
  min_match_score: number;
  daily_limit: number;
  poll_interval_minutes: number;
  dry_run: boolean;
  auto_apply_enabled: boolean;
  operating_hours_start: number;
  operating_hours_end: number;
  greenhouse_boards: string;
  lever_companies: string;
  ashby_companies: string;
  enable_linkedin: boolean;
  enable_naukri: boolean;
  auto_verify_sessions: boolean;
  linkedin_easy_apply_only: boolean;
  auto_pause_on_gate: boolean;
  ai_provider: AiProvider;
  ai_model: string;
  ai_base_url: string;
  work_authorization: string;
  years_experience: number;
  linkedin_url: string;
  github_url: string;
  portfolio_url: string;
}

export interface BotSettingsIn extends BotSettingsBase {
  ai_api_key?: string | null;
}

export interface BotSettings extends BotSettingsBase {
  has_ai_api_key: boolean;
  ai_api_key_preview: string;
  updated_at: string;
}

export interface TailoredResume {
  id: number;
  job_id: number;
  base_resume_id: number | null;
  filename: string;
  summary_text: string;
  highlighted_skills: string[];
  cover_note: string;
  tailoring_notes: string;
  ai_provider_used: string;
  created_at: string;
}

export interface Job {
  id: number;
  external_id: string;
  source: string;
  ats_type: string;
  title: string;
  company: string;
  location: string;
  remote: boolean;
  url: string;
  apply_url: string;
  description: string;
  tags: string[];
  salary: string;
  match_score: number;
  matched_skills: string[];
  missing_skills: string[];
  match_summary: string;
  status: string;
  posted_at: string;
  discovered_at: string;
  latest_tailored_resume: TailoredResume | null;
}

export interface ManualJobIn {
  title: string;
  company: string;
  location: string;
  remote: boolean;
  url: string;
  apply_url: string;
  description: string;
  salary: string;
}

export interface DiscoverResult {
  discovered: number;
  updated: number;
  sources_checked: string[];
  errors: string[];
}

export interface Application {
  id: number;
  job_id: number;
  job_title: string;
  company: string;
  apply_url: string;
  tailored_resume_id: number | null;
  tailored_resume_filename: string | null;
  status: string;
  ats_type: string;
  mode: string;
  answers: Record<string, string>;
  screenshot_path: string;
  error_message: string;
  submitted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkerStatus {
  status: string;
  current_step: string;
  last_run_at: string | null;
  last_error: string;
  cycles_completed: number;
  applied_today: number;
  daily_limit: number;
  dry_run: boolean;
  playwright_ready: boolean;
  operating_hours_start: number;
  operating_hours_end: number;
}

export interface ActivityLog {
  id: number;
  level: string;
  event: string;
  message: string;
  job_id: number | null;
  created_at: string;
}

export interface DashboardSummary {
  worker: WorkerStatus;
  jobs_total: number;
  jobs_eligible: number;
  applications_total: number;
  applications_submitted: number;
  applications_dry_run: number;
  applications_needs_attention: number;
  tailored_resumes_total: number;
  recent_logs: ActivityLog[];
}

export interface AiTestResult {
  ok: boolean;
  provider: string;
  message: string;
}

export interface PlatformSession {
  platform: "linkedin" | "naukri";
  connected: boolean;
  login_in_progress: boolean;
  status_note: string;
  connected_at: string | null;
  last_verified_at: string | null;
}
