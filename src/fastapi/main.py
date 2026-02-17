"""FastAPI 앱: 라우트 등록."""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.fastapi.routes import auth, pages

app = FastAPI(title="이슈 트래커")

app.include_router(pages.router)
app.include_router(auth.router)
