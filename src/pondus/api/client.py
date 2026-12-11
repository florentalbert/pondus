# src/pondus/api/client.py
"""Étape 1 : la requête de base, l'historique tenu à la main, le streaming, la sortie structurée."""
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

import pydantic
from anthropic import AsyncAnthropic

from pondus.config import Settings, coach_prompt

MAX_TOKENS = 16000  # assez pour ne pas couper une réponse ; le coût dépend des tokens produits, pas de ce plafond

T = TypeVar("T", bound=pydantic.BaseModel)


def make_client(max_retries: int = 2) -> AsyncAnthropic:
    """Client asynchrone (fourni). Il lit ANTHROPIC_API_KEY et ANTHROPIC_BASE_URL dans l'environnement."""
    return AsyncAnthropic(max_retries=max_retries)


@dataclass
class Reply:
    """Ce qu'une réponse du modèle a produit et consommé (fourni)."""

    text: str = ""
    stop_reason: str | None = None
    tools_used: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


def reply_from(message: Any) -> Reply:
    """Rapport d'une réponse complète (fourni) : texte, raison d'arrêt, outils demandés, tokens."""
    usage = message.usage
    return Reply(
        text="".join(b.text for b in message.content if b.type == "text"),
        stop_reason=message.stop_reason,
        tools_used=[b.name for b in message.content if b.type == "tool_use"],
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cache_read_tokens=usage.cache_read_input_tokens or 0,
        cache_write_tokens=usage.cache_creation_input_tokens or 0,
    )


class StructuredError(Exception):
    """Le modèle n'a pas produit de réponse structurée exploitable."""


def base_params(settings: Settings, system: str | list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Paramètres communs à chaque requête.

    - model et max_tokens (MAX_TOKENS) ;
    - system : `system` s'il est donné, sinon le prompt du coach (coach_prompt()) ;
    - output_config={"effort": ...} seulement si settings.effort est fixé.

    Pas de temperature : avec le SDK 2.x (version d'API 2026-10-21), temperature, top_p
    et top_k sont refusés sur tous les modèles, quelle que soit leur valeur.
    """
    # ★ À RETENIR 1 — Une requête, c'est un simple dictionnaire. `model`, `max_tokens` et `messages`
    # sont obligatoires ; `system` est un paramètre À PART, pas un message avec role="system".
    params: dict[str, Any] = {
        "model": settings.model,
        "max_tokens": MAX_TOKENS,
        "system": system if system is not None else coach_prompt(),
    }
    # ★ À RETENIR 2 — `effort` règle la quantité de travail du modèle (profondeur, tokens), et se range
    # dans `output_config`. On n'envoie la clé que si elle est fixée : sinon, l'API applique son défaut.
    if settings.effort:
        params["output_config"] = {"effort": settings.effort}
    return params


class Conversation:
    """Une conversation dont TON code garde l'historique : l'API, elle, ne retient rien."""

    def __init__(self, client: AsyncAnthropic, settings: Settings, system: str | None = None) -> None:
        self.client = client
        self.params = base_params(settings, system)
        self.messages: list[dict[str, Any]] = []

    async def send(self, text: str, on_text: Callable[[str], None]) -> Reply:
        """Envoie un message en streaming et renvoie le rapport de la réponse.

        - ajoute le message de l'utilisateur à self.messages ;
        - client.messages.stream(**self.params, messages=self.messages) ;
        - chaque morceau de texte (stream.text_stream) est passé à on_text ;
        - la réponse complète (await stream.get_final_message()) est ajoutée à
          l'historique avec TOUS ses blocs (content), pas seulement son texte ;
        - renvoie reply_from(réponse).
        """
        # ★ À RETENIR 3 — L'API est SANS ÉTAT : elle ne connaît que ce que contient cette requête.
        # La « mémoire » de la conversation, c'est cette liste, renvoyée en entier à chaque tour.
        self.messages.append({"role": "user", "content": text})

        # ★ À RETENIR 4 — Streaming : `stream()` s'ouvre avec `async with`, qui ferme la connexion
        # HTTP même en cas d'erreur. `text_stream` ne donne que le texte, morceau par morceau.
        async with self.client.messages.stream(**self.params, messages=self.messages) as stream:
            async for chunk in stream.text_stream:
                on_text(chunk)
            # Le SDK a recollé les événements SSE : on récupère le même objet Message que sans
            # streaming, avec `content`, `stop_reason` et `usage`. À lire DANS le `async with`.
            message = await stream.get_final_message()

        # ★ À RETENIR 5 — `content` est une LISTE DE BLOCS (text, tool_use, thinking…), pas une chaîne.
        # On la remet telle quelle dans l'historique, avec le rôle "assistant".
        self.messages.append({"role": "assistant", "content": message.content})
        return reply_from(message)


async def ask_structured(client: AsyncAnthropic, settings: Settings, prompt: str, output: type[T],
                         system: str | None = None) -> T:
    """Une question dont la réponse doit respecter le modèle Pydantic `output`.

    - client.messages.parse(..., output_format=output) : le SDK envoie le schéma
      dans output_config.format et valide la réponse PENDANT parse() ;
    - JSON invalide ou non conforme (pydantic.ValidationError) : StructuredError. C'est
      aussi ce qui arrive le plus souvent à une réponse coupée par max_tokens (JSON tronqué) ;
    - stop_reason différent de "end_turn" (un JSON valide mais incomplet, un refus) : StructuredError ;
    - sinon renvoie message.parsed_output.
    """
    # ★ À RETENIR 6 — Sortie structurée : `parse()` convertit la classe Pydantic en schéma JSON,
    # l'envoie dans `output_config.format`, puis valide la réponse et en fait un objet Python.
    try:
        message = await client.messages.parse(
            **base_params(settings, system),
            messages=[{"role": "user", "content": prompt}],
            output_format=output,
        )
    except pydantic.ValidationError as error:
        # La validation a lieu PENDANT parse() : l'erreur arrive ici, avant d'avoir un `message`.
        raise StructuredError(f"Réponse non conforme à {output.__name__} : {error}") from error

    # ★ À RETENIR 7 — Toujours regarder `stop_reason` avant d'exploiter une réponse :
    # "end_turn" = terminé normalement ; "max_tokens" = coupé ; "refusal" = refus ;
    # "tool_use" = le modèle attend le résultat d'un outil (étape 2).
    if message.stop_reason != "end_turn" or message.parsed_output is None:
        raise StructuredError(f"Réponse inexploitable (stop_reason={message.stop_reason!r})")
    return message.parsed_output
