import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";

import App from "../App";

const DEFAULT_SUMMARY = {
  worker: {
    status: "idle",
    current_step: "Idle",
    last_run_at: null,
    last_error: "",
    cycles_completed: 0,
    applied_today: 0,
    daily_limit: 10,
    dry_run: true,
    playwright_ready: true,
    operating_hours_start: 0,
    operating_hours_end: 23,
  },
  jobs_total: 3,
  jobs_eligible: 2,
  applications_total: 1,
  applications_submitted: 0,
  applications_dry_run: 1,
  applications_needs_attention: 0,
  tailored_resumes_total: 1,
  recent_logs: [],
};

const DEFAULT_SETTINGS = {
  target_roles: "Backend Developer, Python Engineer",
  preferred_locations: "Remote",
  remote_only: true,
  min_match_score: 55,
  daily_limit: 10,
  poll_interval_minutes: 30,
  dry_run: true,
  auto_apply_enabled: true,
  operating_hours_start: 0,
  operating_hours_end: 23,
  greenhouse_boards: "",
  lever_companies: "",
  ashby_companies: "",
  enable_linkedin: true,
  enable_naukri: true,
  auto_verify_sessions: true,
  linkedin_easy_apply_only: true,
  auto_pause_on_gate: true,
  ai_provider: "local",
  ai_model: "",
  has_ai_api_key: false,
  ai_api_key_preview: "",
  ai_base_url: "http://localhost:11434",
  work_authorization: "Authorized to work",
  years_experience: 1,
  linkedin_url: "",
  github_url: "",
  portfolio_url: "",
  updated_at: "2026-12-14T00:00:00Z",
};

function mockApi(profile: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const path = String(url);
      if (path.endsWith("/health")) return new Response(JSON.stringify({ status: "ok" }), { status: 200 });
      if (path.endsWith("/profile")) return new Response(JSON.stringify(profile), { status: 200 });
      if (path.endsWith("/resumes")) return new Response("[]", { status: 200 });
      if (path.endsWith("/dashboard/summary")) return new Response(JSON.stringify(DEFAULT_SUMMARY), { status: 200 });
      if (path.endsWith("/agent/status")) return new Response(JSON.stringify(DEFAULT_SUMMARY.worker), { status: 200 });
      if (path.endsWith("/settings")) return new Response(JSON.stringify(DEFAULT_SETTINGS), { status: 200 });
      if (path.includes("/jobs")) return new Response("[]", { status: 200 });
      if (path.includes("/applications")) return new Response("[]", { status: 200 });
      if (path.includes("/logs")) return new Response("[]", { status: 200 });
      if (path.includes("/platforms")) {
        return new Response(
          JSON.stringify([
            { platform: "linkedin", connected: false, login_in_progress: false, status_note: "Not connected", connected_at: null, last_verified_at: null },
            { platform: "naukri", connected: false, login_in_progress: false, status_note: "Not connected", connected_at: null, last_verified_at: null },
          ]),
          { status: 200 },
        );
      }
      return new Response("{}", { status: 404 });
    }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ApplyPilot shell", () => {
  it("shows all seven navigation sections", async () => {
    mockApi(null);
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );
    const nav = await screen.findByRole("navigation", { name: "Main" });
    for (const label of ["Dashboard", "Agent Control", "My Profile & Resume", "Discovered Jobs", "Applications", "Activity Logs", "Settings"]) {
      expect(nav).toHaveTextContent(label);
    }
  });

  it("warns that onboarding is incomplete when no profile exists", async () => {
    mockApi(null);
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/profile is not confirmed yet/i)).toBeInTheDocument();
  });

  it("renders live dashboard stats and agent status", async () => {
    mockApi(null);
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Background agent/)).toBeInTheDocument();
    expect(await screen.findByText(/Dry-run mode/)).toBeInTheDocument();
    expect(await screen.findByText(/matched above threshold/)).toBeInTheDocument();
  });

  it("walks through the onboarding steps", async () => {
    mockApi(null);
    render(
      <MemoryRouter initialEntries={["/profile"]}>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByLabelText("Full legal name")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Education" }));
    expect(screen.getByLabelText("College or university")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Resume (PDF)" }));
    await waitFor(() => expect(screen.getByLabelText("Upload resume")).toBeInTheDocument());
    await userEvent.click(screen.getByRole("tab", { name: "LinkedIn & Naukri" }));
    expect(await screen.findByText("Platform Access (LinkedIn & Naukri)")).toBeInTheDocument();
  });

  it("renders Agent Control and Settings pages", async () => {
    mockApi(null);
    const { unmount } = render(
      <MemoryRouter initialEntries={["/agent"]}>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Background Automation Worker")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start background loop" })).toBeInTheDocument();
    unmount();

    render(
      <MemoryRouter initialEntries={["/settings"]}>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Hybrid AI Engine (Zero Cost Default)")).toBeInTheDocument();
    expect(screen.getByLabelText("Target Roles (comma-separated)")).toBeInTheDocument();
  });
});
