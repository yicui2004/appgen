"""Preferences routes."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional

from .auth import require_user
from ..memory import PreferenceManager

router = APIRouter(prefix="/api/preferences", tags=["preferences"])


class PreferenceResponse(BaseModel):
    user_id: str
    theme: Optional[str] = None
    color_scheme: Optional[str] = None
    ui_style: Optional[str] = None
    animation_level: Optional[str] = None
    app_types: list[str] = []


class SetPreferenceRequest(BaseModel):
    preference_type: str  # theme, color_scheme, ui_style, animation_level
    value: str


@router.get("", response_model=PreferenceResponse)
async def get_preferences(user_id: str = Depends(require_user)):
    """Get user preferences."""
    manager = PreferenceManager()
    prefs = manager.get_user_preferences(user_id)

    return PreferenceResponse(
        user_id=user_id,
        theme=prefs.theme,
        color_scheme=prefs.color_scheme,
        ui_style=prefs.ui_style,
        animation_level=prefs.animation_level,
        app_types=prefs.app_types or [],
    )


@router.post("")
async def set_preference(
    request: SetPreferenceRequest,
    user_id: str = Depends(require_user),
):
    """Set a user preference."""
    manager = PreferenceManager()
    manager.set_explicit_preference(
        user_id=user_id,
        preference_type=request.preference_type,
        value=request.value,
    )

    return {"message": "Preference saved"}


@router.post("/learn/{generation_id}")
async def learn_from_generation(
    generation_id: str,
    user_id: str = Depends(require_user),
):
    """Learn preferences from a successful generation."""
    from ..db import get_generation

    gen = get_generation(generation_id)
    if not gen or gen.user_id != user_id:
        return {"message": "Generation not found"}

    if not gen.code or not gen.score:
        return {"message": "No code or score to learn from"}

    manager = PreferenceManager()
    manager.learn_from_generation(
        user_id=user_id,
        prompt=gen.prompt,
        code=gen.code,
        score=gen.score,
    )

    return {"message": "Learned from generation"}
