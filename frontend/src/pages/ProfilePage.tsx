import { useEffect, useState } from "react";

import ErrorBox from "../components/ErrorBox";
import { useProfileContext } from "../hooks/profileContext";
import { api, ApiError } from "../services/api";
import { cleanDraft, draftFromProfile, emptyDraft } from "../services/draft";
import type { PlatformSession, ProfileDraft } from "../services/types";
import ConfirmStep from "./profile/ConfirmStep";
import DetailsStep from "./profile/DetailsStep";
import EducationStep from "./profile/EducationStep";
import PersonalStep from "./profile/PersonalStep";
import PlatformAccessStep from "./profile/PlatformAccessStep";
import ResumeStep from "./profile/ResumeStep";

const STEPS = ["Personal", "Education", "Resume (PDF)", "Skills and experience", "LinkedIn & Naukri", "Confirm"];

export default function ProfilePage() {
  const { profile, loading, error: loadError, refresh } = useProfileContext();
  const [draft, setDraft] = useState<ProfileDraft>(emptyDraft());
  const [ready, setReady] = useState(false);
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [details, setDetails] = useState<string[]>([]);
  const [savedNote, setSavedNote] = useState(false);
  const [resumeCount, setResumeCount] = useState<number>(0);
  const [platforms, setPlatforms] = useState<PlatformSession[]>([]);

  useEffect(() => {
    if (!loading && !ready) {
      setDraft(draftFromProfile(profile));
      setReady(true);
    }
  }, [loading, ready, profile]);

  useEffect(() => {
    api.listResumes().then((items) => setResumeCount(items.length)).catch(() => {});
    api.listPlatforms().then(setPlatforms).catch(() => {});
  }, [step]);

  function fail(caught: unknown) {
    setError(caught instanceof Error ? caught.message : "Something went wrong.");
    setDetails(caught instanceof ApiError ? caught.details : []);
  }

  async function save(): Promise<boolean> {
    setBusy(true);
    setError(null);
    setDetails([]);
    try {
      const saved = await api.saveProfile(cleanDraft(draft));
      setDraft(draftFromProfile(saved));
      await refresh();
      setSavedNote(true);
      return true;
    } catch (caught) {
      fail(caught);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function saveAndContinue() {
    if (await save()) setStep((current) => Math.min(current + 1, STEPS.length - 1));
  }

  async function confirm() {
    if (!(await save())) return;
    setBusy(true);
    try {
      await api.confirmProfile();
      await refresh();
    } catch (caught) {
      fail(caught);
    } finally {
      setBusy(false);
    }
  }

  if (loading || !ready) return <p>Loading your profile...</p>;

  const linkedinConnected = platforms.find((p) => p.platform === "linkedin")?.connected;
  const naukriConnected = platforms.find((p) => p.platform === "naukri")?.connected;

  return (
    <>
      <h1>My Profile & Resume</h1>
      <ErrorBox message={loadError} />

      <div className="panel" style={{ padding: "0.7rem 1rem" }}>
        <div className="row between">
          <div className="row">
            <span className={`status ${resumeCount > 0 ? "ok" : "warn"}`}>
              PDF Resume: {resumeCount > 0 ? `${resumeCount} uploaded` : "Not uploaded"}
            </span>
            <span className={`status ${linkedinConnected ? "ok" : "idle"}`}>
              LinkedIn: {linkedinConnected ? "Connected" : "Optional"}
            </span>
            <span className={`status ${naukriConnected ? "ok" : "idle"}`}>
              Naukri: {naukriConnected ? "Connected" : "Optional"}
            </span>
          </div>
          <div className="row">
            <button type="button" className="btn small" onClick={() => setStep(2)}>
              Upload PDF Resume
            </button>
            <button type="button" className="btn small" onClick={() => setStep(4)}>
              Connect LinkedIn / Naukri
            </button>
          </div>
        </div>
      </div>

      <div className="steps" role="tablist" aria-label="Onboarding steps">
        {STEPS.map((label, index) => (
          <button
            type="button"
            key={label}
            role="tab"
            aria-selected={step === index}
            className={`step ${step === index ? "current" : index < step ? "done" : ""}`}
            onClick={() => setStep(index)}
          >
            {label}
          </button>
        ))}
      </div>

      <ErrorBox message={error} details={details} />

      {step === 0 && <PersonalStep draft={draft} onChange={setDraft} />}
      {step === 1 && <EducationStep draft={draft} onChange={setDraft} />}
      {step === 2 && <ResumeStep draft={draft} onChange={setDraft} />}
      {step === 3 && <DetailsStep draft={draft} onChange={setDraft} />}
      {step === 4 && <PlatformAccessStep />}
      {step === 5 && <ConfirmStep draft={draft} saved={profile} busy={busy} onConfirm={confirm} />}

      <div className="row">
        <button type="button" className="btn" disabled={step === 0 || busy} onClick={() => setStep(step - 1)}>
          Back
        </button>
        {step < STEPS.length - 1 && (
          <button type="button" className="btn primary" disabled={busy} onClick={saveAndContinue}>
            Save and continue
          </button>
        )}
        {step === STEPS.length - 1 && (
          <button type="button" className="btn" disabled={busy} onClick={save}>
            Save without confirming
          </button>
        )}
        {savedNote && !busy && <span className="muted">Saved.</span>}
      </div>
    </>
  );
}
