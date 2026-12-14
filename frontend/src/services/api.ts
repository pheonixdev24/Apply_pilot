import type {
  ActivityLog,
  AiTestResult,
  Application,
  BotSettings,
  BotSettingsIn,
  DashboardSummary,
  DiscoverResult,
  Extraction,
  Job,
  ManualJobIn,
  PlatformSession,
  Profile,
  ProfileDraft,
  Resume,
  TailoredResume,
  WorkerStatus,
} from "./types";

export class ApiError extends Error {
  details: string[];

  constructor(message: string, details: string[] = []) {
    super(message);
    this.details = details;
  }
}

function describeDetail(detail: unknown): string[] {
  if (typeof detail === "string") return [detail];
  if (Array.isArray(detail)) {
    return detail.map((item) =>
      typeof item === "string" ? item : `${item?.loc?.slice(1).join(".") ?? "field"}: ${item?.msg ?? "invalid"}`
    );
  }
  return [];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new ApiError("Cannot reach the ApplyPilot backend. Start it with uvicorn on port 8000.");
  }
  if (!response.ok) {
    let details: string[] = [];
    try {
      details = describeDetail((await response.json()).detail);
    } catch {
      details = [];
    }
    throw new ApiError(details[0] ?? `Request failed (${response.status}).`, details);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const jsonHeaders = { "Content-Type": "application/json" };

export const api = {
  health: () => request<{ status: string }>("/health"),
  getProfile: () => request<Profile | null>("/profile"),
  saveProfile: (draft: ProfileDraft) =>
    request<Profile>("/profile", { method: "PUT", headers: jsonHeaders, body: JSON.stringify(draft) }),
  confirmProfile: () => request<Profile>("/profile/confirm", { method: "POST" }),
  deleteProfile: () => request<void>("/profile", { method: "DELETE" }),
  listResumes: () => request<Resume[]>("/resumes"),
  uploadResume: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Resume>("/resumes", { method: "POST", body: form });
  },
  getExtraction: (id: number) => request<Extraction>(`/resumes/${id}/extraction`),
  deleteResume: (id: number) => request<void>(`/resumes/${id}`, { method: "DELETE" }),

  // Settings & AI
  getSettings: () => request<BotSettings>("/settings"),
  saveSettings: (data: BotSettingsIn) =>
    request<BotSettings>("/settings", { method: "PUT", headers: jsonHeaders, body: JSON.stringify(data) }),
  testAi: () => request<AiTestResult>("/settings/test-ai", { method: "POST" }),
  resetBotData: () => request<void>("/settings/reset-bot-data", { method: "POST" }),

  // Jobs & Tailoring
  listJobs: (params?: { status?: string; source?: string; min_score?: number; search?: string }) => {
    const query = new URLSearchParams();
    if (params?.status) query.set("status", params.status);
    if (params?.source) query.set("source", params.source);
    if (params?.min_score !== undefined) query.set("min_score", String(params.min_score));
    if (params?.search) query.set("search", params.search);
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return request<Job[]>(`/jobs${suffix}`);
  },
  discoverJobs: () => request<DiscoverResult>("/jobs/discover", { method: "POST" }),
  importJob: (data: ManualJobIn) =>
    request<Job>("/jobs/import", { method: "POST", headers: jsonHeaders, body: JSON.stringify(data) }),
  rescoreJobs: () => request<{ rescored: number }>("/jobs/rescore", { method: "POST" }),
  tailorJob: (jobId: number) => request<TailoredResume>(`/jobs/${jobId}/tailor`, { method: "POST" }),
  applyJob: (jobId: number, dryRun?: boolean) => {
    const suffix = dryRun === undefined ? "" : `?dry_run=${dryRun}`;
    return request<Application>(`/jobs/${jobId}/apply${suffix}`, { method: "POST" });
  },
  skipJob: (jobId: number) => request<Job>(`/jobs/${jobId}/skip`, { method: "POST" }),

  // Applications
  listApplications: (status?: string) =>
    request<Application[]>(status ? `/applications?status=${encodeURIComponent(status)}` : "/applications"),

  // Agent Control & Logs & Dashboard
  getAgentStatus: () => request<WorkerStatus>("/agent/status"),
  startAgent: () => request<WorkerStatus>("/agent/start", { method: "POST" }),
  pauseAgent: () => request<WorkerStatus>("/agent/pause", { method: "POST" }),
  resumeAgent: () => request<WorkerStatus>("/agent/resume", { method: "POST" }),
  stopAgent: () => request<WorkerStatus>("/agent/stop", { method: "POST" }),
  runAgentOnce: () =>
    request<{ result: { processed: number; applied: number; skipped_reason: string }; worker: WorkerStatus }>(
      "/agent/run-once",
      { method: "POST" }
    ),
  listLogs: (level?: string, limit = 150) => {
    const query = new URLSearchParams({ limit: String(limit) });
    if (level) query.set("level", level);
    return request<ActivityLog[]>(`/logs?${query.toString()}`);
  },
  clearLogs: () => request<void>("/logs", { method: "DELETE" }),
  getDashboardSummary: () => request<DashboardSummary>("/dashboard/summary"),

  // Platform sessions
  listPlatforms: () => request<PlatformSession[]>("/platforms"),
  connectPlatform: (platform: "linkedin" | "naukri") =>
    request<PlatformSession>(`/platforms/${platform}/connect`, { method: "POST" }),
  verifyPlatform: (platform: "linkedin" | "naukri") =>
    request<PlatformSession>(`/platforms/${platform}/verify`, { method: "POST" }),
  disconnectPlatform: (platform: "linkedin" | "naukri") =>
    request<PlatformSession>(`/platforms/${platform}/disconnect`, { method: "POST" }),
};
