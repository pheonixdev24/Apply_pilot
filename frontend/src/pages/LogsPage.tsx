import { useEffect, useState } from "react";

import ErrorBox from "../components/ErrorBox";
import { api } from "../services/api";
import type { ActivityLog } from "../services/types";

function levelClass(level: string): string {
  if (level === "success") return "ok";
  if (level === "warning") return "warn";
  if (level === "error") return "bad";
  return "idle";
}

export default function LogsPage() {
  const [logs, setLogs] = useState<ActivityLog[]>([]);
  const [level, setLevel] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function loadLogs() {
    try {
      setLogs(await api.listLogs(level || undefined, 200));
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to load logs.");
    }
  }

  useEffect(() => {
    void loadLogs();
    const timer = window.setInterval(() => {
      void loadLogs();
    }, 4000);
    return () => window.clearInterval(timer);
  }, [level]);

  async function handleClear() {
    try {
      await api.clearLogs();
      setLogs([]);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not clear logs.");
    }
  }

  return (
    <>
      <div className="row between" style={{ marginBottom: "0.75rem" }}>
        <h1>Activity Logs</h1>
        <div className="row">
          <select value={level} onChange={(e) => setLevel(e.target.value)} aria-label="Filter log level">
            <option value="">All levels</option>
            <option value="info">Info</option>
            <option value="success">Success</option>
            <option value="warning">Warning</option>
            <option value="error">Error</option>
          </select>
          <button type="button" className="btn" onClick={() => void loadLogs()}>
            Refresh
          </button>
          <button type="button" className="btn danger" onClick={handleClear}>
            Clear Logs
          </button>
        </div>
      </div>

      <ErrorBox message={error} />

      <section className="panel">
        <p className="muted">Operational events from job discovery, resume tailoring, and ATS submission (sensitive details redacted).</p>
        {logs.length === 0 ? (
          <p className="muted">No activity logs yet.</p>
        ) : (
          <table className="plain">
            <thead>
              <tr>
                <th>Time</th>
                <th>Level</th>
                <th>Event</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((item) => (
                <tr key={item.id}>
                  <td style={{ whiteSpace: "nowrap", fontSize: "0.84rem" }}>
                    {new Date(item.created_at).toLocaleTimeString()}
                  </td>
                  <td>
                    <span className={`status ${levelClass(item.level)}`}>{item.level}</span>
                  </td>
                  <td className="mono">{item.event}</td>
                  <td>{item.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
