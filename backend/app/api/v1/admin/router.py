from fastapi import APIRouter

from app.api.v1.admin.assignment import assignment_router

admin_router = APIRouter(prefix="/admin")
admin_router.include_router(assignment_router)
