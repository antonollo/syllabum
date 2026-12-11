from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Basic liveness endpoint confirming the API process is responsive."""
    return {"status": "ok"}
