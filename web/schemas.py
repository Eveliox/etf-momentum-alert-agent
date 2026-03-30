"""Pydantic request/response models for the REST API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class AnalyzeRequest(BaseModel):
    symbols: list[str] = Field(..., min_length=1, max_length=25, description="Ticker symbols to analyze")

    @field_validator("symbols")
    @classmethod
    def normalize_symbols(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for s in v:
            t = s.strip().upper()
            if not t:
                continue
            if not t.replace(".", "").isalnum():
                raise ValueError(f"Invalid symbol: {s!r}")
            if t not in seen:
                seen.add(t)
                out.append(t)
        if not out:
            raise ValueError("At least one valid symbol is required")
        return out


class DefaultsResponse(BaseModel):
    symbols: list[str]
