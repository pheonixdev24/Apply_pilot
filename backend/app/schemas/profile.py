from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EducationIn(BaseModel):
    institution: str = Field(default="", max_length=200)
    degree: str = Field(default="", max_length=200)
    specialization: str = Field(default="", max_length=200)
    graduation_year: int | None = Field(default=None, ge=1950, le=2100)
    notes: str = Field(default="", max_length=2000)


class EducationOut(EducationIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class SkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="other", max_length=50)


class SkillOut(SkillIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class ExperienceIn(BaseModel):
    company: str = Field(default="", max_length=200)
    title: str = Field(default="", max_length=200)
    kind: str = Field(default="job", pattern="^(job|internship)$")
    start_date: str = Field(default="", max_length=30)
    end_date: str = Field(default="", max_length=30)
    description: str = Field(default="", max_length=4000)


class ExperienceOut(ExperienceIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class ProjectIn(BaseModel):
    name: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=4000)
    technologies: str = Field(default="", max_length=500)
    url: str = Field(default="", max_length=500)


class ProjectOut(ProjectIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class ProfileIn(BaseModel):
    full_name: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=40)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    country: str = Field(default="", max_length=100)
    educations: list[EducationIn] = []
    skills: list[SkillIn] = []
    experiences: list[ExperienceIn] = []
    projects: list[ProjectIn] = []


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: str
    city: str
    state: str
    country: str
    confirmed: bool
    confirmed_at: datetime | None
    educations: list[EducationOut]
    skills: list[SkillOut]
    experiences: list[ExperienceOut]
    projects: list[ProjectOut]


class ConfirmationProblems(BaseModel):
    problems: list[str]
