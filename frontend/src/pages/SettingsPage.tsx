import { FormEvent, useEffect, useState } from "react";

import ErrorBox from "../components/ErrorBox";
import { useProfileContext } from "../hooks/profileContext";
import { api } from "../services/api";
import type { AiProvider, BotSettings, BotSettingsIn } from "../services/types";
import PlatformAccessStep from "./profile/PlatformAccessStep";

export default function SettingsPage() {
  const { refresh } = useProfileContext();
  const [settings, setSettings] = useState<BotSettings | null>(null);
  const [form, setForm] = useState<BotSettingsIn | null>(null);
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [clearApiKey, setClearApiKey] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [aiTestMsg, setAiTestMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState(false);

  useEffect(() => {
    api
      .getSettings()
      .then((data) => {
        setSettings(data);
        setForm({
          target_roles: data.target_roles,
          preferred_locations: data.preferred_locations,
          remote_only: data.remote_only,
          min_match_score: data.min_match_score,
          daily_limit: data.daily_limit,
          poll_interval_minutes: data.poll_interval_minutes,
          dry_run: data.dry_run,
          auto_apply_enabled: data.auto_apply_enabled,
          operating_hours_start: data.operating_hours_start,
          operating_hours_end: data.operating_hours_end,
          greenhouse_boards: data.greenhouse_boards,
          lever_companies: data.lever_companies,
          ashby_companies: data.ashby_companies,
          enable_linkedin: data.enable_linkedin,
          enable_naukri: data.enable_naukri,
          auto_verify_sessions: data.auto_verify_sessions,
          linkedin_easy_apply_only: data.linkedin_easy_apply_only,
          auto_pause_on_gate: data.auto_pause_on_gate,
          ai_provider: data.ai_provider,
          ai_model: data.ai_model,
          ai_base_url: data.ai_base_url,
          work_authorization: data.work_authorization,
          years_experience: data.years_experience,
          linkedin_url: data.linkedin_url,
          github_url: data.github_url,
          portfolio_url: data.portfolio_url,
        });
      })
      .catch((caught) => setError(caught instanceof Error ? caught.message : "Could not load settings."));
  }, []);

  async function saveBotSettings(e: FormEvent) {
    e.preventDefault();
    if (!form) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const payload: BotSettingsIn = { ...form };
      if (clearApiKey) {
        payload.ai_api_key = "";
      } else if (apiKeyInput.trim()) {
        payload.ai_api_key = apiKeyInput.trim();
      }
      const saved = await api.saveSettings(payload);
      setSettings(saved);
      setApiKeyInput("");
      setClearApiKey(false);
      setNotice("Settings saved and existing jobs rescored.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save settings.");
    } finally {
      setSaving(false);
    }
  }

  async function handleTestAi() {
    setAiTestMsg("Testing connection...");
    try {
      const res = await api.testAi();
      setAiTestMsg(`${res.ok ? "OK" : "Fallback"} (${res.provider}): ${res.message}`);
    } catch (caught) {
      setAiTestMsg(caught instanceof Error ? caught.message : "AI check failed.");
    }
  }

  async function deleteEverything() {
    const sure = window.confirm("Delete your profile and all uploaded resumes from this computer? This cannot be undone.");
    if (!sure) return;
    try {
      const resumes = await api.listResumes();
      await Promise.all(resumes.map((item) => api.deleteResume(item.id)));
      await api.deleteProfile();
      await refresh();
      setDone(true);
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Deletion failed.");
    }
  }

  async function resetBotData() {
    const sure = window.confirm("Clear all discovered jobs, tailored resumes, applications, and logs? Your profile and uploaded resumes will stay.");
    if (!sure) return;
    try {
      await api.resetBotData();
      setNotice("Discovered jobs, tailored resumes, applications, and logs cleared.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Reset failed.");
    }
  }

  return (
    <>
      <h1>Settings</h1>
      <ErrorBox message={error} />
      {notice && <p className="banner">{notice}</p>}

      {form && (
        <form onSubmit={saveBotSettings}>
          <section className="panel">
            <h2>Automation & Matching Rules</h2>
            <div className="grid-2">
              <div className="field wide">
                <label htmlFor="target-roles">Target Roles (comma-separated)</label>
                <input
                  id="target-roles"
                  value={form.target_roles}
                  onChange={(e) => setForm({ ...form, target_roles: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="pref-loc">Preferred Locations</label>
                <input
                  id="pref-loc"
                  value={form.preferred_locations}
                  onChange={(e) => setForm({ ...form, preferred_locations: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="min-score">Minimum Match Score (%)</label>
                <input
                  id="min-score"
                  type="number"
                  min={0}
                  max={100}
                  value={form.min_match_score}
                  onChange={(e) => setForm({ ...form, min_match_score: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="daily-limit">Daily Application Limit</label>
                <input
                  id="daily-limit"
                  type="number"
                  min={1}
                  max={200}
                  value={form.daily_limit}
                  onChange={(e) => setForm({ ...form, daily_limit: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="poll-mins">Background Poll Interval (minutes)</label>
                <input
                  id="poll-mins"
                  type="number"
                  min={1}
                  max={1440}
                  value={form.poll_interval_minutes}
                  onChange={(e) => setForm({ ...form, poll_interval_minutes: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="hours-start">Operating Hours Start (0–23)</label>
                <input
                  id="hours-start"
                  type="number"
                  min={0}
                  max={23}
                  value={form.operating_hours_start}
                  onChange={(e) => setForm({ ...form, operating_hours_start: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="hours-end">Operating Hours End (0–23)</label>
                <input
                  id="hours-end"
                  type="number"
                  min={0}
                  max={23}
                  value={form.operating_hours_end}
                  onChange={(e) => setForm({ ...form, operating_hours_end: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label>
                  <input
                    type="checkbox"
                    style={{ width: "auto", marginRight: "0.5rem" }}
                    checked={form.dry_run}
                    onChange={(e) => setForm({ ...form, dry_run: e.target.checked })}
                  />
                  Dry-Run Safety Mode (prepare tailored PDF & answers without submitting externally)
                </label>
              </div>
              <div className="field">
                <label>
                  <input
                    type="checkbox"
                    style={{ width: "auto", marginRight: "0.5rem" }}
                    checked={form.remote_only}
                    onChange={(e) => setForm({ ...form, remote_only: e.target.checked })}
                  />
                  Prefer Remote Roles
                </label>
              </div>
            </div>
          </section>

          <section className="panel">
            <h2>ATS Job Boards & Candidate Links</h2>
            <p className="muted">
              RemoteOK, Arbeitnow, and Remotive public feeds are always queried for free. Optionally add company Greenhouse/Lever/Ashby board tokens.
            </p>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="gh-boards">Greenhouse Board Tokens (comma-separated)</label>
                <input
                  id="gh-boards"
                  value={form.greenhouse_boards}
                  onChange={(e) => setForm({ ...form, greenhouse_boards: e.target.value })}
                  placeholder="stripe, figma, discord"
                />
              </div>
              <div className="field">
                <label htmlFor="lever-cos">Lever Company Handles</label>
                <input
                  id="lever-cos"
                  value={form.lever_companies}
                  onChange={(e) => setForm({ ...form, lever_companies: e.target.value })}
                  placeholder="palantir, netflix"
                />
              </div>
              <div className="field">
                <label htmlFor="ashby-cos">Ashby Company Handles</label>
                <input
                  id="ashby-cos"
                  value={form.ashby_companies}
                  onChange={(e) => setForm({ ...form, ashby_companies: e.target.value })}
                  placeholder="linear, vercel"
                />
              </div>
              <div className="field">
                <label htmlFor="work-auth">Work Authorization Answer</label>
                <input
                  id="work-auth"
                  value={form.work_authorization}
                  onChange={(e) => setForm({ ...form, work_authorization: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="years-exp">Years of Experience</label>
                <input
                  id="years-exp"
                  type="number"
                  min={0}
                  max={60}
                  value={form.years_experience}
                  onChange={(e) => setForm({ ...form, years_experience: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label htmlFor="linkedin-url">LinkedIn URL</label>
                <input
                  id="linkedin-url"
                  value={form.linkedin_url}
                  onChange={(e) => setForm({ ...form, linkedin_url: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="github-url">GitHub URL</label>
                <input
                  id="github-url"
                  value={form.github_url}
                  onChange={(e) => setForm({ ...form, github_url: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="portfolio-url">Portfolio / Website URL</label>
                <input
                  id="portfolio-url"
                  value={form.portfolio_url}
                  onChange={(e) => setForm({ ...form, portfolio_url: e.target.value })}
                />
              </div>
              <div className="field">
                <label>
                  <input
                    type="checkbox"
                    style={{ width: "auto", marginRight: "0.5rem" }}
                    checked={form.enable_linkedin}
                    onChange={(e) => setForm({ ...form, enable_linkedin: e.target.checked })}
                  />
                  Enable LinkedIn Discovery & Easy Apply (when connected)
                </label>
              </div>
              <div className="field">
                <label>
                  <input
                    type="checkbox"
                    style={{ width: "auto", marginRight: "0.5rem" }}
                    checked={form.enable_naukri}
                    onChange={(e) => setForm({ ...form, enable_naukri: e.target.checked })}
                  />
                  Enable Naukri Discovery & Apply (when connected)
                </label>
              </div>
            </div>
          </section>

          <section className="panel">
            <h2>Hybrid AI Engine (Zero Cost Default)</h2>
            <p className="muted">
              Uses the built-in offline engine at zero cost by default, or optionally connects to local Ollama or a free-tier API key.
            </p>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="ai-provider">AI Provider</label>
                <select
                  id="ai-provider"
                  value={form.ai_provider}
                  onChange={(e) => setForm({ ...form, ai_provider: e.target.value as AiProvider })}
                >
                  <option value="local">Local Offline Engine (Free, Built-in)</option>
                  <option value="ollama">Ollama (Free Local LLM)</option>
                  <option value="gemini">Google Gemini (Free-Tier Key)</option>
                  <option value="openai_compatible">OpenAI-Compatible Free Endpoint</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="ai-model">Model Name (optional)</label>
                <input
                  id="ai-model"
                  value={form.ai_model}
                  onChange={(e) => setForm({ ...form, ai_model: e.target.value })}
                  placeholder={form.ai_provider === "ollama" ? "llama3.2" : form.ai_provider === "gemini" ? "gemini-2.0-flash" : ""}
                />
              </div>
              {(form.ai_provider === "ollama" || form.ai_provider === "openai_compatible") && (
                <div className="field">
                  <label htmlFor="ai-base-url">Base URL</label>
                  <input
                    id="ai-base-url"
                    value={form.ai_base_url}
                    onChange={(e) => setForm({ ...form, ai_base_url: e.target.value })}
                  />
                </div>
              )}
              {(form.ai_provider === "gemini" || form.ai_provider === "openai_compatible") && (
                <div className="field">
                  <label htmlFor="ai-key">
                    API Key {settings?.has_ai_api_key ? `(Saved: ${settings.ai_api_key_preview})` : "(Not set)"}
                  </label>
                  <input
                    id="ai-key"
                    type="password"
                    value={apiKeyInput}
                    onChange={(e) => {
                      setApiKeyInput(e.target.value);
                      setClearApiKey(false);
                    }}
                    placeholder="Leave blank to keep existing key"
                  />
                  {settings?.has_ai_api_key && (
                    <label style={{ fontWeight: 500, fontSize: "0.85rem" }}>
                      <input
                        type="checkbox"
                        style={{ width: "auto", marginRight: "0.4rem" }}
                        checked={clearApiKey}
                        onChange={(e) => setClearApiKey(e.target.checked)}
                      />
                      Clear saved API key
                    </label>
                  )}
                </div>
              )}
            </div>
            <div className="row" style={{ marginTop: "0.85rem" }}>
              <button type="submit" className="btn primary" disabled={saving}>
                {saving ? "Saving..." : "Save Settings"}
              </button>
              <button type="button" className="btn" onClick={handleTestAi}>
                Test AI Connection
              </button>
              {aiTestMsg && <span className="muted">{aiTestMsg}</span>}
            </div>
          </section>
        </form>
      )}

      <PlatformAccessStep />

      <section className="panel">
        <h2>Your data</h2>
        <p>
          Everything is stored locally on this computer in SQLite and the storage folder. No data is sent externally unless you enable live ATS submission or a cloud AI provider.
        </p>
        {done && <p className="status ok">Profile and resumes deleted.</p>}
        <div className="row">
          <button type="button" className="btn danger" onClick={deleteEverything}>
            Delete profile and resumes
          </button>
          <button type="button" className="btn danger" onClick={resetBotData}>
            Reset jobs, applications & logs
          </button>
        </div>
      </section>
    </>
  );
}
