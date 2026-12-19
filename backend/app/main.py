"""FastAPI application entrypoint."""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import auth_router, availability, org, reports, roster

Base.metadata.create_all(bind=engine)

app = FastAPI(title="DATASTRAW Smart Roster API", version="1.0.0",
              description="Workforce rostering: CP-SAT scheduling + independent validation.")

CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in CORS_ORIGINS if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router, prefix="/api")
app.include_router(org.router, prefix="/api")
app.include_router(availability.router, prefix="/api")
app.include_router(roster.router, prefix="/api")
app.include_router(reports.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "datastraw-smart-roster"}


@app.get("/")
def root():
    return {"service": "DATASTRAW Smart Roster API", "docs": "/docs", "health": "/api/health"}
