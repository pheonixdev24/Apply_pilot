import { emptyEducation } from "../../services/draft";
import type { Education, ProfileDraft } from "../../services/types";

interface Props {
  draft: ProfileDraft;
  onChange: (next: ProfileDraft) => void;
}

export default function EducationStep({ draft, onChange }: Props) {
  function update(index: number, patch: Partial<Education>) {
    const educations = draft.educations.map((item, position) => (position === index ? { ...item, ...patch } : item));
    onChange({ ...draft, educations });
  }

  function remove(index: number) {
    onChange({ ...draft, educations: draft.educations.filter((_, position) => position !== index) });
  }

  return (
    <section className="panel">
      <h2>Education</h2>
      {draft.educations.map((item, index) => (
        <div className="entry" key={index}>
          <div className="grid-2">
            <div className="field">
              <label htmlFor={`institution-${index}`}>College or university</label>
              <input id={`institution-${index}`} value={item.institution} onChange={(event) => update(index, { institution: event.target.value })} />
            </div>
            <div className="field">
              <label htmlFor={`degree-${index}`}>Degree</label>
              <input id={`degree-${index}`} value={item.degree} onChange={(event) => update(index, { degree: event.target.value })} />
            </div>
            <div className="field">
              <label htmlFor={`specialization-${index}`}>Specialization</label>
              <input id={`specialization-${index}`} value={item.specialization} onChange={(event) => update(index, { specialization: event.target.value })} />
            </div>
            <div className="field">
              <label htmlFor={`year-${index}`}>Graduation year</label>
              <input
                id={`year-${index}`}
                type="number"
                value={item.graduation_year ?? ""}
                onChange={(event) => update(index, { graduation_year: event.target.value ? Number(event.target.value) : null })}
              />
            </div>
            <div className="field wide">
              <label htmlFor={`notes-${index}`}>Academic details you want included (CGPA, coursework)</label>
              <textarea id={`notes-${index}`} value={item.notes} onChange={(event) => update(index, { notes: event.target.value })} />
            </div>
          </div>
          <p>
            <button type="button" className="btn small" onClick={() => remove(index)}>
              Remove entry
            </button>
          </p>
        </div>
      ))}
      <button type="button" className="btn" onClick={() => onChange({ ...draft, educations: [...draft.educations, emptyEducation()] })}>
        Add education
      </button>
    </section>
  );
}
