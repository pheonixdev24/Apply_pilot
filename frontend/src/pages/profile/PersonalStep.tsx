import type { ProfileDraft } from "../../services/types";

interface Props {
  draft: ProfileDraft;
  onChange: (next: ProfileDraft) => void;
}

const FIELDS: { key: "full_name" | "email" | "phone" | "city" | "state" | "country"; label: string; type?: string }[] = [
  { key: "full_name", label: "Full legal name" },
  { key: "email", label: "Email address", type: "email" },
  { key: "phone", label: "Phone number", type: "tel" },
  { key: "city", label: "Current city" },
  { key: "state", label: "State" },
  { key: "country", label: "Country" },
];

export default function PersonalStep({ draft, onChange }: Props) {
  return (
    <section className="panel">
      <h2>Personal details</h2>
      <p className="muted">A full residential address is not collected. It will only be requested if a specific application needs it.</p>
      <div className="grid-2">
        {FIELDS.map((field) => (
          <div className="field" key={field.key}>
            <label htmlFor={field.key}>{field.label}</label>
            <input
              id={field.key}
              type={field.type ?? "text"}
              value={draft[field.key]}
              onChange={(event) => onChange({ ...draft, [field.key]: event.target.value })}
            />
          </div>
        ))}
      </div>
    </section>
  );
}
