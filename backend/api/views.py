from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .serializers import UploadSerializer
from ai_pipeline.parser import parse_resume, parse_jd, analyze_skill_gap
from ai_pipeline.learning_path import generate_learning_path


@api_view(['GET'])
def health_check(request):
    return Response({
        "status": "ok",
        "message": "Adaptive Onboarding Engine API is running."
    }, status=status.HTTP_200_OK)


@api_view(['POST'])
def analyze_and_generate(request):
    """
    POST /api/analyze/
    Accepts EITHER:
      - PDF files  : multipart/form-data with resume + job_description files
      - Plain text : JSON with resume_text + jd_text fields
    """

    # ── Detect input mode ─────────────────────────────────────
    resume_file = request.FILES.get('resume')
    jd_file     = request.FILES.get('job_description')
    resume_text = request.data.get('resume_text', '').strip()
    jd_text     = request.data.get('jd_text', '').strip()

    has_files = resume_file and jd_file
    has_text  = resume_text and jd_text

    if not has_files and not has_text:
        return Response(
            {"error": "Provide either PDF files (resume + job_description) or text (resume_text + jd_text)."},
            status=status.HTTP_400_BAD_REQUEST
        )

    # ── STEP 2: Parse resume ───────────────────────────────────
    try:
        if has_files:
            resume_data = parse_resume(resume_file)
        else:
            resume_data = parse_resume_text(resume_text)
    except Exception as e:
        return Response(
            {"error": "Failed to parse resume.", "details": str(e)},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY
        )

    # ── STEP 3: Parse job description ─────────────────────────
    try:
        if has_files:
            jd_data = parse_jd(jd_file)
        else:
            jd_data = parse_jd_text(jd_text)
    except Exception as e:
        return Response(
            {"error": "Failed to parse job description.", "details": str(e)},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY
        )

    # ── STEP 4: Skill gap analysis ─────────────────────────────
    try:
        skill_gap_data = analyze_skill_gap(resume_data, jd_data)
    except Exception as e:
        return Response(
            {"error": "Skill gap analysis failed.", "details": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    # ── STEP 5: Generate learning path ─────────────────────────
    try:
        learning_path = generate_learning_path(skill_gap_data)
    except Exception as e:
        return Response(
            {"error": "Learning path generation failed.", "details": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    # ── STEP 6: Return response ────────────────────────────────
    return Response({
        "candidate_name":   resume_data.get("name", "Candidate"),
        "experience_years": resume_data.get("experience_years", 0),
        "experience_level": resume_data.get("experience_level", "fresher"),
        "job_title":        jd_data.get("job_title", "Target Role"),
        "candidate_skills": resume_data.get("skills", []),
        "required_skills":  jd_data.get("required_skills", []),
        "skill_gaps":       skill_gap_data.get("gaps", []),
        "matched_skills":   skill_gap_data.get("matched_skills", []),
        "gap_severity":     skill_gap_data.get("gap_severity", "medium"),
        "learning_path":    learning_path.get("steps", []),
        "reasoning_trace":  learning_path.get("reasoning_trace", ""),
        "summary":          learning_path.get("summary", {}),
    }, status=status.HTTP_200_OK)


# ── Text parsers (no PDF needed) ───────────────────────────────

def parse_resume_text(text: str) -> dict:
    """Same as parse_resume() but takes plain text instead of PDF."""
    from groq import Groq
    import os
    import json

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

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
4. Return ONLY valid JSON, nothing else

Resume:
{text}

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

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


def parse_jd_text(text: str) -> dict:
    """Same as parse_jd() but takes plain text instead of PDF."""
    from groq import Groq
    import os
    import json

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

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
{text}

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

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())