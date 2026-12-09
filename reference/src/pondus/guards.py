# src/pondus/guards.py
"""Étape 11 : permissions et hooks. Le coach peut écrire des notes, et seulement là."""
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from claude_agent_sdk import HookContext, HookMatcher, PermissionResultAllow, PermissionResultDeny, ToolPermissionContext

NOTES_DIR = "notes"
WRITE_TOOLS = ["Write", "Edit"]

Confirm = Callable[[str], Awaitable[bool]]


def deny(reason: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


async def notes_only(input_data: dict[str, Any], tool_use_id: str | None, context: HookContext) -> dict[str, Any]:
    """Hook PreToolUse : refuse toute écriture hors du dossier notes/ du répertoire de travail.

    input_data contient notamment "tool_name", "tool_input" (avec "file_path") et
    "cwd". Résous les chemins (Path.resolve) pour qu'un "notes/../secret.txt" ne
    passe pas. Renvoie {} pour ne rien décider, deny(raison) pour refuser ; la raison
    cite le dossier autorisé (« notes/ ») : le modèle la lit.
    """
    notes = (Path(input_data["cwd"]) / NOTES_DIR).resolve()
    target = Path(input_data["tool_input"].get("file_path", ""))
    if not target.is_absolute():
        target = Path(input_data["cwd"]) / target
    if not target.resolve().is_relative_to(notes):
        return deny(f"Écriture refusée : Pondus n'écrit que dans {NOTES_DIR}/.")
    return {}


def make_can_use_tool(confirm: Confirm):
    """Callback de permission : demande à l'utilisateur avant chaque écriture.

    Le CLI ne l'appelle que pour les appels qu'aucune règle n'a déjà tranchés
    (hooks, règles deny/allow, mode de permission). Renvoie une fonction
    async can_use_tool(tool_name, tool_input, context). Pour Write/Edit, pose la
    question avec confirm(), en citant tool_input["file_path"] ; si l'utilisateur
    refuse, PermissionResultDeny avec un message qui contient « refusé ». Pour tout
    autre outil, refuse : il n'aurait pas dû arriver jusqu'ici.
    """

    async def can_use_tool(tool_name: str, tool_input: dict[str, Any], context: ToolPermissionContext):
        if tool_name in WRITE_TOOLS:
            if await confirm(f"Pondus veut écrire dans {tool_input.get('file_path')}. Tu acceptes ?"):
                return PermissionResultAllow()
            return PermissionResultDeny(message="L'utilisateur a refusé l'écriture.")
        return PermissionResultDeny(message=f"Outil {tool_name} non prévu pour Pondus.")

    return can_use_tool


def guard_options(confirm: Confirm) -> dict[str, Any]:
    """Morceau d'options : outils d'écriture disponibles, mais gardés deux fois.

    Write et Edit sont dans "tools" (disponibles) et surtout PAS dans
    "allowed_tools" : une autorisation globale court-circuiterait le callback.
    """
    return {
        "tools": WRITE_TOOLS,
        "hooks": {"PreToolUse": [HookMatcher(matcher="Write|Edit", hooks=[notes_only])]},
        "can_use_tool": make_can_use_tool(confirm),
    }
