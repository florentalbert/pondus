# src/pondus/api/tools.py
"""Les outils du coach pour l'API Messages (fourni) : définitions et exécution.

Ce sont les deux outils du coach, sans serveur MCP : avec l'API Messages, un outil
est une définition JSON envoyée dans `tools`, et c'est ton code qui l'exécute. Le jour 2
sert les mêmes outils au Claude Agent SDK, par un serveur MCP intégré (pondus/tools.py).
"""
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from pondus.analysis import summarize_workout, volume_report
from pondus.onus_api import ApiClient, OnusError

RECENT = "seances_recentes"
VOLUME = "volume_hebdo"

# Version 1 : des définitions minimales, les mêmes que celles du serveur MCP du jour 2. L'étape 4 les améliore.
TOOLS_V1: list[dict[str, Any]] = [
    {
        "name": RECENT,
        "description": "Liste compacte des dernières séances (date, exercices, séries de travail). "
                       "Pour répondre à « qu'ai-je fait récemment ? ». Pour le volume par muscle, utilise volume_hebdo.",
        "input_schema": {"type": "object",
                         "properties": {"limite": {"type": "integer", "minimum": 1, "maximum": 10,
                                                   "description": "Nombre de séances."}},
                         "required": ["limite"]},
    },
    {
        "name": VOLUME,
        "description": "Volume pondéré (séries) par groupe musculaire sur les dernières semaines, total et par semaine.",
        "input_schema": {"type": "object",
                         "properties": {"semaines": {"type": "integer", "minimum": 1, "maximum": 12,
                                                     "description": "Période en semaines."}},
                         "required": ["semaines"]},
    },
]


@dataclass
class ToolOutcome:
    content: str
    is_error: bool = False


class ToolBox:
    """Exécute les outils pour de vrai. Le modèle ne voit jamais ce code : seulement les définitions."""

    def __init__(self, api: ApiClient) -> None:
        self.api = api
        self._templates: dict[str, dict] = {}
        self.calls: list[tuple[str, dict]] = []

    async def _templates_by_id(self) -> dict[str, dict]:
        if not self._templates:
            self._templates = {t["id"]: t for t in await self.api.get_all_exercise_templates()}
        return self._templates

    async def run(self, name: str, args: dict[str, Any]) -> ToolOutcome:
        """Exécute un outil. Une erreur prévue devient un résultat is_error lisible par le modèle."""
        self.calls.append((name, args))
        try:
            if name == RECENT:
                limite = max(1, min(int(args["limite"]), 10))
                data = await self.api.get_workouts(page=1, page_size=limite)
                return ToolOutcome(json.dumps([summarize_workout(w) for w in data.get("workouts", [])], ensure_ascii=False))
            if name == VOLUME:
                semaines = max(1, min(int(args["semaines"]), 12))
                since = datetime.now(timezone.utc) - timedelta(weeks=semaines)
                workouts = await self.api.get_workouts_since(since)
                report = volume_report(workouts, await self._templates_by_id(), since, semaines)
                return ToolOutcome(json.dumps(report, ensure_ascii=False))
        except OnusError as exc:
            return ToolOutcome(str(exc), is_error=True)
        except (KeyError, TypeError, ValueError) as exc:
            return ToolOutcome(f"Arguments invalides pour {name} : {exc!r}. Relis le schéma de l'outil.", is_error=True)
        return ToolOutcome(f"Outil inconnu : {name}. Outils disponibles : {RECENT}, {VOLUME}.", is_error=True)
