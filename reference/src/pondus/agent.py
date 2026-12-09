# src/pondus/agent.py
"""Étape 9 : options de base et lecture du flux de messages de la boucle d'agent."""
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import AssistantMessage, ResultError, ResultMessage, ToolUseBlock
from claude_agent_sdk.types import StreamEvent

from pondus.config import Settings, coach_prompt


@dataclass
class TurnReport:
    """Ce qu'un tour d'agent a produit et coûté."""

    text: str = ""
    tools_used: list[str] = field(default_factory=list)
    session_id: str | None = None
    subtype: str = ""
    is_error: bool = False
    num_turns: int = 0
    cost_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    structured_output: Any = None


def base_options(settings: Settings) -> dict[str, Any]:
    """Options communes à toutes les commandes : le coach, isolé et borné.

    - le system prompt du coach (coach_prompt()), qui s'ajoute au prompt minimal du SDK ;
    - aucun outil intégré (bash, fichiers…) : chaque étape ajoutera ceux qu'il lui faut ;
    - aucun réglage lu sur le disque (~/.claude, .claude/ du projet) ;
    - les bornes de settings : modèle, nombre de tours, budget, effort s'il est fixé ;
    - le streaming des morceaux de texte ;
    - CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 dans l'environnement du CLI : sans
      lui, le CLI fait une requête de plus par session pour lui donner un titre.
    """
    options: dict[str, Any] = {
        "model": settings.model,
        "system_prompt": coach_prompt(),
        "tools": [],
        "setting_sources": [],
        "max_turns": settings.max_turns,
        "max_budget_usd": settings.max_budget_usd,
        "include_partial_messages": True,
        "env": {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"},
    }
    if settings.effort:
        options["effort"] = settings.effort
    return options


async def run_turn(messages: AsyncIterator[Any], on_text: Callable[[str], None]) -> TurnReport:
    """Consomme les messages d'un tour d'agent et en fait un rapport.

    - chaque morceau de texte streamé (StreamEvent, delta "text_delta") est passé à
      on_text et ajouté à report.text ;
    - chaque appel d'outil (ToolUseBlock dans un AssistantMessage) ajoute son nom à
      report.tools_used ;
    - le ResultMessage remplit le reste : session, sous-type, erreur, tours, coût,
      tokens (somme de model_usage sur tous les modèles), sortie structurée ;
    - si aucun texte n'a été streamé, report.text prend ResultMessage.result.

    Un ResultError levé APRÈS le ResultMessage (budget ou tours dépassés) ne doit pas
    remonter : le rapport le signale déjà. Sans ResultMessage, il remonte.
    """
    report = TurnReport()
    seen_result = False
    try:
        async for message in messages:
            if isinstance(message, StreamEvent):
                event = message.event
                if event.get("type") == "content_block_delta" and event["delta"].get("type") == "text_delta":
                    chunk = event["delta"]["text"]
                    report.text += chunk
                    on_text(chunk)
            elif isinstance(message, AssistantMessage):
                report.tools_used += [b.name for b in message.content if isinstance(b, ToolUseBlock)]
            elif isinstance(message, ResultMessage):
                seen_result = True
                report.session_id = message.session_id
                report.subtype = message.subtype
                report.is_error = message.is_error
                report.num_turns = message.num_turns
                report.cost_usd = message.total_cost_usd or 0.0
                report.structured_output = message.structured_output
                for usage in (message.model_usage or {}).values():
                    report.input_tokens += usage.get("inputTokens", 0)
                    report.output_tokens += usage.get("outputTokens", 0)
                    report.cache_read_tokens += usage.get("cacheReadInputTokens", 0)
                if not report.text and message.result:
                    report.text = message.result
    except ResultError:
        if not seen_result:
            raise
    return report
