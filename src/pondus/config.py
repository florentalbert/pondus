# src/pondus/config.py
"""Réglages communs et assemblage des options du SDK (fourni)."""
import os
from dataclasses import dataclass
from importlib.resources import files
from typing import Any

MODEL_DEV = "claude-haiku-5-5"
MODEL_QUALITY = "claude-sonnet-5-5"


@dataclass(frozen=True)
class Settings:
    model: str = MODEL_DEV
    max_turns: int = 10
    max_budget_usd: float = 0.50
    effort: str | None = None  # "low", "medium", "high"… None : valeur par défaut du CLI


def coach_prompt() -> str:
    return (files("pondus") / "prompts" / "coach.md").read_text(encoding="utf-8")


def require_api_key() -> None:
    """Refuse de démarrer sans clé : pas d'appel facturé par surprise sur un autre compte."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY absente : lance la commande avec `uv run --env-file .env`.")


def merge_options(*parts: dict[str, Any]) -> dict[str, Any]:
    """Fusionne des morceaux d'options : les listes s'ajoutent, les dictionnaires se combinent.

    Chaque étape du tuto fournit son morceau (outils, hooks, sous-agents…) ;
    cette fonction les assemble avant de construire ClaudeAgentOptions(**merged).
    La fusion est récursive : deux étapes peuvent chacune ajouter un hook PreToolUse.
    """
    merged: dict[str, Any] = {}
    for part in parts:
        for key, value in part.items():
            current = merged.get(key)
            if isinstance(value, list) and isinstance(current, list):
                merged[key] = current + [v for v in value if v not in current]
            elif isinstance(value, dict) and isinstance(current, dict):
                merged[key] = merge_options(current, value)
            else:
                merged[key] = value
    return merged
