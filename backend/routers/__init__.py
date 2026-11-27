from fastapi import APIRouter

from routers.assigned import router as assigned_router
from routers.auth import router as auth_router
from routers.cewb_generation import router as cewb_generation_router
from routers.consolidated import router as consolidated_router
from routers.ewaybills import router as ewaybills_router
from routers.extension import router as extension_router
from routers.health import router as health_router
from routers.vehicle_update import router as vehicle_update_router
from routers.ws import router as ws_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["Health"])
api_router.include_router(auth_router)
api_router.include_router(extension_router)
api_router.include_router(ewaybills_router)
api_router.include_router(cewb_generation_router)
api_router.include_router(consolidated_router)
api_router.include_router(assigned_router)
api_router.include_router(vehicle_update_router)
api_router.include_router(ws_router, tags=["WebSocket"])
