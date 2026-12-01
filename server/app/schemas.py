"""请求/响应模型。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class ResolveRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    platform: str | None = None
    refresh: bool = False


class GenerateRequest(BaseModel):
    software_id: int | None = None
    query: str | None = None
    version: str = Field(default="latest", max_length=80)
    platform: str = Field(default="windows", max_length=20)
    force: bool = False


class FeedbackRequest(BaseModel):
    rating: str = Field(pattern="^(valid|invalid)$")
    comment: str = Field(default="", max_length=2000)


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class PlanUpdateRequest(BaseModel):
    markdown: str = Field(min_length=1)


class FeedbackResolveRequest(BaseModel):
    resolved: bool = True
