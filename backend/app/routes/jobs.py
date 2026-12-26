from fastapi import APIRouter
from starlette.concurrency import run_in_threadpool

from app.data.sample_data import JOB_TEMPLATES
from app.schemas import ExtractRequest, JobProfile, JobTemplate
from app.services.skill_extractor import build_job_profile

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/templates", response_model=list[JobTemplate])
def list_templates() -> list[JobTemplate]:
    return [JobTemplate(**t) for t in JOB_TEMPLATES]


@router.post("/extract", response_model=JobProfile)
async def extract_job_profile(body: ExtractRequest) -> JobProfile:
    """Live skill extraction for the job description editor. Accepts partial
    text; returns an empty profile for blank input rather than an error."""
    text = body.text.strip()
    if not text:
        return JobProfile(skills=[], keyphrases=[], requirements=[], word_count=0)
    return await run_in_threadpool(build_job_profile, text)
