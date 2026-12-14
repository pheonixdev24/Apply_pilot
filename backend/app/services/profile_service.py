from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile import Education, Experience, Profile, Project, Skill
from app.schemas.profile import ProfileIn


def get_profile(db: Session) -> Profile | None:
    return db.scalars(select(Profile).limit(1)).first()


def get_or_create_profile(db: Session) -> Profile:
    profile = get_profile(db)
    if profile is None:
        profile = Profile()
        db.add(profile)
        db.commit()
    return profile


def save_profile(db: Session, data: ProfileIn) -> Profile:
    profile = get_or_create_profile(db)
    profile.full_name = data.full_name.strip()
    profile.email = data.email.strip()
    profile.phone = data.phone.strip()
    profile.city = data.city.strip()
    profile.state = data.state.strip()
    profile.country = data.country.strip()
    profile.confirmed = False
    profile.confirmed_at = None

    profile.educations = [Education(**item.model_dump()) for item in data.educations]
    profile.experiences = [Experience(**item.model_dump()) for item in data.experiences]
    profile.projects = [Project(**item.model_dump()) for item in data.projects]

    seen: set[str] = set()
    skills = []
    for item in data.skills:
        key = item.name.strip().lower()
        if key and key not in seen:
            seen.add(key)
            skills.append(Skill(name=item.name.strip(), category=item.category))
    profile.skills = skills

    db.commit()
    db.refresh(profile)
    return profile


def confirmation_problems(profile: Profile) -> list[str]:
    problems = []
    if not profile.full_name.strip():
        problems.append("Full name is required.")
    if not profile.email.strip() or "@" not in profile.email:
        problems.append("A valid email address is required.")
    if not profile.phone.strip():
        problems.append("Phone number is required.")
    if not profile.country.strip():
        problems.append("Country is required.")
    if not profile.educations:
        problems.append("Add at least one education entry.")
    if not profile.skills:
        problems.append("Add at least one skill.")
    return problems


def confirm_profile(db: Session, profile: Profile) -> Profile:
    profile.confirmed = True
    profile.confirmed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return profile


def delete_profile_data(db: Session) -> None:
    profile = get_profile(db)
    if profile is not None:
        db.delete(profile)
        db.commit()
