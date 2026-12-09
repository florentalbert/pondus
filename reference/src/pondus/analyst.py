# src/pondus/analyst.py
"""Étape 12 : un sous-agent « analyste » qui lit les chiffres pour le coach."""
from typing import Any

from claude_agent_sdk import AgentDefinition, HookContext, HookMatcher

from pondus.tools import ONUS_TOOLS

ANALYST = "analyste"
ANALYST_PROMPT = """Tu es l'analyste de données de Pondus.
Tu récupères les chiffres d'entraînement avec tes outils et tu rends un constat
factuel et court : tableau du volume par muscle, écarts notables, données manquantes.
Pas de recommandation : c'est le rôle du coach."""


def analyst_agent() -> AgentDefinition:
    """Définition du sous-agent.

    - description : ce que lit le coach pour décider de déléguer ;
    - prompt : ANALYST_PROMPT (le sous-agent ne voit pas le prompt du coach) ;
    - tools : uniquement les outils de données (ONUS_TOOLS), aucun outil d'écriture ;
    - model : "haiku", moins cher, suffisant pour lire des chiffres.
    """
    return AgentDefinition(
        description="Analyse les données d'entraînement (volume par muscle, séances récentes) "
        "et rend un constat chiffré. À utiliser avant tout bilan ou plan.",
        prompt=ANALYST_PROMPT,
        tools=ONUS_TOOLS,
        model="haiku",
    )


async def only_analyst(input_data: dict[str, Any], tool_use_id: str | None, context: HookContext) -> dict[str, Any]:
    """Hook PreToolUse sur l'outil Agent : seul l'analyste peut être lancé.

    Le CLI propose aussi ses propres sous-agents (general-purpose, Explore…), qui
    héritent de TOUS les outils du coach. tool_input["subagent_type"] dit lequel
    le modèle veut lancer.
    """
    if input_data["tool_input"].get("subagent_type") != ANALYST:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": f"Seul le sous-agent {ANALYST} est disponible."}}
    return {}


def agent_options() -> dict[str, Any]:
    """Morceau d'options : l'analyste, l'outil Agent qui permet de le lancer, le hook
    qui écarte les autres sous-agents, et CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1
    pour que le coach attende le rapport au lieu de le recevoir dans un tour suivant."""
    return {
        "agents": {ANALYST: analyst_agent()},
        "tools": ["Agent"],
        "hooks": {"PreToolUse": [HookMatcher(matcher="Agent", hooks=[only_analyst])]},
        "env": {"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"},
    }
