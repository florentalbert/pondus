# src/pondus/api/resilience.py
"""Étape 7 : une intégration robuste. Les erreurs ne se traitent pas toutes de la même façon."""
import asyncio
from collections.abc import Callable
from typing import Any

import anthropic
from anthropic import AsyncAnthropic

from pondus.config import MODEL_DEV


async def naive_ask(client: AsyncAnthropic, params: dict[str, Any]) -> Any:
    """Version fournie, À NE PAS COPIER : elle contient quatre défauts que l'étape te fait trouver."""
    for _ in range(5):
        try:
            return await client.messages.create(**params)
        except Exception:
            await asyncio.sleep(1)
    return None


class TryLater(Exception):
    """L'API limite le débit : réessayer plus tard, après `retry_after` secondes si connu."""

    def __init__(self, retry_after: float | None) -> None:
        super().__init__(f"Limite de débit atteinte ; réessaie dans {retry_after or '?'} s.")
        self.retry_after = retry_after


def retry_after(error: anthropic.APIStatusError) -> float | None:
    """Délai conseillé par l'API, en secondes (fourni) : en-tête retry-after-ms ou retry-after."""
    headers = error.response.headers
    if headers.get("retry-after-ms"):
        return float(headers["retry-after-ms"]) / 1000
    if headers.get("retry-after"):
        return float(headers["retry-after"])
    return None


def is_overloaded(error: anthropic.APIStatusError) -> bool:
    """Vrai si l'API est surchargée (fourni).

    Avant la réponse, c'est un HTTP 529 (anthropic.OverloadedError). En plein
    streaming, la réponse est déjà en HTTP 200 : l'erreur arrive alors dans un
    événement "error", et seul le type de l'erreur dans le corps la reconnaît.
    """
    if isinstance(error, anthropic.OverloadedError):
        return True
    body = error.body if isinstance(error.body, dict) else {}
    return (body.get("error") or {}).get("type") == "overloaded_error"


async def robust_ask(client: AsyncAnthropic, params: dict[str, Any], fallback_model: str = MODEL_DEV) -> Any:
    """Une requête qui laisse le SDK réessayer, puis traite chaque cas restant.

    Le SDK réessaie DÉJÀ seul (max_retries, 2 par défaut) les 408, 409, 429, 5xx et
    les erreurs de connexion, en respectant retry-after. Ici, on ne traite que ce qui
    reste après ses essais :
    - surcharge (is_overloaded) : une seule nouvelle requête, avec fallback_model ;
    - anthropic.RateLimitError : TryLater(retry_after(erreur)) ;
    - tout le reste (400 BadRequestError, 401, 404…) remonte tel quel : réessayer
      une requête invalide donnerait la même erreur.
    """
    try:
        # ★ À RETENIR 1 — Ne pas réécrire ce que le SDK fait déjà : `create()` a DÉJÀ réessayé les 429, 5xx
        # et erreurs de connexion (max_retries, en respectant retry-after) avant de lever une exception.
        return await client.messages.create(**params)
    except anthropic.APIStatusError as error:
        # ★ À RETENIR 2 — Une erreur, un traitement. Surcharge (529) : le modèle demandé est saturé, un
        # AUTRE modèle peut répondre. Une seule tentative de secours, pour ne pas boucler.
        if is_overloaded(error):
            return await client.messages.create(**{**params, "model": fallback_model})
        # Plafond de dépense atteint : c'est une sous-classe de RateLimitError, donc ce test doit venir AVANT
        # le suivant. Attendre ne change rien : il faut relever le plafond dans la Console. (Ajout au tuto.)
        if isinstance(error, anthropic.EnforcedSpendLimitReachedError):
            raise
        # Limite de débit (429) : réessayer tout de suite aggraverait les choses. On dit à l'appelant
        # QUAND revenir. `from error` garde l'erreur d'origine dans la trace.
        if isinstance(error, anthropic.RateLimitError):
            raise TryLater(retry_after(error)) from error
        # ★ À RETENIR 3 — Le reste (400, 401, 404…) remonte tel quel : la même requête échouerait encore.
        # On n'attrape que `APIStatusError`, jamais `Exception` : un bug de notre code doit rester visible.
        raise


async def robust_stream(client: AsyncAnthropic, params: dict[str, Any], on_text: Callable[[str], None],
                        on_reset: Callable[[], None], fallback_model: str = MODEL_DEV) -> str:
    """Streaming robuste : une surcharge en plein flux relance la réponse avec fallback_model.

    - streame avec client.messages.stream(**params) et passe chaque morceau à on_text ;
    - si une surcharge interrompt le flux (is_overloaded), le texte déjà reçu est
      PERDU : appelle on_reset() (l'affichage doit l'effacer), puis recommence une
      seule fois avec fallback_model ;
    - renvoie le texte de la réponse qui est allée jusqu'au bout, et elle seule.
    Les autres erreurs remontent.
    """
    try:
        return await _stream_text(client, params, on_text)
    except anthropic.APIStatusError as error:
        # ★ À RETENIR 4 — En streaming, la réponse a commencé en HTTP 200 : une erreur arrive ensuite comme
        # événement "error" dans le flux. Le SDK ne réessaie PAS (une partie du texte est déjà partie).
        if not is_overloaded(error):
            raise
        # ★ À RETENIR 5 — Une réponse interrompue ne se reprend pas là où elle s'est arrêtée : on la
        # recommence en entier. Ce qui a déjà été affiché doit donc être effacé, sinon l'utilisateur
        # lirait « Début de réponse » collé à la nouvelle réponse.
        on_reset()
        return await _stream_text(client, {**params, "model": fallback_model}, on_text)


async def _stream_text(client: AsyncAnthropic, params: dict[str, Any], on_text: Callable[[str], None]) -> str:
    text = ""
    async with client.messages.stream(**params) as stream:
        async for chunk in stream.text_stream:
            text += chunk
            on_text(chunk)
    return text
