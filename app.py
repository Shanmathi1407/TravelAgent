"""FastAPI backend serving the AI Travel Planning Assistant frontend and API."""

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from groq import GroqError
from pydantic import BaseModel, Field

from orchestrator import plan_trip

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "Frontend"

app = FastAPI(title="AI Travel Planning Assistant")
if FRONTEND_DIR.exists():
    app.mount("/Frontend", StaticFiles(directory=str(FRONTEND_DIR)), name="Frontend")


class TripRequest(BaseModel):
    destination: str = Field(..., min_length=1, max_length=100)
    starting_location: str = Field(..., min_length=1, max_length=100)
    days: int = Field(..., ge=1, le=30)
    travellers: int = Field(..., ge=1, le=20)
    budget: str = Field(..., min_length=1, max_length=50)


@app.get("/")
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/plan")
def generate_plan(payload: TripRequest) -> dict:
    try:
        return plan_trip(
            destination=payload.destination,
            starting_location=payload.starting_location,
            days=payload.days,
            travellers=payload.travellers,
            budget=payload.budget,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GroqError as exc:
        raise HTTPException(status_code=502, detail=f"Groq API error: {exc}") from exc


if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=int(os.getenv("PORT") or "8000"))
