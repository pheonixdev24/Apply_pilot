import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import ErrorBox from "../components/ErrorBox";
import { useProfileContext } from "../hooks/profileContext";
import { api } from "../services/api";
import type { DashboardSummary } from "../services/types";

function workerBadgeClass(status: string): string {
  if (status === "running") return "ok";
  if (status === "paused") return "warn";
  if (status === "error") return "bad";
  return "idle";
}

export default function DashboardPage() {
  const { profile, loading } = useProfileContext();
  const [backend, setBackend] = useState<"checking" | "up" | "down">("checking");
  const [resumeCount, setResumeCount] = useState<number | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadDashboard() {
    try {
      await api.health();
      setBackend("up");
      const [resumes, dash] = await Promise.all([api.listResumes(), api.getDashboardSummary()]);
      setResumeCount(resumes.length);
      setSummary(dash);
      setError(null);
    } catch {
      setBackend("down");
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  async function runOneCycle() {
    setBusy(true);
    setError(null);
    try {
      await api.runAgentOnce();
      await loadDashboard();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to run cycle.");
    } finally {
      setBusy(false);
    }
  }

  const interventions: string[] = [];
  if (backend === "down") interventions.push("The backend is not reachable. Start it with uvicorn on port 8000.");
  if (!loading && !profile?.confirmed) interventions.push("Confirm your professional profile to finish onboarding.");
  if (resumeCount === 0) interventions.push("Upload your resume so its contents can be used for matching and tailoring.");
  if (summary && summary.applications_needs_attention > 0) {
    interventions.push(
      `${summary.applications_needs_attention} application(s) paused for your attention (CAPTCHA, login, or custom questions).`
    );
  }
  if (summary?.worker.last_error) {
    interventions.push(`Worker notice: ${summary.worker.last_error}`);
  }

  return (
    <>
      <div className="row between" style={{ marginBottom: "0.75rem" }}>
        <h1>Dashboard</h1>
        <div className="row">
          <button
            type="button"
            className="btn primary"
            disabled={busy || !profile?.confirmed || backend !== "up"}
            onClick={runOneCycle}
          >
            {busy ? "Running cycle..." : "Run one bot cycle"}
          </button>
          <Link className="btn" to="/agent">
            Agent Control
          </Link>
        </div>
      </div>

      <ErrorBox message={error} />

      <section className="panel">
        <h2>System status</h2>
        <table className="plain">
          <tbody>
            <tr>
              <th scope="row">Backend API</th>
              <td>
                {backend === "checking" && <span className="status idle">Checking</span>}
                {backend === "up" && <span className="status ok">Running</span>}
                {backend === "down" && <span className="status bad">Unreachable</span>}
              </td>
            </tr>
            <tr>
              <th scope="row">Profile</th>
              <td>
                {profile?.confirmed ? <span className="status ok">Confirmed</span> : <span className="status warn">Not confirmed</span>}
              </td>
            </tr>
            <tr>
              <th scope="row">Resumes uploaded</th>
              <td>{resumeCount ?? "Unknown"}</td>
            </tr>
            <tr>
              <th scope="row">Background agent</th>
              <td>
                {summary ? (
                  <>
                    <span className={`status ${workerBadgeClass(summary.worker.status)}`}>{summary.worker.status}</span>{" "}
                    <span className="muted">
                      ({summary.worker.dry_run ? "Dry-run mode" : "Live submit mode"} — {summary.worker.applied_today}/
                      {summary.worker.daily_limit} today)
                    </span>
                  </>
                ) : (
                  <span className="status idle">Checking</span>
                )}
              </td>
            </tr>
            <tr>
              <th scope="row">Jobs discovered</th>
              <td>
                {summary ? (
                  <>
                    <strong>{summary.jobs_total}</strong> total ({summary.jobs_eligible} matched above threshold)
                  </>
                ) : (
                  "Unknown"
                )}
              </td>
            </tr>
            <tr>
              <th scope="row">Tailored resumes generated</th>
              <td>{summary ? summary.tailored_resumes_total : "Unknown"}</td>
            </tr>
            <tr>
              <th scope="row">Applications</th>
              <td>
                {summary ? (
                  <>
                    <strong>{summary.applications_submitted}</strong> submitted ·{" "}
                    <strong>{summary.applications_dry_run}</strong> dry-run ·{" "}
                    <strong>{summary.applications_needs_attention}</strong> needs attention
                  </>
                ) : (
                  "Unknown"
                )}
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section className="panel">
        <h2>Needs your attention</h2>
        {interventions.length === 0 ? (
          <p className="muted">Nothing is waiting for you.</p>
        ) : (
          <ul>
            {interventions.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        )}
        <div className="row">
          {!profile?.confirmed && (
            <Link className="btn primary" to="/profile">
              Go to onboarding
            </Link>
          )}
          {summary && summary.applications_needs_attention > 0 && (
            <Link className="btn" to="/applications">
              Review applications
            </Link>
          )}
        </div>
      </section>

      {summary && summary.recent_logs.length > 0 && (
        <section className="panel">
          <div className="row between" style={{ marginBottom: "0.5rem" }}>
            <h2>Recent activity</h2>
            <Link to="/logs">View all logs</Link>
          </div>
          <table className="plain">
            <tbody>
              {summary.recent_logs.map((entry) => (
                <tr key={entry.id}>
                  <td style={{ width: "90px" }}>
                    <span className={`status ${entry.level === "error" ? "bad" : entry.level === "warning" ? "warn" : entry.level === "success" ? "ok" : "idle"}`}>
                      {entry.level}
                    </span>
                  </td>
                  <td className="mono" style={{ width: "160px" }}>
                    {entry.event}
                  </td>
                  <td>{entry.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </>
  );
}
