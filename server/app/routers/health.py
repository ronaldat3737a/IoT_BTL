from fastapi import APIRouter, Response, status

from ..database import database_is_reachable

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health")
def health(response: Response) -> dict[str, str]:
    if database_is_reachable():
        return {"status": "ok", "database": "ok"}
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "degraded", "database": "unavailable"}
