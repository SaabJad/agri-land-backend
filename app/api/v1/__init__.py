from fastapi import APIRouter
from app.api.v1 import farms

api_router = APIRouter()


api_router.include_router(farms.router)


