import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import auth
from .config import get_settings
from .db import close_pool, migrate
from .routers import billing, listings, misc, photos

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    applied = migrate()
    if applied:
        logging.info("migrations applied: %s", applied)
    yield
    close_pool()


s = get_settings()
app = FastAPI(title="Flatmate Finder API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=s.cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth.router, listings.router, photos.router, billing.router, misc.router):
    app.include_router(r)

if s.storage_mode == "local":
    Path(s.upload_dir).mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=s.upload_dir), name="uploads")


@app.get("/health")
def health():
    return {"ok": True}
