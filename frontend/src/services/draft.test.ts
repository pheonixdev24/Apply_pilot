import { cleanDraft, draftFromProfile, emptyDraft, emptyExperience, emptyProject } from "./draft";

describe("draft helpers", () => {
  it("starts with one blank education entry and no skills", () => {
    const draft = emptyDraft();
    expect(draft.educations).toHaveLength(1);
    expect(draft.skills).toEqual([]);
  });

  it("falls back to an empty draft when no profile exists", () => {
    expect(draftFromProfile(null)).toEqual(emptyDraft());
  });

  it("removes blank entries before saving", () => {
    const draft = emptyDraft();
    draft.experiences = [emptyExperience(), { ...emptyExperience(), company: "Acme" }];
    draft.projects = [emptyProject(), { ...emptyProject(), name: "Tracker" }];
    const cleaned = cleanDraft(draft);
    expect(cleaned.educations).toHaveLength(0);
    expect(cleaned.experiences).toHaveLength(1);
    expect(cleaned.projects).toHaveLength(1);
  });
});
