import re

SECTION_ALIASES = {
    "summary": ["summary", "profile", "objective", "career objective", "about me", "professional summary"],
    "education": ["education", "academic background", "academics", "qualifications"],
    "skills": ["skills", "technical skills", "core skills", "key skills", "technologies", "skill set"],
    "experience": ["experience", "work experience", "professional experience", "employment", "internships", "internship experience"],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "certifications": ["certifications", "certificates", "licenses", "courses"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "achievements and awards"],
    "languages": ["languages", "languages known"],
}

HEADING_LOOKUP = {alias: section for section, aliases in SECTION_ALIASES.items() for alias in aliases}

SKILL_VOCABULARY = {
    "language": ["Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go", "Rust", "Kotlin", "Swift", "PHP", "Ruby", "R", "Scala", "Bash"],
    "framework": ["React", "Angular", "Vue", "Node.js", "Express", "FastAPI", "Flask", "Django", "Spring Boot", "Next.js", "Tailwind CSS", "Bootstrap", "TensorFlow", "PyTorch", "scikit-learn", "LangChain"],
    "database": ["SQL", "MySQL", "PostgreSQL", "SQLite", "MongoDB", "Redis", "Oracle", "SQL Server", "Firebase"],
    "tool": ["Git", "GitHub", "Docker", "Kubernetes", "Linux", "AWS", "Azure", "GCP", "Postman", "Jira", "VS Code", "Pandas", "NumPy", "REST API", "Playwright", "Selenium"],
}

EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,11}\d(?!\d)")


def normalize_heading(line: str) -> str:
    cleaned = re.sub(r"[^A-Za-z ]", " ", line).strip().lower()
    return re.sub(r"\s+", " ", cleaned)


def detect_heading(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or len(stripped) > 40:
        return None
    return HEADING_LOOKUP.get(normalize_heading(stripped))


def split_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current = "header"
    sections[current] = []
    for line in text.splitlines():
        heading = detect_heading(line)
        if heading:
            current = heading
            sections.setdefault(current, [])
            continue
        sections[current].append(line)
    return {name: "\n".join(lines).strip() for name, lines in sections.items() if "\n".join(lines).strip()}


def find_emails(text: str) -> list[str]:
    return list(dict.fromkeys(EMAIL_PATTERN.findall(text)))


def find_phones(text: str) -> list[str]:
    found = [re.sub(r"\s+", " ", match.strip()) for match in PHONE_PATTERN.findall(text)]
    return list(dict.fromkeys(found))


def find_skills(text: str) -> list[dict[str, str]]:
    found = []
    for category, names in SKILL_VOCABULARY.items():
        for name in names:
            pattern = r"(?<![A-Za-z0-9+#.])" + re.escape(name) + r"(?![A-Za-z0-9+#])"
            if re.search(pattern, text, flags=re.IGNORECASE if len(name) > 2 else 0):
                found.append({"name": name, "category": category})
    return found


def parse_resume(text: str) -> dict:
    sections = split_sections(text)
    skill_source = sections.get("skills", "") + "\n" + sections.get("projects", "") + "\n" + sections.get("experience", "")
    warnings = []
    if not text.strip():
        warnings.append("No text could be extracted. The file may be a scanned image.")
    elif len(sections) <= 1:
        warnings.append("No standard section headings were found. Review the raw text and enter details manually.")
    return {
        "emails": find_emails(text),
        "phones": find_phones(text),
        "sections": sections,
        "detected_skills": find_skills(skill_source if skill_source.strip() else text),
        "raw_text": text,
        "warnings": warnings,
    }
