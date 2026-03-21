import sys
import os

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AI_ENGINE_PATH = os.path.join(BACKEND_DIR, 'ai_engine')
sys.path.insert(0, AI_ENGINE_PATH)

from main import run_ai_pipeline


def generate_learning_path(skill_gap_data: dict) -> dict:
    """
    Called by views.py with parser's skill gap output.
    Passes gaps directly to AI Engine 2 pipeline.

    Args:
        skill_gap_data: dict from analyze_skill_gap()
        {
            "candidate_name": "John Doe",
            "job_title": "Software Developer",
            "gaps": [
                {
                    "skill": "Systems Analysis",
                    "current_level": 0,
                    "required_level": 2,
                    "gap_size": 2
                }
            ],
            "gap_severity": "medium",
            "matched_skills": ["Programming", "Critical Thinking"]
        }

    Returns:
        {
            "steps": [...],
            "reasoning_trace": "...",
            "summary": {...}
        }
    """

    gaps      = skill_gap_data.get("gaps", [])
    job_title = skill_gap_data.get("job_title", "Professional Role")

    if not gaps:
        return {
            "steps": [],
            "reasoning_trace": "No skill gaps identified. The candidate meets all requirements for this role.",
            "summary": {
                "total_gaps": 0,
                "total_matched": len(skill_gap_data.get("matched_skills", [])),
                "message": "Candidate is ready for this role!"
            }
        }

    result = run_ai_pipeline(gaps, job_title)

    if not result.get("success"):
        raise Exception(
            "AI Engine 2 pipeline failed: " + result.get("error", "unknown error")
        )

    return {
        "steps":           result.get("learning_path", []),
        "reasoning_trace": result.get("reasoning_trace", ""),
        "summary":         result.get("summary", {})
    }