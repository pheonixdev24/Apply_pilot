import { useEffect, useState } from "react";

import ErrorBox from "../../components/ErrorBox";
import { api } from "../../services/api";
import type { BotSettings, PlatformSession } from "../../services/types";

const LABELS: Record<"linkedin" | "naukri", { title: string; hint: string }> = {
  linkedin: {
    title: "LinkedIn",
    hint: "Searches LinkedIn Easy Apply jobs and submits applications automatically using your saved local browser session.",
  },
  naukri: {
    title: "Naukri",
    hint: "Searches Naukri listings and submits applications automatically using your saved local browser session.",
  },
};

export default function PlatformAccessStep() {
  const [sessions, setSessions] = useState<PlatformSession[]>([]);
  const [settings, setSettings] = useState<BotSettings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busyPlatform, setBusyPlatform] = useState<string | null>(null);
  const [savingSpec, setSavingSpec] = useState(false);

  async function refresh() {
    try {
      const [platformList, botSettings] = await Promise.all([api.listPlatforms(), api.getSettings()]);
      setSessions(platformList);
      setSettings(botSettings);
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load platform sessions.");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  useEffect(() => {
    if (!sessions.some((s) => s.login_in_progress)) return;
    const timer = window.setInterval(() => {
      void refresh();
    }, 2500);
    return () => window.clearInterval(timer);
  }, [sessions]);

  async function handleConnect(platform: "linkedin" | "naukri") {
    setBusyPlatform(platform);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.connectPlatform(platform);
      setSessions((prev) => prev.map((item) => (item.platform === platform ? updated : item)));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not open login window.");
    } finally {
      setBusyPlatform(null);
    }
  }

  async function handleVerify(platform: "linkedin" | "naukri") {
    setBusyPlatform(platform);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.verifyPlatform(platform);
      setSessions((prev) => prev.map((item) => (item.platform === platform ? updated : item)));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Verification failed.");
    } finally {
      setBusyPlatform(null);
    }
  }

  async function handleDisconnect(platform: "linkedin" | "naukri") {
    setBusyPlatform(platform);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.disconnectPlatform(platform);
      setSessions((prev) => prev.map((item) => (item.platform === platform ? updated : item)));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Disconnect failed.");
    } finally {
      setBusyPlatform(null);
    }
  }

  async function toggleSpec(
    field: "enable_linkedin" | "enable_naukri" | "auto_verify_sessions" | "linkedin_easy_apply_only" | "auto_pause_on_gate",
    value: boolean
  ) {
    if (!settings) return;
    setSavingSpec(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.saveSettings({
        ...settings,
        [field]: value,
      });
      setSettings(updated);
      setNotice("Auto-access specification updated.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save specification.");
    } finally {
      setSavingSpec(false);
    }
  }

  return (
    <section className="panel">
      <h2>Platform Access (LinkedIn & Naukri)</h2>
      <p className="muted">
        Connect once by signing in directly inside a local Chromium window—no passwords are stored. Your session cookies remain locally in <span className="mono">storage/browser_profile/</span> and are reused automatically on every background run.
      </p>
      <p className="muted">
        Non-LinkedIn sources (Remotive, Arbeitnow, RemoteOK, Greenhouse, Lever, Ashby) require no login and run automatically even when LinkedIn/Naukri are disconnected.
      </p>
      <ErrorBox message={error} />
      {notice && <p className="banner">{notice}</p>}

      {sessions.map((item) => {
        const meta = LABELS[item.platform];
        const busy = busyPlatform === item.platform;
        return (
          <div className="entry" key={item.platform}>
            <div className="row between" style={{ marginBottom: "0.35rem" }}>
              <strong>{meta.title}</strong>
              <span className={`status ${item.connected ? "ok" : item.login_in_progress ? "warn" : "idle"}`}>
                {item.login_in_progress ? "Waiting for sign-in..." : item.connected ? "Connected" : "Not connected"}
              </span>
            </div>
            <p className="muted" style={{ marginBottom: "0.35rem" }}>
              {meta.hint}
            </p>
            <p style={{ marginBottom: "0.55rem", fontSize: "0.88rem" }}>
              Status: {item.status_note}
            </p>
            <div className="row">
              <button
                type="button"
                className="btn primary small"
                disabled={busy || item.login_in_progress}
                onClick={() => handleConnect(item.platform)}
              >
                {item.login_in_progress ? "Sign in via Chromium window..." : item.connected ? `Reconnect ${meta.title}` : `Connect ${meta.title}`}
              </button>
              <button type="button" className="btn small" disabled={busy} onClick={() => handleVerify(item.platform)}>
                Verify Session
              </button>
              {item.connected && (
                <button type="button" className="btn danger small" disabled={busy} onClick={() => handleDisconnect(item.platform)}>
                  Disconnect
                </button>
              )}
            </div>
          </div>
        );
      })}

      {settings && (
        <div className="entry" style={{ marginTop: "1rem" }}>
          <h3 style={{ marginBottom: "0.5rem" }}>Auto-Login & Auto LinkedIn / Naukri Specifications</h3>
          <div className="grid-2">
            <label style={{ fontWeight: 550 }}>
              <input
                type="checkbox"
                style={{ width: "auto", marginRight: "0.5rem" }}
                disabled={savingSpec}
                checked={settings.auto_verify_sessions}
                onChange={(e) => void toggleSpec("auto_verify_sessions", e.target.checked)}
              />
              Auto-verify saved LinkedIn & Naukri sessions before every background cycle
            </label>
            <label style={{ fontWeight: 550 }}>
              <input
                type="checkbox"
                style={{ width: "auto", marginRight: "0.5rem" }}
                disabled={savingSpec}
                checked={settings.linkedin_easy_apply_only}
                onChange={(e) => void toggleSpec("linkedin_easy_apply_only", e.target.checked)}
              />
              LinkedIn Easy Apply only (<span className="mono">f_AL=true</span>)
            </label>
            <label style={{ fontWeight: 550 }}>
              <input
                type="checkbox"
                style={{ width: "auto", marginRight: "0.5rem" }}
                disabled={savingSpec}
                checked={settings.enable_linkedin}
                onChange={(e) => void toggleSpec("enable_linkedin", e.target.checked)}
              />
              Include LinkedIn in automatic background cycles
            </label>
            <label style={{ fontWeight: 550 }}>
              <input
                type="checkbox"
                style={{ width: "auto", marginRight: "0.5rem" }}
                disabled={savingSpec}
                checked={settings.enable_naukri}
                onChange={(e) => void toggleSpec("enable_naukri", e.target.checked)}
              />
              Include Naukri in automatic background cycles
            </label>
            <label className="wide" style={{ fontWeight: 550 }}>
              <input
                type="checkbox"
                style={{ width: "auto", marginRight: "0.5rem" }}
                disabled={savingSpec}
                checked={settings.auto_pause_on_gate}
                onChange={(e) => void toggleSpec("auto_pause_on_gate", e.target.checked)}
              />
              Auto-pause & capture screenshot as <span className="mono">needs_attention</span> on 2FA, OTP, expired login, or CAPTCHA (never bypasses security checks)
            </label>
          </div>
        </div>
      )}
    </section>
  );
}
