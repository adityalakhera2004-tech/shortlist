from fastapi import APIRouter
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from app.data.sample_data import SAMPLE_RESUMES, get_resume
from app.errors import AppError
from app.schemas import SampleResume
from app.services.sample_pdf import sample_file_name, sample_pdf_bytes

router = APIRouter(prefix="/samples", tags=["samples"])


@router.get("/resumes", response_model=list[SampleResume])
def list_sample_resumes() -> list[SampleResume]:
    return [
        SampleResume(id=str(r["id"]), file_name=sample_file_name(r), name=str(r["name"]), headline=str(r["headline"]))
        for r in SAMPLE_RESUMES
    ]


@router.get("/resumes/{resume_id}.pdf")
async def get_sample_resume_pdf(resume_id: str) -> Response:
    resume = get_resume(resume_id)
    if resume is None:
        raise AppError("not_found", f"No sample resume with id '{resume_id}'.", status_code=404)
    try:
        data = await run_in_threadpool(sample_pdf_bytes, resume_id)
    except ImportError as exc:
        raise AppError(
            "missing_dependency",
            "reportlab is required to generate sample PDFs. Run: pip install reportlab",
            status_code=500,
        ) from exc
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{sample_file_name(resume)}"'},
    )
