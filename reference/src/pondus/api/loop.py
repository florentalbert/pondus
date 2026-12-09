# src/pondus/api/loop.py
"""Étape 2 : la boucle d'outils, écrite à la main. Au jour 2, le CLI de l'Agent SDK la fera pour toi."""
import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from anthropic import AsyncAnthropic

from pondus.api.client import base_params
from pondus.api.tools import TOOLS_V1, ToolBox
from pondus.config import Settings

MAX_TURNS = 8


@dataclass
class AgentResult:
    """Ce que la boucle a produit (fourni). `turns` compte les appels au modèle."""

    text: str = ""
    stop_reason: str | None = None
    turns: int = 0
    tools_used: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    messages: list[dict[str, Any]] = field(default_factory=list)


async def run_tools(toolbox: ToolBox, tool_uses: list[Any]) -> list[dict[str, Any]]:
    """Exécute EN PARALLÈLE les appels d'outils d'une réponse et renvoie leurs tool_result.

    - un bloc {"type": "tool_result", "tool_use_id": ..., "content": ..., "is_error": ...}
      par appel, dans l'ordre des appels ;
    - les appels tournent en même temps (asyncio.gather) : ils sont indépendants ;
    - ces blocs iront TOUS dans un seul message user.
    """
    outcomes = await asyncio.gather(*(toolbox.run(block.name, block.input) for block in tool_uses))
    return [{"type": "tool_result", "tool_use_id": block.id, "content": outcome.content, "is_error": outcome.is_error}
            for block, outcome in zip(tool_uses, outcomes)]


async def run_agent(client: AsyncAnthropic, settings: Settings, toolbox: ToolBox, messages: list[dict[str, Any]],
                    tools: list[dict[str, Any]] = TOOLS_V1, max_turns: int = MAX_TURNS, system: str | list[dict[str, Any]] | None = None,
                    on_tool: Callable[[str], None] = lambda _: None, **extra: Any) -> AgentResult:
    """La boucle d'agent : appeler le modèle, exécuter les outils demandés, recommencer.

    - chaque tour : client.messages.create(**base_params(settings, system), tools=tools,
      messages=messages, **extra), puis la réponse complète (content) est ajoutée à messages ;
    - stop_reason "tool_use" : run_tools sur les blocs tool_use, un seul message user
      avec tous les tool_result, puis tour suivant (on_tool reçoit le nom de chaque outil) ;
    - toute autre raison (end_turn, max_tokens, refusal…) : fin de la boucle ;
    - au-delà de max_turns appels au modèle : fin, stop_reason = "max_turns" ;
    - le résultat cumule les tokens de tous les tours ; text est le texte de la DERNIÈRE réponse.
    `messages` est modifiée sur place : l'appelant garde ainsi l'historique complet.
    """
    result = AgentResult(messages=messages)
    while True:
        if result.turns >= max_turns:
            result.stop_reason = "max_turns"
            return result
        message = await client.messages.create(**base_params(settings, system), tools=tools,
                                               messages=messages, **extra)
        result.turns += 1
        usage = message.usage
        result.input_tokens += usage.input_tokens
        result.output_tokens += usage.output_tokens
        result.cache_read_tokens += usage.cache_read_input_tokens or 0
        result.cache_write_tokens += usage.cache_creation_input_tokens or 0
        messages.append({"role": "assistant", "content": message.content})
        result.text = "".join(b.text for b in message.content if b.type == "text")
        result.stop_reason = message.stop_reason
        if message.stop_reason != "tool_use":
            return result
        tool_uses = [b for b in message.content if b.type == "tool_use"]
        for block in tool_uses:
            result.tools_used.append(block.name)
            on_tool(block.name)
        messages.append({"role": "user", "content": await run_tools(toolbox, tool_uses)})
