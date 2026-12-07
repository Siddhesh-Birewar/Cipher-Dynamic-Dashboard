from fastapi import Request

from app.services.admin_grievance_service import AdminGrievanceService


def get_admin_service(request: Request) -> AdminGrievanceService:
    cached = getattr(request.app.state, "admin_grievance_service", None)
    if isinstance(cached, AdminGrievanceService):
        return cached
    service = AdminGrievanceService(
        repo=request.app.state.grievance_repo,
        audit_log=request.app.state.audit_log,
        registry=getattr(request.app.state, "config_registry", None),
        prediction_service=getattr(request.app.state, "resolution_prediction_service", None),
    )
    request.app.state.admin_grievance_service = service
    return service
