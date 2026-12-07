from fastapi import APIRouter

from app.api.v1.admin.assignment import assignment_router
from app.api.v1.admin.queue import queue_router

admin_router = APIRouter(prefix="/admin")
admin_router.include_router(assignment_router)
admin_router.include_router(queue_router)
