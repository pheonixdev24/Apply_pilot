import json
import textwrap
import uuid

import fitz
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.models.bot import BotSettings, Job, TailoredResume
from app.models.profile import Profile
from app.models.resume import Resume
from app.services.ai_client import generate_text


def _safe_json_list(raw: str) -> list[str]:
    try:
        data = json.loads(raw or "[]")
        return [str(x) for x in data] if isinstance(data, list) else []
    except ValueError:
        return []


def _prioritize_skills(profile: Profile, matched_skills: list[str]) -> list[str]:
    matched_lower = {s.lower() for s in matched_skills}
    ordered: list[str] = []
    seen: set[str] = set()
    for s in profile.skills:
        if s.name.lower() in matched_lower and s.name.lower() not in seen:
            ordered.append(s.name)
            seen.add(s.name.lower())
    for s in profile.skills:
        if s.name.lower() not in seen:
            ordered.append(s.name)
            seen.add(s.name.lower())
    return ordered


def _local_summary_and_cover(profile: Profile, job: Job, highlighted: list[str], matched: list[str]) -> tuple[str, str]:
    top_skills = ", ".join((matched or highlighted)[:6]) or "software development"
    exp_part = ""
    if profile.experiences:
        latest = profile.experiences[0]
        exp_part = f" with experience as {latest.title} at {latest.company}"
    elif profile.projects:
        exp_part = f" with hands-on project work including {profile.projects[0].name}"

    summary = (
        f"{profile.full_name} — Candidate targeting {job.title} at {job.company}{exp_part}. "
        f"Core strengths aligned to this role: {top_skills}."
    )
    cover = (
        f"Hello {job.company} Hiring Team,\n\n"
        f"I am excited to apply for the {job.title} role. My background aligns well with your requirements, "
        f"particularly in {top_skills}. "
        + (
            f"Most recently, as {profile.experiences[0].title} at {profile.experiences[0].company}, "
            f"I worked on {profile.experiences[0].description[:180].strip() or 'production systems and engineering deliverables'}. "
            if profile.experiences
            else ""
        )
        + "I would welcome the opportunity to contribute to your team.\n\n"
        f"Best regards,\n{profile.full_name}"
    )
    return summary, cover


def _render_tailored_pdf(
    profile: Profile,
    bot_settings: BotSettings,
    job: Job,
    summary_text: str,
    highlighted_skills: list[str],
) -> bytes:
    """Render a clean, single- or two-page ATS-friendly PDF resume using PyMuPDF."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)  # US Letter
    margin_x = 48
    max_width = 612 - 2 * margin_x
    y = 48.0

    def ensure_space(needed: float = 28.0) -> None:
        nonlocal page, y
        if y + needed > 744:
            page = doc.new_page(width=612, height=792)
            y = 48.0

    def write_line(text: str, *, fontsize: float = 10.5, bold: bool = False, color=(0.07, 0.12, 0.18), gap: float = 4.0) -> None:
        nonlocal y
        fontname = "hebo" if bold else "helv"
        chars_per_line = max(42, int(max_width / (fontsize * 0.52)))
        wrapped = textwrap.wrap(text, width=chars_per_line) or [""]
        for line in wrapped:
            ensure_space(fontsize + 6)
            page.insert_text((margin_x, y), line, fontname=fontname, fontsize=fontsize, color=color)
            y += fontsize * 1.32
        y += gap

    def write_heading(title: str) -> None:
        nonlocal y
        ensure_space(34)
        y += 6
        page.insert_text((margin_x, y), title.upper(), fontname="hebo", fontsize=11, color=(0.11, 0.31, 0.48))
        y += 5
        page.draw_line((margin_x, y), (612 - margin_x, y), color=(0.11, 0.31, 0.48), width=1.0)
        y += 12

    # Header
    write_line(profile.full_name or "Candidate Resume", fontsize=18, bold=True, gap=2)
    contact_parts = [p for p in [profile.email, profile.phone] if p]
    loc_parts = [p for p in [profile.city, profile.state, profile.country] if p]
    if loc_parts:
        contact_parts.append(", ".join(loc_parts))
    for link in [bot_settings.linkedin_url, bot_settings.github_url, bot_settings.portfolio_url]:
        if link:
            contact_parts.append(link)
    if contact_parts:
        write_line(" | ".join(contact_parts), fontsize=9.5, color=(0.24, 0.31, 0.38), gap=6)

    # Summary
    write_heading(f"Profile Summary — Tailored for {job.title}")
    write_line(summary_text, fontsize=10.2, gap=4)

    # Skills
    if highlighted_skills:
        write_heading("Technical Skills")
        write_line(", ".join(highlighted_skills), fontsize=10.2, gap=4)

    # Experience
    if profile.experiences:
        write_heading("Experience")
        for exp in profile.experiences:
            dates = " – ".join(p for p in [exp.start_date, exp.end_date or "Present"] if p)
            header = f"{exp.title} — {exp.company}" + (f" ({dates})" if dates else "")
            write_line(header, fontsize=10.5, bold=True, gap=1)
            if exp.description:
                write_line(exp.description, fontsize=9.8, gap=5)

    # Projects
    if profile.projects:
        write_heading("Projects")
        for proj in profile.projects:
            header = proj.name + (f" | {proj.technologies}" if proj.technologies else "")
            write_line(header, fontsize=10.5, bold=True, gap=1)
            if proj.description:
                write_line(proj.description, fontsize=9.8, gap=2)
            if proj.url:
                write_line(proj.url, fontsize=9.0, color=(0.11, 0.31, 0.48), gap=4)

    # Education
    if profile.educations:
        write_heading("Education")
        for edu in profile.educations:
            degree_line = " — ".join(p for p in [edu.degree, edu.specialization, edu.institution] if p)
            if edu.graduation_year:
                degree_line += f" ({edu.graduation_year})"
            write_line(degree_line, fontsize=10.2, bold=True, gap=1)
            if edu.notes:
                write_line(edu.notes, fontsize=9.5, gap=4)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def generate_tailored_resume(
    db: Session,
    job: Job,
    profile: Profile,
    bot_settings: BotSettings,
) -> TailoredResume:
    """Create a job-tailored PDF resume and cover note, persisted to storage/generated_resumes."""
    latest_resume = db.scalars(select(Resume).order_by(Resume.id.desc())).first()
    matched = _safe_json_list(job.matched_skills)
    missing = _safe_json_list(job.missing_skills)
    highlighted = _prioritize_skills(profile, matched)

    summary_text, cover_note = _local_summary_and_cover(profile, job, highlighted, matched)
    provider_used = "local"

    if bot_settings.ai_provider != "local":
        prompt = (
            f"Candidate: {profile.full_name}\n"
            f"Skills: {', '.join(highlighted)}\n"
            f"Job Title: {job.title} at {job.company}\n"
            f"Matched skills: {', '.join(matched)}\n"
            f"Job excerpt: {job.description[:1200]}\n\n"
            "Write two short sections labeled SUMMARY: (2-3 sentences tailored to this job) "
            "and COVER_NOTE: (1 concise paragraph, professional, truthful, no invented experience)."
        )
        ai_text, provider_used = generate_text(
            bot_settings,
            prompt,
            system="You are an honest career assistant. Never invent skills or experience the candidate does not have.",
        )
        if ai_text and "SUMMARY:" in ai_text and "COVER_NOTE:" in ai_text:
            after_sum = ai_text.split("SUMMARY:", 1)[1]
            ai_sum, ai_cov = after_sum.split("COVER_NOTE:", 1)
            if ai_sum.strip():
                summary_text = ai_sum.strip()
            if ai_cov.strip():
                cover_note = ai_cov.strip()

    pdf_bytes = _render_tailored_pdf(profile, bot_settings, job, summary_text, highlighted)
    app_settings.generated_resumes_dir.mkdir(parents=True, exist_ok=True)
    filename = f"tailored_job_{job.id}_{uuid.uuid4().hex[:8]}.pdf"
    (app_settings.generated_resumes_dir / filename).write_bytes(pdf_bytes)

    notes = f"Prioritized {len(matched)} matched skills."
    if missing:
        notes += f" Unmatched job keywords (not added): {', '.join(missing[:5])}."

    record = TailoredResume(
        job_id=job.id,
        base_resume_id=latest_resume.id if latest_resume else None,
        filename=filename,
        summary_text=summary_text,
        highlighted_skills=json.dumps(highlighted),
        cover_note=cover_note,
        tailoring_notes=notes,
        ai_provider_used=provider_used,
    )
    db.add(record)
    if job.status in ("discovered", "matched"):
        job.status = "tailored"
    db.commit()
    db.refresh(record)
    return record
