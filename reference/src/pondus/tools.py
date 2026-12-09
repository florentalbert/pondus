# src/pondus/tools.py
"""Étape 10 : les outils du coach, servis par un serveur MCP intégré au processus."""
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from claude_agent_sdk import SdkMcpTool, create_sdk_mcp_server, tool

from pondus.analysis import summarize_workout, volume_report
from pondus.onus_api import ApiClient, OnusError

SERVER = "onus"
RECENT = f"mcp__{SERVER}__seances_recentes"
VOLUME = f"mcp__{SERVER}__volume_hebdo"
ONUS_TOOLS = [RECENT, VOLUME]

RECENT_SCHEMA = {
    "type": "object",
    "properties": {"limite": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Nombre de séances."}},
    "required": ["limite"],
}
VOLUME_SCHEMA = {
    "type": "object",
    "properties": {"semaines": {"type": "integer", "minimum": 1, "maximum": 12, "description": "Période en semaines."}},
    "required": ["semaines"],
}


def ok(payload: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}


def error(message: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": message}], "is_error": True}


def build_tools(api: ApiClient) -> list[SdkMcpTool]:
    """Les deux outils du coach, liés au client `api`.

    seances_recentes(limite) : résumés (summarize_workout) des `limite` dernières séances.
    volume_hebdo(semaines) : volume_report() des `semaines` dernières semaines.

    Les descriptions disent au modèle QUAND utiliser chaque outil. Une OnusError
    devient un résultat d'erreur (is_error) dont le message dit quoi faire.
    Le catalogue d'exercices change rarement : charge-le une seule fois.
    """
    templates: dict[str, dict] = {}

    async def templates_by_id() -> dict[str, dict]:
        if not templates:
            templates.update({t["id"]: t for t in await api.get_all_exercise_templates()})
        return templates

    @tool(
        "seances_recentes",
        "Liste compacte des dernières séances (date, exercices, séries de travail). "
        "Pour répondre à « qu'ai-je fait récemment ? ». Pour le volume par muscle, utilise volume_hebdo.",
        RECENT_SCHEMA,
    )
    async def seances_recentes(args: dict[str, Any]) -> dict[str, Any]:
        limite = max(1, min(int(args["limite"]), 10))
        try:
            data = await api.get_workouts(page=1, page_size=limite)
        except OnusError as exc:
            return error(str(exc))
        return ok([summarize_workout(w) for w in data.get("workouts", [])])

    @tool(
        "volume_hebdo",
        "Volume pondéré (séries) par groupe musculaire sur les dernières semaines, total et par semaine. "
        "Une série compte 1 pour le muscle principal, 0,5 pour chaque secondaire. Calcul exact : "
        "utilise ces chiffres tels quels plutôt que de recompter.",
        VOLUME_SCHEMA,
    )
    async def volume_hebdo(args: dict[str, Any]) -> dict[str, Any]:
        semaines = max(1, min(int(args["semaines"]), 12))
        since = datetime.now(timezone.utc) - timedelta(weeks=semaines)
        try:
            workouts = await api.get_workouts_since(since)
            report = volume_report(workouts, await templates_by_id(), since, semaines)
        except OnusError as exc:
            return error(str(exc))
        return ok(report)

    return [seances_recentes, volume_hebdo]


def tool_options(api: ApiClient) -> dict[str, Any]:
    """Morceau d'options : le serveur MCP "onus" et l'autorisation de ses deux outils."""
    return {
        "mcp_servers": {SERVER: create_sdk_mcp_server(SERVER, tools=build_tools(api))},
        "allowed_tools": ONUS_TOOLS,
    }
