import pdfplumber
from groq import Groq
import json
import os


def _extract_text_from_pdf(pdf_file) -> str:
    text = ""
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text.strip()


def _get_client():
    return Groq(api_key=os.getenv("GROQ_API_KEY"))


def _clean_json(raw_output):
    raw_output = raw_output.strip()
    if raw_output.startswith("```"):
        raw_output = raw_output.split("```")[1]
        if raw_output.startswith("json"):
            raw_output = raw_output[4:]
    return raw_output.strip()


def parse_resume(pdf_file) -> dict:
    raw_text = _extract_text_from_pdf(pdf_file)
    client = _get_client()

    prompt = f"""
You are an expert resume parser and skills assessor.

Analyze this resume and extract the candidate's skills.
Map each skill to the closest O*NET standard skill name from this list:

O*NET Standard Skill Names (use EXACTLY these names):
- "Programming" (Python, Java, C++, coding, software development)
- "Critical Thinking" (problem solving, analytical thinking, logic)
- "Systems Analysis" (system design, architecture, requirements analysis)
- "Reading Comprehension" (technical documentation, research, reading)
- "Active Listening" (communication, teamwork, collaboration)
- "Troubleshooting" (debugging, issue resolution, error fixing)
- "Complex Problem Solving" (algorithms, competitive programming, optimization)
- "Systems Evaluation" (testing, performance evaluation, benchmarking)
- "Mathematics" (statistics, discrete math, probability, calculus)
- "Operations Analysis" (data analysis, business analysis, reporting)
- "Monitoring" (project tracking, performance monitoring, dashboards)
- "Judgment and Decision Making" (decision making, prioritization)
- "Coordination" (project management, team coordination, agile)
- "Writing" (documentation, technical writing, reports)

Proficiency levels:
- "beginner" = knows basics, limited or no project experience
- "intermediate" = used in real projects, solid understanding
- "expert" = multiple complex projects, deep expertise

Rules:
1. Only include skills CLEARLY evidenced in the resume
2. Use EXACTLY the O*NET skill names from the list above
3. Do NOT invent skills not in the resume
4. A student with ML projects and competitions = intermediate Programming
5. Return ONLY valid JSON, nothing else

Resume:
{raw_text}

Return ONLY this exact JSON:
{{
    "name": "candidate full name",
    "experience_years": 0,
    "experience_level": "fresher",
    "skills": [
        {{
            "skill": "O*NET skill name",
            "level": "beginner/intermediate/expert",
            "evidence": "what in resume shows this"
        }}
    ]
}}
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1
    )

    raw_output = response.choices[0].message.content
    result = json.loads(_clean_json(raw_output))
    return result


def parse_jd(pdf_file) -> dict:
    raw_text = _extract_text_from_pdf(pdf_file)
    client = _get_client()

    prompt = f"""
You are an expert HR analyst and job description parser.

Analyze this job description and extract required skills.
Map each skill to the closest O*NET standard skill name from this list:

O*NET Standard Skill Names (use EXACTLY these names):
- "Programming" (Python, Java, C++, coding, software development)
- "Critical Thinking" (problem solving, analytical thinking, logic)
- "Systems Analysis" (system design, architecture, requirements analysis)
- "Reading Comprehension" (technical documentation, research, reading)
- "Active Listening" (communication, teamwork, collaboration)
- "Troubleshooting" (debugging, issue resolution, error fixing)
- "Complex Problem Solving" (algorithms, competitive programming, optimization)
- "Systems Evaluation" (testing, performance evaluation, benchmarking)
- "Mathematics" (statistics, discrete math, probability, calculus)
- "Operations Analysis" (data analysis, business analysis, reporting)
- "Monitoring" (project tracking, performance monitoring)
- "Judgment and Decision Making" (decision making, prioritization)
- "Coordination" (project management, team coordination, agile)
- "Writing" (documentation, technical writing)

Required level based on job seniority:
- Entry level (0-2 years) → "intermediate" for most skills
- Mid level (2-5 years) → "intermediate" to "expert"
- Senior level (5+ years) → "expert" for most skills

Rules:
1. Map ALL required skills from the JD to O*NET names
2. Use EXACTLY the O*NET skill names from the list above
3. Set required level based on job seniority
4. Return ONLY valid JSON, nothing else

Job Description:
{raw_text}

Return ONLY this exact JSON:
{{
    "job_title": "exact job title",
    "company": "company name",
    "experience_required": "X-Y years",
    "required_skills": [
        {{
            "skill": "O*NET skill name",
            "required_level": "beginner/intermediate/expert"
        }}
    ]
}}
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1
    )

    raw_output = response.choices[0].message.content
    result = json.loads(_clean_json(raw_output))
    return result


def analyze_skill_gap(resume_data: dict, jd_data: dict) -> dict:
    """
    Compare resume skills vs JD requirements
    Returns skill gaps with current and required levels
    """

    level_map = {
        "beginner": 1,
        "intermediate": 2,
        "expert": 3
    }

    # Build resume skill lookup
    resume_skills = {}
    for skill in resume_data.get("skills", []):
        skill_name = skill["skill"].lower()
        resume_skills[skill_name] = level_map.get(skill["level"], 0)

    gaps = []
    matched = []

    for req in jd_data.get("required_skills", []):
        skill_name = req["skill"]
        required_level = level_map.get(req["required_level"], 2)
        current_level = resume_skills.get(skill_name.lower(), 0)

        if current_level < required_level:
            gaps.append({
                "skill": skill_name,
                "current_level": current_level,
                "required_level": required_level,
                "gap_size": required_level - current_level
            })
        else:
            matched.append(skill_name)

    # Sort by gap size — biggest gaps first
    gaps.sort(key=lambda x: x["gap_size"], reverse=True)

    # Calculate severity
    total = len(jd_data.get("required_skills", []))
    gap_ratio = len(gaps) / total if total > 0 else 0

    if gap_ratio <= 0.3:
        gap_severity = "low"
    elif gap_ratio <= 0.6:
        gap_severity = "medium"
    else:
        gap_severity = "high"

    return {
        "candidate_name": resume_data.get("name", "Candidate"),
        "job_title": jd_data.get("job_title", "Professional Role"),
        "matched_skills": matched,
        "gaps": gaps,
        "gap_severity": gap_severity,
        "total_required": total,
        "total_gaps": len(gaps),
        "total_matched": len(matched)
    }