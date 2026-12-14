from app.services.section_parser import detect_heading, find_skills, parse_resume, split_sections


def test_headings_are_detected_in_any_case_and_punctuation():
    assert detect_heading("TECHNICAL SKILLS") == "skills"
    assert detect_heading("Work Experience:") == "experience"
    assert detect_heading("Academic Projects") == "projects"
    assert detect_heading("I have experience with Python and many other things in many places") is None


def test_sections_are_split_with_content():
    text = "Jane\nSKILLS\nPython\nEDUCATION\nB.E."
    sections = split_sections(text)
    assert sections["skills"] == "Python"
    assert sections["education"] == "B.E."
    assert sections["header"] == "Jane"


def test_skill_detection_avoids_partial_matches():
    names = [skill["name"] for skill in find_skills("Experienced with JavaScript and Gopher protocol")]
    assert "JavaScript" in names
    assert "Java" not in names
    assert "Go" not in names


def test_cplusplus_and_csharp_are_detected():
    names = [skill["name"] for skill in find_skills("C++ and C# developer")]
    assert "C++" in names and "C#" in names


def test_empty_text_produces_warning():
    result = parse_resume("")
    assert result["warnings"]


def test_text_without_headings_produces_warning():
    result = parse_resume("Just a paragraph with no headings at all.")
    assert any("section headings" in warning for warning in result["warnings"])
