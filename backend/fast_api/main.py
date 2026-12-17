"""Run from backend/:  python -m uvicorn fast_api.main:app --port 8001"""
import os
from typing import List, Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .estimator import estimate

app = FastAPI(title="RevoCart Price Estimator")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ALLOWED_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["POST"],
    allow_headers=["*"],
)


class EstimateIn(BaseModel):
    mrp: float = Field(gt=0, le=10_000_000)
    age_months: int = Field(ge=0, le=240)
    condition: Literal["LIKE_NEW", "EXCELLENT", "GOOD"]
    accessories: List[Literal["box", "charger", "bill"]] = Field(default_factory=list)
    defects: List[Literal["screen", "battery", "camera", "speaker", "body"]] = Field(default_factory=list)


@app.post("/api/price-estimate/fast/")
def price_estimate(data: EstimateIn):
    return estimate(**data.model_dump())
