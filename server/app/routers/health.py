from fastapi import APIRouter, Request, Response, status

from ..database import database_is_reachable

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health")
def health(request: Request, response: Response) -> dict[str, str]:
    mqtt_service = getattr(request.app.state, "mqtt_service", None)
    if mqtt_service is None:
        mqtt = "disabled"
    else:
        mqtt = "connected" if mqtt_service.connected else "disconnected"

    if database_is_reachable():
        return {"status": "ok", "database": "ok", "mqtt": mqtt}
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "degraded", "database": "unavailable", "mqtt": mqtt}
