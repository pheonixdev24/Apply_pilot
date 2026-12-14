import type { Education, Experience, Profile, ProfileDraft, Project } from "./types";

export const emptyEducation = (): Education => ({
  institution: "",
  degree: "",
  specialization: "",
  graduation_year: null,
  notes: "",
});

export const emptyExperience = (): Experience => ({
  company: "",
  title: "",
  kind: "job",
  start_date: "",
  end_date: "",
  description: "",
});

export const emptyProject = (): Project => ({ name: "", description: "", technologies: "", url: "" });

export const emptyDraft = (): ProfileDraft => ({
  full_name: "",
  email: "",
  phone: "",
  city: "",
  state: "",
  country: "India",
  educations: [emptyEducation()],
  skills: [],
  experiences: [],
  projects: [],
});

export function draftFromProfile(profile: Profile | null): ProfileDraft {
  if (!profile) return emptyDraft();
  return {
    full_name: profile.full_name,
    email: profile.email,
    phone: profile.phone,
    city: profile.city,
    state: profile.state,
    country: profile.country,
    educations: profile.educations.length ? profile.educations.map(({ institution, degree, specialization, graduation_year, notes }) => ({ institution, degree, specialization, graduation_year, notes })) : [emptyEducation()],
    skills: profile.skills.map(({ name, category }) => ({ name, category })),
    experiences: profile.experiences.map(({ company, title, kind, start_date, end_date, description }) => ({ company, title, kind, start_date, end_date, description })),
    projects: profile.projects.map(({ name, description, technologies, url }) => ({ name, description, technologies, url })),
  };
}

export function cleanDraft(draft: ProfileDraft): ProfileDraft {
  return {
    ...draft,
    educations: draft.educations.filter((item) => item.institution.trim() || item.degree.trim()),
    experiences: draft.experiences.filter((item) => item.company.trim() || item.title.trim()),
    projects: draft.projects.filter((item) => item.name.trim()),
  };
}
