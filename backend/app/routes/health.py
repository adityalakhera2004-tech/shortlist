from fastapi import APIRouter

from app.config import settings
from app.observability import batch_limiter, metrics
from app.schemas import HealthResponse
from app.services.semantic import get_engine_manager

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    manager = get_engine_manager()
    return HealthResponse(
        status="ok",
        version=settings.version,
        engine=manager.name,
        engine_status=manager.status,
        engine_detail=manager.detail,
        semantic_weight=settings.semantic_weight,
        limits={
            "max_file_mb": settings.max_file_mb,
            "max_request_mb": settings.max_request_mb,
            "max_files": settings.max_files,
            "max_concurrent_batches": settings.max_concurrent_batches,
            "min_jd_chars": settings.min_jd_chars,
            "max_jd_chars": settings.max_jd_chars,
            "formats": [".pdf", ".docx"],
        },
    )


@router.get("/metrics")
def get_metrics() -> dict:
    """Process-local counters and recent stage latencies (p50/p95 over the last 1,000 samples)."""
    snapshot = metrics.snapshot()
    snapshot["active_batches"] = batch_limiter.active
    snapshot["engine"] = {"name": get_engine_manager().name, "status": get_engine_manager().status}
    return snapshot
