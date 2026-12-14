import type { Profile, ProfileDraft } from "../../services/types";

interface Props {
  draft: ProfileDraft;
  saved: Profile | null;
  busy: boolean;
  onConfirm: () => void;
}

export default function ConfirmStep({ draft, saved, busy, onConfirm }: Props) {
  return (
    <section className="panel">
      <h2>Review and confirm</h2>
      <p>
        ApplyPilot will only use information you confirm here. Check each item below. Confirming saves exactly what is shown, and any later edit asks you to confirm again.
      </p>
      <table className="plain">
        <tbody>
          <tr>
            <th scope="row">Name</th>
            <td>{draft.full_name || "Missing"}</td>
          </tr>
          <tr>
            <th scope="row">Email</th>
            <td>{draft.email || "Missing"}</td>
          </tr>
          <tr>
            <th scope="row">Phone</th>
            <td>{draft.phone || "Missing"}</td>
          </tr>
          <tr>
            <th scope="row">Location</th>
            <td>{[draft.city, draft.state, draft.country].filter(Boolean).join(", ") || "Missing"}</td>
          </tr>
          <tr>
            <th scope="row">Education</th>
            <td>
              {draft.educations.filter((item) => item.institution || item.degree).map((item, index) => (
                <div key={index}>
                  {[item.degree, item.specialization, item.institution, item.graduation_year].filter(Boolean).join(", ")}
                </div>
              ))}
              {draft.educations.every((item) => !item.institution && !item.degree) && "Missing"}
            </td>
          </tr>
          <tr>
            <th scope="row">Skills</th>
            <td>{draft.skills.map((skill) => skill.name).join(", ") || "Missing"}</td>
          </tr>
          <tr>
            <th scope="row">Experience entries</th>
            <td>{draft.experiences.filter((item) => item.company || item.title).length}</td>
          </tr>
          <tr>
            <th scope="row">Projects</th>
            <td>{draft.projects.filter((item) => item.name).map((item) => item.name).join(", ") || "None"}</td>
          </tr>
        </tbody>
      </table>
      <p style={{ marginTop: "1rem" }}>
        {saved?.confirmed ? (
          <span className="status ok">Profile confirmed</span>
        ) : (
          <button type="button" className="btn primary" disabled={busy} onClick={onConfirm}>
            Save and confirm my profile
          </button>
        )}
      </p>
    </section>
  );
}
