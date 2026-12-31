
from fastapi import APIRouter

from app.api.v1.pdf_splitter import router as pdf_splitter_router


api_router = APIRouter()

api_router.include_router(
    pdf_splitter_router,
    prefix="/pdf-split",
    tags=["PDF Splitter"],
)
