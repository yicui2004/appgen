"""User preference manager for learning and applying user styles."""

from dataclasses import dataclass
from typing import Optional
from .vector_store import get_vector_store, SearchResult


@dataclass
class UserPreferences:
    """Aggregated user preferences for code generation."""
    user_id: str
    theme: Optional[str] = None  # "dark", "light", "colorful"
    color_scheme: Optional[str] = None  # "blue", "purple", "warm", etc.
    ui_style: Optional[str] = None  # "minimal", "detailed", "playful"
    animation_level: Optional[str] = None  # "none", "subtle", "rich"
    app_types: list[str] = None  # Preferred app categories
    code_patterns: list[str] = None  # Learned code patterns
    raw_preferences: list[SearchResult] = None

    def to_prompt_context(self) -> str:
        """Convert preferences to context for code generation prompt."""
        parts = []

        if self.theme:
            parts.append(f"- Theme: {self.theme}")
        if self.color_scheme:
            parts.append(f"- Color scheme: {self.color_scheme}")
        if self.ui_style:
            parts.append(f"- UI style: {self.ui_style}")
        if self.animation_level:
            parts.append(f"- Animations: {self.animation_level}")
        if self.app_types:
            parts.append(f"- Preferred app types: {', '.join(self.app_types)}")

        if not parts:
            return ""

        return "User preferences:\n" + "\n".join(parts)


class PreferenceManager:
    """Manages user preferences with learning and retrieval."""

    def __init__(self):
        self.store = get_vector_store()

    def get_user_preferences(self, user_id: str) -> UserPreferences:
        """Get aggregated preferences for a user."""
        raw_prefs = self.store.get_preferences(user_id)

        prefs = UserPreferences(
            user_id=user_id,
            raw_preferences=raw_prefs,
            app_types=[],
            code_patterns=[],
        )

        # Parse raw preferences
        for pref in raw_prefs:
            ptype = pref.metadata.get("preference_type", "")
            if ptype == "theme":
                prefs.theme = pref.metadata.get("value")
            elif ptype == "color_scheme":
                prefs.color_scheme = pref.metadata.get("value")
            elif ptype == "ui_style":
                prefs.ui_style = pref.metadata.get("value")
            elif ptype == "animation_level":
                prefs.animation_level = pref.metadata.get("value")
            elif ptype == "app_type":
                prefs.app_types.append(pref.metadata.get("value"))
            elif ptype == "code_pattern":
                prefs.code_patterns.append(pref.document)

        return prefs

    def learn_from_generation(
        self,
        user_id: str,
        prompt: str,
        code: str,
        score: float,
    ) -> None:
        """Learn preferences from a successful generation."""
        if score < 7.0:
            return  # Only learn from good generations

        # Analyze code for patterns
        patterns_found = []

        if "dark" in code.lower() or "#1" in code or "#2" in code:
            patterns_found.append(("theme", "dark"))
        elif "light" in code.lower() or "#f" in code.lower():
            patterns_found.append(("theme", "light"))

        if "animation" in code.lower() or "transition" in code.lower():
            patterns_found.append(("animation_level", "rich"))

        if "linear-gradient" in code.lower():
            patterns_found.append(("ui_style", "colorful"))

        # Determine app type from prompt
        prompt_lower = prompt.lower()
        if any(w in prompt_lower for w in ["game", "play", "score", "level"]):
            patterns_found.append(("app_type", "game"))
        elif any(w in prompt_lower for w in ["diary", "note", "track", "log"]):
            patterns_found.append(("app_type", "productivity"))
        elif any(w in prompt_lower for w in ["timer", "clock", "pomodoro"]):
            patterns_found.append(("app_type", "utility"))

        # Store learned preferences
        for ptype, value in patterns_found:
            self.store.set_preference(
                user_id=user_id,
                preference_type=ptype,
                description=f"User prefers {ptype}: {value}",
                details={"value": value, "learned_from": "generation"},
            )

    def set_explicit_preference(
        self,
        user_id: str,
        preference_type: str,
        value: str,
    ) -> None:
        """Set an explicit user preference."""
        self.store.set_preference(
            user_id=user_id,
            preference_type=preference_type,
            description=f"User explicitly set {preference_type}: {value}",
            details={"value": value, "source": "explicit"},
        )

    def get_relevant_patterns(
        self,
        user_id: str,
        prompt: str,
        n_results: int = 3,
    ) -> list[SearchResult]:
        """Get code patterns relevant to the current prompt."""
        return self.store.search_patterns(
            query=prompt,
            user_id=user_id,
            n_results=n_results,
        )
