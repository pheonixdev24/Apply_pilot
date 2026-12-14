import { useEffect, useState } from "react";

import ErrorBox from "../components/ErrorBox";
import { api } from "../services/api";
import type { Application } from "../services/types";

function appStatusClass(status: string): string {
  if (status === "submitted") return "ok";
  if (status === "dry_run" || status === "needs_attention") return "warn";
  if (status === "failed") return "bad";
  return "idle";
}

export default function ApplicationsPage() {
  const [applications, setApplications] = useState<Application[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  async function loadApplications() {
    setLoading(true);
    try {
      setApplications(await api.listApplications(statusFilter || undefined));
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to load applications.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadApplications();
  }, [statusFilter]);

  async function retryLive(jobId: number, appId: number) {
    setBusyId(appId);
    setError(null);
    try {
      await api.applyJob(jobId, false);
      await loadApplications();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Retry failed.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      <div className="row between" style={{ marginBottom: "0.75rem" }}>
        <h1>Applications</h1>
        <div className="row">
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} aria-label="Filter by status">
            <option value="">All statuses</option>
            <option value="submitted">Submitted</option>
            <option value="dry_run">Dry-run</option>
            <option value="needs_attention">Needs attention</option>
            <option value="failed">Failed</option>
          </select>
          <button type="button" className="btn" onClick={() => void loadApplications()}>
            Refresh
          </button>
        </div>
      </div>

      <ErrorBox message={error} />

      {loading ? (
        <p className="muted">Loading applications...</p>
      ) : applications.length === 0 ? (
        <section className="panel">
          <p className="muted">
            No applications recorded yet. Start the background worker in Agent Control or run a Dry-Run from Discovered Jobs.
          </p>
        </section>
      ) : (
        applications.map((item) => (
          <article className="panel" key={item.id}>
            <div className="row between" style={{ marginBottom: "0.4rem" }}>
              <div>
                <h2 style={{ marginBottom: "0.15rem" }}>
                  {item.job_title} <span className="muted">— {item.company}</span>
                </h2>
                <div className="muted" style={{ fontSize: "0.88rem" }}>
                  ATS: <span className="mono">{item.ats_type}</span> · Mode: <span className="mono">{item.mode}</span> · Updated:{" "}
                  {new Date(item.updated_at).toLocaleString()}
                </div>
              </div>
              <span className={`status ${appStatusClass(item.status)}`}>{item.status}</span>
            </div>

            {item.error_message && (
              <div className="error-box" style={{ marginBottom: "0.6rem" }}>
                {item.error_message}
              </div>
            )}

            <div className="row">
              {item.tailored_resume_filename && (
                <a
                  className="btn small"
                  href={`/api/jobs/${item.job_id}/tailored-resume/download`}
                  target="_blank"
                  rel="noreferrer"
                >
                  Download Tailored PDF
                </a>
              )}
              {item.screenshot_path && (
                <a
                  className="btn small"
                  href={`/api/applications/${item.id}/screenshot`}
                  target="_blank"
                  rel="noreferrer"
                >
                  View Screenshot
                </a>
              )}
              {item.apply_url && (
                <a className="btn small" href={item.apply_url} target="_blank" rel="noreferrer">
                  Open Application Page
                </a>
              )}
              {item.status !== "submitted" && (
                <button
                  type="button"
                  className="btn small primary"
                  disabled={busyId === item.id}
                  onClick={() => retryLive(item.job_id, item.id)}
                >
                  {busyId === item.id ? "Submitting..." : "Submit Live Now"}
                </button>
              )}
              <button
                type="button"
                className="btn small"
                onClick={() => setExpandedId(expandedId === item.id ? null : item.id)}
              >
                {expandedId === item.id ? "Hide Prepared Answers" : "View Prepared Answers"}
              </button>
            </div>

            {expandedId === item.id && (
              <pre className="raw" style={{ marginTop: "0.75rem" }}>
                {JSON.stringify(item.answers, null, 2)}
              </pre>
            )}
          </article>
        ))
      )}
    </>
  );
}
