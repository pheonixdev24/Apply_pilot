import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import ErrorBox from "../components/ErrorBox";
import { useProfileContext } from "../hooks/profileContext";
import { api } from "../services/api";
import type { WorkerStatus } from "../services/types";

function statusClass(status: string): string {
  if (status === "running") return "ok";
  if (status === "paused") return "warn";
  if (status === "error") return "bad";
  return "idle";
}

export default function AgentControlPage() {
  const { profile } = useProfileContext();
  const [worker, setWorker] = useState<WorkerStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    try {
      setWorker(await api.getAgentStatus());
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load worker status.");
    }
  }

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => {
      void refresh();
    }, 3000);
    return () => window.clearInterval(timer);
  }, []);

  async function runAction(action: () => Promise<WorkerStatus>, message: string) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      setWorker(await action());
      setNotice(message);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Worker action failed.");
    } finally {
      setBusy(false);
    }
  }

  async function runOnce() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.runAgentOnce();
      setWorker(res.worker);
      if (res.result.skipped_reason) {
        setNotice(`Cycle skipped: ${res.result.skipped_reason}`);
      } else {
        setNotice(`Single cycle complete: processed ${res.result.processed} job(s), prepared/submitted ${res.result.applied}.`);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Single cycle failed.");
    } finally {
      setBusy(false);
    }
  }

  async function toggleDryRun() {
    setBusy(true);
    setError(null);
    try {
      const current = await api.getSettings();
      await api.saveSettings({
        ...current,
        dry_run: !current.dry_run,
      });
      await refresh();
      setNotice(!current.dry_run ? "Switched to Dry-Run safety mode." : "Switched to Live Submit mode.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update mode.");
    } finally {
      setBusy(false);
    }
  }

  const isRunning = worker?.status === "running";
  const isPaused = worker?.status === "paused";
  const confirmed = Boolean(profile?.confirmed);

  return (
    <>
      <h1>Agent Control</h1>
      <ErrorBox message={error} />
      {notice && <p className="banner">{notice}</p>}

      <section className="panel">
        <div className="row between" style={{ marginBottom: "0.75rem" }}>
          <div>
            <h2 style={{ marginBottom: "0.25rem" }}>Background Automation Worker</h2>
            <p className="muted" style={{ margin: 0 }}>
              Discovers matching jobs, generates tailored PDF resumes, and auto-fills ATS forms in the background.
            </p>
          </div>
          {worker && <span className={`status ${statusClass(worker.status)}`}>{worker.status.toUpperCase()}</span>}
        </div>

        <div className="row" style={{ marginBottom: "1rem" }}>
          <button
            type="button"
            className="btn primary"
            disabled={busy || !confirmed || isRunning}
            onClick={() => runAction(api.startAgent, "Background worker started.")}
          >
            Start background loop
          </button>
          {isRunning && (
            <button
              type="button"
              className="btn"
              disabled={busy}
              onClick={() => runAction(api.pauseAgent, "Background worker paused.")}
            >
              Pause
            </button>
          )}
          {isPaused && (
            <button
              type="button"
              className="btn primary"
              disabled={busy}
              onClick={() => runAction(api.resumeAgent, "Background worker resumed.")}
            >
              Resume
            </button>
          )}
          <button
            type="button"
            className="btn danger"
            disabled={busy || (!isRunning && !isPaused)}
            onClick={() => runAction(api.stopAgent, "Background worker stopped.")}
          >
            Stop
          </button>
          <button type="button" className="btn" disabled={busy || !confirmed} onClick={runOnce}>
            Run single cycle now
          </button>
        </div>

        {worker && (
          <table className="plain">
            <tbody>
              <tr>
                <th scope="row">Current step</th>
                <td>{worker.current_step || "Idle"}</td>
              </tr>
              <tr>
                <th scope="row">Submission mode</th>
                <td>
                  <div className="row">
                    <span className={`status ${worker.dry_run ? "warn" : "ok"}`}>
                      {worker.dry_run ? "Dry-run (prepares answers + PDF, no external submit)" : "Live auto-submit (Playwright)"}
                    </span>
                    <button type="button" className="btn small" disabled={busy} onClick={toggleDryRun}>
                      Switch to {worker.dry_run ? "Live mode" : "Dry-run mode"}
                    </button>
                  </div>
                </td>
              </tr>
              <tr>
                <th scope="row">Daily quota</th>
                <td>
                  <strong>{worker.applied_today}</strong> / {worker.daily_limit} applications today
                </td>
              </tr>
              <tr>
                <th scope="row">Operating hours</th>
                <td>
                  {worker.operating_hours_start}:00 – {worker.operating_hours_end}:00 (local time)
                </td>
              </tr>
              <tr>
                <th scope="row">Playwright Chromium</th>
                <td>
                  {worker.playwright_ready ? (
                    <span className="status ok">Ready</span>
                  ) : (
                    <span className="status warn">Not detected (run playwright install chromium for live mode)</span>
                  )}
                </td>
              </tr>
              <tr>
                <th scope="row">Cycles completed</th>
                <td>{worker.cycles_completed}</td>
              </tr>
              <tr>
                <th scope="row">Last run</th>
                <td>{worker.last_run_at ? new Date(worker.last_run_at).toLocaleString() : "Never"}</td>
              </tr>
              {worker.last_error && (
                <tr>
                  <th scope="row">Last error</th>
                  <td>
                    <span className="status bad">{worker.last_error}</span>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        )}
      </section>

      <section className="panel">
        <h2>Shortcuts</h2>
        <div className="row">
          <Link className="btn" to="/jobs">
            Inspect Discovered Jobs
          </Link>
          <Link className="btn" to="/applications">
            View Applications
          </Link>
          <Link className="btn" to="/logs">
            Live Activity Logs
          </Link>
          <Link className="btn" to="/settings">
            Configure Limits & AI
          </Link>
        </div>
      </section>
    </>
  );
}
