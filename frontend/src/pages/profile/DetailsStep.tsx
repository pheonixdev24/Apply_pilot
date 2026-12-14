import { useState } from "react";

import { emptyExperience, emptyProject } from "../../services/draft";
import type { Experience, ProfileDraft, Project } from "../../services/types";

interface Props {
  draft: ProfileDraft;
  onChange: (next: ProfileDraft) => void;
}

const CATEGORIES = ["language", "framework", "database", "tool", "certification", "other"];

export default function DetailsStep({ draft, onChange }: Props) {
  const [skillName, setSkillName] = useState("");
  const [skillCategory, setSkillCategory] = useState("language");

  function addSkill() {
    const name = skillName.trim();
    if (!name || draft.skills.some((skill) => skill.name.toLowerCase() === name.toLowerCase())) return;
    onChange({ ...draft, skills: [...draft.skills, { name, category: skillCategory }] });
    setSkillName("");
  }

  function updateExperience(index: number, patch: Partial<Experience>) {
    onChange({ ...draft, experiences: draft.experiences.map((item, position) => (position === index ? { ...item, ...patch } : item)) });
  }

  function updateProject(index: number, patch: Partial<Project>) {
    onChange({ ...draft, projects: draft.projects.map((item, position) => (position === index ? { ...item, ...patch } : item)) });
  }

  return (
    <>
      <section className="panel">
        <h2>Skills</h2>
        <div className="chips" style={{ marginBottom: "0.8rem" }}>
          {draft.skills.length === 0 && <span className="muted">No skills yet.</span>}
          {draft.skills.map((skill) => (
            <span className="chip" key={skill.name}>
              {skill.name}
              <button type="button" aria-label={`Remove ${skill.name}`} onClick={() => onChange({ ...draft, skills: draft.skills.filter((item) => item.name !== skill.name) })}>
                x
              </button>
            </span>
          ))}
        </div>
        <div className="row">
          <div className="field">
            <label htmlFor="skill-name">Skill</label>
            <input
              id="skill-name"
              value={skillName}
              onChange={(event) => setSkillName(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  addSkill();
                }
              }}
            />
          </div>
          <div className="field">
            <label htmlFor="skill-category">Type</label>
            <select id="skill-category" value={skillCategory} onChange={(event) => setSkillCategory(event.target.value)}>
              {CATEGORIES.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </div>
          <button type="button" className="btn" onClick={addSkill}>
            Add skill
          </button>
        </div>
      </section>

      <section className="panel">
        <h2>Experience and internships</h2>
        {draft.experiences.map((item, index) => (
          <div className="entry" key={index}>
            <div className="grid-2">
              <div className="field">
                <label htmlFor={`company-${index}`}>Company</label>
                <input id={`company-${index}`} value={item.company} onChange={(event) => updateExperience(index, { company: event.target.value })} />
              </div>
              <div className="field">
                <label htmlFor={`title-${index}`}>Title</label>
                <input id={`title-${index}`} value={item.title} onChange={(event) => updateExperience(index, { title: event.target.value })} />
              </div>
              <div className="field">
                <label htmlFor={`kind-${index}`}>Type</label>
                <select id={`kind-${index}`} value={item.kind} onChange={(event) => updateExperience(index, { kind: event.target.value as Experience["kind"] })}>
                  <option value="job">Job</option>
                  <option value="internship">Internship</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor={`start-${index}`}>Start</label>
                <input id={`start-${index}`} value={item.start_date} onChange={(event) => updateExperience(index, { start_date: event.target.value })} />
              </div>
              <div className="field">
                <label htmlFor={`end-${index}`}>End</label>
                <input id={`end-${index}`} value={item.end_date} onChange={(event) => updateExperience(index, { end_date: event.target.value })} />
              </div>
              <div className="field wide">
                <label htmlFor={`exp-desc-${index}`}>What you actually did</label>
                <textarea id={`exp-desc-${index}`} value={item.description} onChange={(event) => updateExperience(index, { description: event.target.value })} />
              </div>
            </div>
            <p>
              <button type="button" className="btn small" onClick={() => onChange({ ...draft, experiences: draft.experiences.filter((_, position) => position !== index) })}>
                Remove entry
              </button>
            </p>
          </div>
        ))}
        <button type="button" className="btn" onClick={() => onChange({ ...draft, experiences: [...draft.experiences, emptyExperience()] })}>
          Add experience
        </button>
      </section>

      <section className="panel">
        <h2>Projects</h2>
        {draft.projects.map((item, index) => (
          <div className="entry" key={index}>
            <div className="grid-2">
              <div className="field">
                <label htmlFor={`project-name-${index}`}>Project name</label>
                <input id={`project-name-${index}`} value={item.name} onChange={(event) => updateProject(index, { name: event.target.value })} />
              </div>
              <div className="field">
                <label htmlFor={`project-tech-${index}`}>Technologies used</label>
                <input id={`project-tech-${index}`} value={item.technologies} onChange={(event) => updateProject(index, { technologies: event.target.value })} />
              </div>
              <div className="field wide">
                <label htmlFor={`project-desc-${index}`}>Description</label>
                <textarea id={`project-desc-${index}`} value={item.description} onChange={(event) => updateProject(index, { description: event.target.value })} />
              </div>
              <div className="field wide">
                <label htmlFor={`project-url-${index}`}>Link (optional)</label>
                <input id={`project-url-${index}`} value={item.url} onChange={(event) => updateProject(index, { url: event.target.value })} />
              </div>
            </div>
            <p>
              <button type="button" className="btn small" onClick={() => onChange({ ...draft, projects: draft.projects.filter((_, position) => position !== index) })}>
                Remove entry
              </button>
            </p>
          </div>
        ))}
        <button type="button" className="btn" onClick={() => onChange({ ...draft, projects: [...draft.projects, emptyProject()] })}>
          Add project
        </button>
      </section>
    </>
  );
}
