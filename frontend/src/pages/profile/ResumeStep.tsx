import { useEffect, useState } from "react";

import ErrorBox from "../../components/ErrorBox";
import { api } from "../../services/api";
import { emptyEducation, emptyExperience, emptyProject } from "../../services/draft";
import type { Extraction, ProfileDraft, Resume, Skill } from "../../services/types";

interface Props {
  draft: ProfileDraft;
  onChange: (next: ProfileDraft) => void;
}

const SECTION_LABELS: Record<string, string> = {
  summary: "Summary",
  education: "Education",
  skills: "Skills",
  experience: "Experience",
  projects: "Projects",
  certifications: "Certifications",
  achievements: "Achievements",
  languages: "Languages",
};

export default function ResumeStep({ draft, onChange }: Props) {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [chosen, setChosen] = useState<Record<string, boolean>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function loadExtraction(resume: Resume) {
    const result = await api.getExtraction(resume.id);
    setExtraction(result);
    setChosen(Object.fromEntries(result.detected_skills.map((skill) => [skill.name, true])));
  }

  useEffect(() => {
    api
      .listResumes()
      .then(async (items) => {
        setResumes(items);
        if (items.length > 0) await loadExtraction(items[0]);
      })
      .catch((caught: Error) => setError(caught.message));
  }, []);

  async function handleUpload(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const uploaded = await api.uploadResume(file);
      setResumes((previous) => [uploaded, ...previous]);
      await loadExtraction(uploaded);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  function addSelectedSkills() {
    if (!extraction) return;
    const existing = new Set(draft.skills.map((skill) => skill.name.toLowerCase()));
    const additions: Skill[] = extraction.detected_skills.filter((skill) => chosen[skill.name] && !existing.has(skill.name.toLowerCase()));
    onChange({ ...draft, skills: [...draft.skills, ...additions] });
  }

  function addSection(name: string, text: string) {
    if (name === "projects") onChange({ ...draft, projects: [...draft.projects, { ...emptyProject(), name: "Project from resume", description: text }] });
    if (name === "experience") onChange({ ...draft, experiences: [...draft.experiences, { ...emptyExperience(), description: text }] });
    if (name === "education") onChange({ ...draft, educations: [...draft.educations, { ...emptyEducation(), notes: text }] });
  }

  return (
    <section className="panel">
      <h2>Resume</h2>
      <p className="muted">PDF or DOCX, up to 5 MB. Extraction is rule-based and can be wrong, so review everything before using it.</p>
      <ErrorBox message={error} />
      <div className="field">
        <label htmlFor="resume-file">Upload resume</label>
        <input
          id="resume-file"
          type="file"
          accept=".pdf,.docx"
          disabled={busy}
          onChange={(event) => {
            void handleUpload(event.target.files?.[0]);
            event.target.value = "";
          }}
        />
      </div>
      {busy && <p>Reading your resume...</p>}
      {resumes.length > 0 && (
        <p className="muted">
          Latest upload: <strong>{resumes[0].original_filename}</strong>. The original file is kept unchanged.
        </p>
      )}

      {extraction && (
        <>
          {extraction.warnings.map((warning) => (
            <div className="banner" key={warning}>
              {warning}
            </div>
          ))}

          <h3>Contact details found</h3>
          <div className="row">
            {extraction.emails.map((email) => (
              <button type="button" className="btn small" key={email} onClick={() => onChange({ ...draft, email })}>
                Use email {email}
              </button>
            ))}
            {extraction.phones.map((phone) => (
              <button type="button" className="btn small" key={phone} onClick={() => onChange({ ...draft, phone })}>
                Use phone {phone}
              </button>
            ))}
            {extraction.emails.length + extraction.phones.length === 0 && <span className="muted">None found.</span>}
          </div>

          <h3>Skills found</h3>
          {extraction.detected_skills.length === 0 ? (
            <p className="muted">No known skills were recognized. Add them manually in the next step.</p>
          ) : (
            <>
              <div className="chips">
                {extraction.detected_skills.map((skill) => (
                  <label className="chip" key={skill.name}>
                    <input
                      type="checkbox"
                      style={{ width: "auto" }}
                      checked={chosen[skill.name] ?? false}
                      onChange={(event) => setChosen({ ...chosen, [skill.name]: event.target.checked })}
                    />
                    {skill.name}
                  </label>
                ))}
              </div>
              <p>
                <button type="button" className="btn" onClick={addSelectedSkills}>
                  Add checked skills to my profile
                </button>
              </p>
            </>
          )}

          <h3>Sections found</h3>
          {Object.entries(extraction.sections)
            .filter(([name]) => name !== "header")
            .map(([name, text]) => (
              <div key={name}>
                <div className="row between">
                  <strong>{SECTION_LABELS[name] ?? name}</strong>
                  {["projects", "experience", "education"].includes(name) && (
                    <button type="button" className="btn small" onClick={() => addSection(name, text)}>
                      Add as a new entry to edit
                    </button>
                  )}
                </div>
                <pre className="raw">{text}</pre>
              </div>
            ))}
        </>
      )}
    </section>
  );
}
