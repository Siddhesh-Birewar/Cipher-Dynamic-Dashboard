from fastapi import APIRouter

from app.api.v1.admin.router import admin_router
from app.api.v1.shared.analytics_reports import analytics_reports_router
from app.api.v1.shared.auth import auth_router
from app.api.v1.shared.communication import communication_router
from app.api.v1.shared.evidence import evidence_router
from app.api.v1.shared.grievances import dashboard_router, grievances_router
from app.api.v1.shared.health import system_router
from app.api.v1.shared.historical_duplicates import historical_duplicates_router
from app.api.v1.shared.location import location_router
from app.api.v1.shared.sla import sla_router
from app.api.v1.shared.workflow import workflow_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(system_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(grievances_router)
api_v1_router.include_router(evidence_router)
api_v1_router.include_router(location_router)
api_v1_router.include_router(historical_duplicates_router)
api_v1_router.include_router(sla_router)
api_v1_router.include_router(workflow_router)
api_v1_router.include_router(communication_router)
api_v1_router.include_router(analytics_reports_router)
api_v1_router.include_router(admin_router)
