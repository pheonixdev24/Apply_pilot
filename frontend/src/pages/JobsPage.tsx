import { FormEvent, useEffect, useState } from "react";

import ErrorBox from "../components/ErrorBox";
import { useProfileContext } from "../hooks/profileContext";
import { api } from "../services/api";
import type { DiscoverResult, Job } from "../services/types";

function scoreClass(score: number): string {
  if (score >= 70) return "ok";
  if (score >= 45) return "warn";
  return "bad";
}

export default function JobsPage() {
  const { profile } = useProfileContext();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [busyJobId, setBusyJobId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [statusFilter, setStatusFilter] = useState("");
  const [showAddForm, setShowAddForm] = useState(false);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const [manualTitle, setManualTitle] = useState("");
  const [manualCompany, setManualCompany] = useState("");
  const [manualLocation, setManualLocation] = useState("Remote");
  const [manualApplyUrl, setManualApplyUrl] = useState("");
  const [manualDescription, setManualDescription] = useState("");

  async function loadJobs() {
    setLoading(true);
    try {
      const items = await api.listJobs({
        min_score: minScore,
        status: statusFilter || undefined,
        search: search || undefined,
      });
      setJobs(items);
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to load jobs.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadJobs();
  }, [minScore, statusFilter]);

  async function discoverNow() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res: DiscoverResult = await api.discoverJobs();
      setNotice(
        `Checked ${res.sources_checked.join(", ")}: ${res.discovered} new job(s), ${res.updated} updated.` +
          (res.errors.length ? ` Warnings: ${res.errors.join("; ")}` : "")
      );
      await loadJobs();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Discovery failed.");
    } finally {
      setBusy(false);
    }
  }

  async function importManual(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await api.importJob({
        title: manualTitle,
        company: manualCompany || "Company",
        location: manualLocation || "Remote",
        remote: manualLocation.toLowerCase().includes("remote"),
        url: manualApplyUrl,
        apply_url: manualApplyUrl,
        description: manualDescription,
        salary: "",
      });
      setManualTitle("");
      setManualCompany("");
      setManualApplyUrl("");
      setManualDescription("");
      setShowAddForm(false);
      setNotice(`Added "${created.title}" with match score ${created.match_score}%.`);
      await loadJobs();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not import job.");
    } finally {
      setBusy(false);
    }
  }

  async function handleTailor(jobId: number) {
    setBusyJobId(jobId);
    setError(null);
    try {
      await api.tailorJob(jobId);
      setNotice("Tailored PDF resume generated.");
      await loadJobs();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to tailor resume.");
    } finally {
      setBusyJobId(null);
    }
  }

  async function handleApply(jobId: number, dryRun?: boolean) {
    setBusyJobId(jobId);
    setError(null);
    try {
      const app = await api.applyJob(jobId, dryRun);
      setNotice(`Application status for "${app.job_title}": ${app.status}${app.error_message ? ` — ${app.error_message}` : ""}`);
      await loadJobs();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to apply.");
    } finally {
      setBusyJobId(null);
    }
  }

  async function handleSkip(jobId: number) {
    setBusyJobId(jobId);
    try {
      await api.skipJob(jobId);
      await loadJobs();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to skip job.");
    } finally {
      setBusyJobId(null);
    }
  }

  const confirmed = Boolean(profile?.confirmed);

  return (
    <>
      <div className="row between" style={{ marginBottom: "0.75rem" }}>
        <h1>Discovered Jobs</h1>
        <div className="row">
          <button type="button" className="btn primary" disabled={busy} onClick={discoverNow}>
            {busy ? "Discovering..." : "Discover Jobs Now"}
          </button>
          <button type="button" className="btn" onClick={() => setShowAddForm((v) => !v)}>
            {showAddForm ? "Close Manual Import" : "Add Job Manually"}
          </button>
        </div>
      </div>

      <ErrorBox message={error} />
      {notice && <p className="banner">{notice}</p>}

      {showAddForm && (
        <form className="panel" onSubmit={importManual}>
          <h2>Import Job URL / Description</h2>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="manual-title">Job Title</label>
              <input id="manual-title" required value={manualTitle} onChange={(e) => setManualTitle(e.target.value)} placeholder="Backend Python Engineer" />
            </div>
            <div className="field">
              <label htmlFor="manual-company">Company</label>
              <input id="manual-company" value={manualCompany} onChange={(e) => setManualCompany(e.target.value)} placeholder="Acme Corp" />
            </div>
            <div className="field">
              <label htmlFor="manual-location">Location</label>
              <input id="manual-location" value={manualLocation} onChange={(e) => setManualLocation(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="manual-url">Apply URL (Greenhouse / Lever / Ashby / Any)</label>
              <input id="manual-url" value={manualApplyUrl} onChange={(e) => setManualApplyUrl(e.target.value)} placeholder="https://boards.greenhouse.io/..." />
            </div>
            <div className="field wide">
              <label htmlFor="manual-desc">Job Description</label>
              <textarea
                id="manual-desc"
                required
                value={manualDescription}
                onChange={(e) => setManualDescription(e.target.value)}
                placeholder="Paste the job requirements and responsibilities..."
              />
            </div>
          </div>
          <div className="row" style={{ marginTop: "0.75rem" }}>
            <button type="submit" className="btn primary" disabled={busy}>
              Save & Score Job
            </button>
          </div>
        </form>
      )}

      <section className="panel">
        <div className="row">
          <div className="field" style={{ flex: "1 1 220px" }}>
            <label htmlFor="job-search">Search</label>
            <input
              id="job-search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && void loadJobs()}
              placeholder="Title, company, or skill..."
            />
          </div>
          <div className="field" style={{ width: "150px" }}>
            <label htmlFor="job-status">Status</label>
            <select id="job-status" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All</option>
              <option value="matched">Matched</option>
              <option value="discovered">Discovered</option>
              <option value="tailored">Tailored</option>
              <option value="dry_run_ready">Dry-run ready</option>
              <option value="applied">Applied</option>
              <option value="needs_attention">Needs attention</option>
              <option value="skipped">Skipped</option>
            </select>
          </div>
          <div className="field" style={{ width: "140px" }}>
            <label htmlFor="job-min-score">Min Score (%)</label>
            <input
              id="job-min-score"
              type="number"
              min={0}
              max={100}
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value) || 0)}
            />
          </div>
          <button type="button" className="btn" style={{ alignSelf: "flex-end" }} onClick={() => void loadJobs()}>
            Filter
          </button>
        </div>
      </section>

      {loading ? (
        <p className="muted">Loading jobs...</p>
      ) : jobs.length === 0 ? (
        <section className="panel">
          <p className="muted">No jobs match the current filters. Click "Discover Jobs Now" or "Add Job Manually".</p>
        </section>
      ) : (
        jobs.map((job) => (
          <article className="panel" key={job.id}>
            <div className="row between" style={{ marginBottom: "0.4rem" }}>
              <div>
                <h2 style={{ marginBottom: "0.15rem" }}>
                  {job.title} <span className="muted">— {job.company || "Unknown"}</span>
                </h2>
                <div className="muted" style={{ fontSize: "0.88rem" }}>
                  {job.location || (job.remote ? "Remote" : "Unspecified")} · Source: <span className="mono">{job.source}</span> · ATS:{" "}
                  <span className="mono">{job.ats_type}</span>
                  {job.salary ? ` · ${job.salary}` : ""}
                </div>
              </div>
              <div className="row">
                <span className={`status ${scoreClass(job.match_score)}`}>{job.match_score}% match</span>
                <span className="status idle">{job.status}</span>
              </div>
            </div>

            <p style={{ marginBottom: "0.5rem" }}>{job.match_summary}</p>

            {job.matched_skills.length > 0 && (
              <div style={{ marginBottom: "0.4rem" }}>
                <span className="label">Matched: </span>
                <span className="chips">
                  {job.matched_skills.map((s) => (
                    <span className="chip" key={`m-${s}`}>
                      {s}
                    </span>
                  ))}
                </span>
              </div>
            )}

            {job.missing_skills.length > 0 && (
              <div style={{ marginBottom: "0.6rem" }}>
                <span className="label">Missing: </span>
                <span className="muted">{job.missing_skills.join(", ")}</span>
              </div>
            )}

            {job.latest_tailored_resume && (
              <div className="entry">
                <div className="row between">
                  <strong>Tailored Resume Ready ({job.latest_tailored_resume.ai_provider_used})</strong>
                  <a
                    className="btn small"
                    href={`/api/jobs/${job.id}/tailored-resume/download`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Download PDF
                  </a>
                </div>
                <p style={{ marginTop: "0.4rem", marginBottom: "0.25rem" }}>{job.latest_tailored_resume.summary_text}</p>
                <p className="muted" style={{ margin: 0, fontSize: "0.85rem" }}>
                  {job.latest_tailored_resume.tailoring_notes}
                </p>
              </div>
            )}

            <div className="row" style={{ marginTop: "0.6rem" }}>
              <button
                type="button"
                className="btn"
                disabled={!confirmed || busyJobId === job.id}
                onClick={() => handleTailor(job.id)}
              >
                {job.latest_tailored_resume ? "Re-tailor Resume" : "Tailor Resume"}
              </button>
              <button
                type="button"
                className="btn primary"
                disabled={!confirmed || busyJobId === job.id || job.status === "applied"}
                onClick={() => handleApply(job.id)}
              >
                {busyJobId === job.id ? "Working..." : "Apply (using settings mode)"}
              </button>
              <button
                type="button"
                className="btn"
                disabled={!confirmed || busyJobId === job.id}
                onClick={() => handleApply(job.id, true)}
              >
                Dry-Run
              </button>
              {job.apply_url && (
                <a className="btn" href={job.apply_url} target="_blank" rel="noreferrer">
                  Open Posting
                </a>
              )}
              <button
                type="button"
                className="btn small"
                onClick={() => setExpandedId(expandedId === job.id ? null : job.id)}
              >
                {expandedId === job.id ? "Hide JD" : "View JD"}
              </button>
              {job.status !== "skipped" && job.status !== "applied" && (
                <button type="button" className="btn small" disabled={busyJobId === job.id} onClick={() => handleSkip(job.id)}>
                  Skip
                </button>
              )}
            </div>

            {expandedId === job.id && <pre className="raw" style={{ marginTop: "0.75rem" }}>{job.description}</pre>}
          </article>
        ))
      )}
    </>
  );
}
