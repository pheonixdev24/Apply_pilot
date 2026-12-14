import json
import re

from app.models.bot import BotSettings, Job
from app.models.profile import Profile
from app.models.resume import Resume
from app.services.section_parser import SKILL_VOCABULARY, find_skills

STOPWORDS = {
    "and", "the", "for", "with", "you", "your", "are", "this", "that", "from", "have", "will",
    "our", "we", "can", "all", "not", "but", "who", "what", "when", "where", "how", "work",
    "team", "role", "job", "looking", "build", "building", "experience", "years", "using",
    "strong", "good", "skills", "knowledge", "ability", "working", "including", "such", "into",
}

EXTRA_KEYWORDS = [
    "Microservices", "CI/CD", "GraphQL", "gRPC", "Terraform", "Linux", "Agile", "Scrum",
    "Machine Learning", "Deep Learning", "NLP", "LLM", "Data Engineering", "ETL", "Spark",
    "Kafka", "RabbitMQ", "Celery", "HTML", "CSS", "Sass", "Redux", "Vite", "Playwright",
    "Cypress", "Jest", "Pytest", "Unit Testing", "OAuth", "JWT", "Distributed Systems",
]


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9+#.]{2,}", text.lower())
        if tok not in STOPWORDS and len(tok) >= 2
    }


def extract_job_skills(title: str, description: str, tags: list[str] | None = None) -> list[str]:
    combined = f"{title}\n{' '.join(tags or [])}\n{description}"
    found = [item["name"] for item in find_skills(combined)]
    seen_lower = {s.lower() for s in found}
    for kw in EXTRA_KEYWORDS:
        pattern = r"(?<![A-Za-z0-9+#.])" + re.escape(kw) + r"(?![A-Za-z0-9+#])"
        if kw.lower() not in seen_lower and re.search(pattern, combined, flags=re.IGNORECASE):
            found.append(kw)
            seen_lower.add(kw.lower())
    for tag in tags or []:
        cleaned = tag.strip()
        if cleaned and len(cleaned) <= 32 and cleaned.lower() not in seen_lower:
            # Include explicit short technical tags
            if any(cleaned.lower() == s.lower() for cat in SKILL_VOCABULARY.values() for s in cat) or len(cleaned.split()) <= 2:
                found.append(cleaned)
                seen_lower.add(cleaned.lower())
    return found


def build_candidate_corpus(profile: Profile | None, latest_resume: Resume | None) -> tuple[set[str], set[str], str]:
    """Return (candidate_skill_lower_set, candidate_tokens, candidate_role_text)."""
    skills_lower: set[str] = set()
    parts: list[str] = []
    role_parts: list[str] = []

    if profile:
        for skill in profile.skills:
            skills_lower.add(skill.name.strip().lower())
            parts.append(skill.name)
        for exp in profile.experiences:
            parts.extend([exp.title, exp.company, exp.description])
            role_parts.append(exp.title)
        for proj in profile.projects:
            parts.extend([proj.name, proj.technologies, proj.description])
        for edu in profile.educations:
            parts.extend([edu.degree, edu.specialization, edu.notes])
        parts.extend([profile.city, profile.state, profile.country])

    if latest_resume and latest_resume.extracted_text:
        parts.append(latest_resume.extracted_text)
        for detected in find_skills(latest_resume.extracted_text):
            skills_lower.add(detected["name"].lower())

    corpus_text = "\n".join(p for p in parts if p)
    tokens = _tokenize(corpus_text)
    # Add skills found directly inside projects/experience text
    for item in find_skills(corpus_text):
        skills_lower.add(item["name"].lower())

    # Baseline CS + Python + SQL expertise before onboarding profile is saved
    if not skills_lower:
        skills_lower.update({"python", "sql"})
        tokens.update({"python", "sql", "computer", "science", "backend", "software", "data"})
        if not role_parts:
            role_parts = "Computer Science Python SQL Developer"

    return skills_lower, tokens, " ".join(role_parts)


def score_job(
    job: Job,
    profile: Profile | None,
    latest_resume: Resume | None,
    settings: BotSettings,
) -> dict:
    """Compute transparent 0-100 match score, matched skills, missing skills, and summary."""
    tags = []
    try:
        tags = json.loads(job.tags or "[]")
    except ValueError:
        tags = []

    job_skills = extract_job_skills(job.title, job.description, tags)
    cand_skills, cand_tokens, cand_roles = build_candidate_corpus(profile, latest_resume)

    matched: list[str] = []
    missing: list[str] = []
    for skill in job_skills:
        s_low = skill.lower()
        if s_low in cand_skills or s_low in cand_tokens:
            matched.append(skill)
        else:
            missing.append(skill)

    # 1. Skill score (0..55)
    if job_skills:
        skill_ratio = len(matched) / len(job_skills)
        skill_points = min(55.0, skill_ratio * 55.0 + min(len(matched), 4) * 2.5)
    else:
        skill_points = 18.0 if cand_skills else 10.0

    # 2. Title / Target role relevance (0..25)
    target_roles = [r.strip() for r in re.split(r"[,\n]+", settings.target_roles or "") if r.strip()]
    title_tokens = _tokenize(job.title)
    role_tokens = _tokenize(" ".join(target_roles) + " " + cand_roles)
    if title_tokens and role_tokens:
        overlap = len(title_tokens & role_tokens)
        role_points = min(25.0, (overlap / max(len(title_tokens), 1)) * 25.0 + (5.0 if overlap > 0 else 0.0))
    else:
        role_points = 12.0

    # 3. Location / Remote fit (0..10)
    pref_locs = [loc.strip().lower() for loc in re.split(r"[,\n]+", settings.preferred_locations or "") if loc.strip()]
    job_loc_low = (job.location or "").lower()
    if job.remote or "remote" in job_loc_low or not pref_locs:
        location_points = 10.0 if (job.remote or "remote" in job_loc_low or not settings.remote_only) else 3.0
    elif any(loc in job_loc_low for loc in pref_locs):
        location_points = 10.0
    elif profile and profile.city and profile.city.lower() in job_loc_low:
        location_points = 10.0
    elif settings.remote_only:
        location_points = 1.0
    else:
        location_points = 5.0

    # 4. General description keyword alignment (0..10)
    desc_tokens = _tokenize(f"{job.title} {job.description}")
    if desc_tokens and cand_tokens:
        desc_overlap = len(desc_tokens & cand_tokens)
        keyword_points = min(10.0, (desc_overlap / min(len(desc_tokens), 40)) * 18.0)
    else:
        keyword_points = 4.0

    total = round(min(100.0, max(0.0, skill_points + role_points + location_points + keyword_points)), 1)

    if matched:
        summary = f"Matched {len(matched)}/{len(job_skills)} detected skills ({', '.join(matched[:5])})."
    elif job_skills:
        summary = f"0/{len(job_skills)} detected skills matched; missing {', '.join(missing[:4])}."
    else:
        summary = "Scored via role title, location, and resume keyword alignment."

    if missing and matched:
        summary += f" Missing: {', '.join(missing[:4])}."

    return {
        "match_score": total,
        "matched_skills": matched,
        "missing_skills": missing,
        "match_summary": summary,
    }


def apply_score_to_job(
    job: Job,
    profile: Profile | None,
    latest_resume: Resume | None,
    settings: BotSettings,
) -> Job:
    result = score_job(job, profile, latest_resume, settings)
    job.match_score = result["match_score"]
    job.matched_skills = json.dumps(result["matched_skills"])
    job.missing_skills = json.dumps(result["missing_skills"])
    job.match_summary = result["match_summary"]
    if job.status == "discovered":
        job.status = "matched" if job.match_score >= settings.min_match_score else "discovered"
    return job
