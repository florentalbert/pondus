# src/pondus/plan.py
"""Étape 14 : le plan de la semaine en sortie structurée, validée deux fois."""
from typing import Any, Literal

import pydantic
from claude_agent_sdk import ClaudeAgentOptions, query
from pydantic import BaseModel, Field

from pondus.agent import TurnReport, base_options, run_turn
from pondus.config import Settings, merge_options
from pondus.onus_api import ApiClient
from pondus.tools import tool_options

Jour = Literal["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


class Seance(BaseModel):
    jour: Jour
    activite: Literal["musculation", "course", "mobilite", "repos"]
    focus: str = Field(description="Groupes musculaires ou objectif de la séance.")
    duree_min: int = Field(ge=0, le=120, description="Durée prévue en minutes.")
    exercices_cles: list[str] = Field(description="Au plus six exercices, vide pour le repos.")


class PlanSemaine(BaseModel):
    resume: str = Field(description="Deux phrases au plus.")
    seances: list[Seance] = Field(min_length=7, max_length=7, description="Une entrée par jour, du lundi au dimanche.")
    ajustements: list[str] = Field(description="Au plus trois changements par rapport à la période analysée.")
    a_verifier: list[str] = Field(description="Informations manquantes à demander à l'utilisateur.")


class PlanError(Exception):
    """Le modèle n'a pas produit de plan exploitable."""


def plan_options() -> dict[str, Any]:
    """Morceau d'options : la sortie doit respecter le schéma JSON de PlanSemaine."""
    return {"output_format": {"type": "json_schema", "schema": PlanSemaine.model_json_schema()}}


def parse_plan(report: TurnReport) -> PlanSemaine:
    """Transforme la sortie structurée d'un tour en PlanSemaine, ou lève PlanError.

    - tour en erreur (report.is_error, par ex. error_max_structured_output_retries) : PlanError ;
    - pas de report.structured_output : PlanError ;
    - sinon PlanSemaine.model_validate(...) ; une ValidationError devient une PlanError.
    """
    if report.is_error:
        raise PlanError(f"le tour a échoué ({report.subtype}).")
    if report.structured_output is None:
        raise PlanError("aucune sortie structurée.")
    try:
        return PlanSemaine.model_validate(report.structured_output)
    except pydantic.ValidationError as exc:
        raise PlanError(str(exc)) from exc


async def ask_plan(settings: Settings, api: ApiClient, weeks: int, contraintes: str) -> tuple[PlanSemaine, TurnReport]:
    prompt = (
        f"Analyse mes {weeks} dernières semaines avec tes outils, puis propose le plan de la semaine prochaine. "
        f"Contraintes : {contraintes or 'aucune particulière'}."
    )
    options = ClaudeAgentOptions(**merge_options(base_options(settings), tool_options(api), plan_options()))
    report = await run_turn(query(prompt=prompt, options=options), lambda _: None)
    return parse_plan(report), report
