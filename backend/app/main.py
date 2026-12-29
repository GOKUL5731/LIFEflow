import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import asyncio
from contextlib import asynccontextmanager

from app.api.routes import router
from app.database.base import Base
from app.database.migrations import run_sqlite_migrations
from app.database.session import engine
from app.models import *  # noqa: F403

Base.metadata.create_all(bind=engine)
run_sqlite_migrations()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    try:
        from app.services.reminder_worker import start_reminder_worker
        asyncio.create_task(start_reminder_worker())
    except ImportError:
        print("Reminder worker not available")
    yield
    # Shutdown
    try:
        from app.services.reminder_worker import stop_reminder_worker
        await stop_reminder_worker()
    except ImportError:
        pass


app = FastAPI(title="LIFEflow AI", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
