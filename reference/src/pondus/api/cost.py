# src/pondus/api/cost.py
"""Étape 5 : ce que coûte une requête, et les trois leviers qui le réduisent sans toucher à la qualité."""
import asyncio
import copy
from typing import Any

from anthropic import AsyncAnthropic

from pondus.api.client import base_params
from pondus.config import MODEL_DEV, MODEL_QUALITY, Settings

# Prix en dollars par million de tokens (fourni). Écriture en cache : TTL de 5 minutes.
# Haiku 5.5 : prix pour un prompt de 100 000 tokens au plus (cache compris). Au-delà,
# tous ses prix sont 5 fois plus élevés : cost_usd sous-estime alors la facture.
PRICES: dict[str, dict[str, float]] = {
    MODEL_DEV: {"input": 0.10, "output": 0.50, "cache_write": 0.125, "cache_read": 0.01},
    MODEL_QUALITY: {"input": 2.00, "output": 10.00, "cache_write": 2.50, "cache_read": 0.10},
}
BATCH_DISCOUNT = 0.5  # le traitement par lots coûte moitié prix


def cost_usd(usage: Any, model: str, batch: bool = False) -> float:
    """Coût d'une réponse à partir de son usage.

    usage.input_tokens (hors cache), usage.output_tokens, usage.cache_creation_input_tokens
    et usage.cache_read_input_tokens (ces deux-là peuvent valoir None), chacun à son prix
    de PRICES[model] ; le tout multiplié par BATCH_DISCOUNT si batch.
    """
    price = PRICES[model]
    total = (usage.input_tokens * price["input"] + usage.output_tokens * price["output"]
             + (usage.cache_creation_input_tokens or 0) * price["cache_write"]
             + (usage.cache_read_input_tokens or 0) * price["cache_read"]) / 1_000_000
    return total * BATCH_DISCOUNT if batch else total


def with_cache(params: dict[str, Any]) -> dict[str, Any]:
    """Copie de params avec trois points de cache, du plus stable au plus changeant.

    L'ordre de rendu du prompt est tools → system → messages. On marque :
    1. le DERNIER outil de params["tools"] (s'il y en a) : cache_control sur la définition ;
    2. le system prompt : transformé en liste [{"type": "text", "text": ..., "cache_control": ...}] ;
    3. la conversation : cache_control au niveau de la requête (cache automatique), qui
       place le point sur le dernier bloc et avance avec la conversation.
    cache_control vaut {"type": "ephemeral"}. params n'est pas modifié.
    """
    marker = {"type": "ephemeral"}
    cached = copy.deepcopy(params)
    if cached.get("tools"):
        cached["tools"][-1] = {**cached["tools"][-1], "cache_control": marker}
    system = cached.get("system")
    if isinstance(system, str):
        cached["system"] = [{"type": "text", "text": system, "cache_control": marker}]
    cached["cache_control"] = marker
    return cached


async def count_tokens(client: AsyncAnthropic, params: dict[str, Any]) -> int:
    """Tokens en entrée d'une requête, comptés par l'API sans appeler le modèle (gratuit).

    count_tokens n'accepte pas max_tokens : retire-le des paramètres.
    """
    counted = await client.messages.count_tokens(**{k: v for k, v in params.items() if k != "max_tokens"})
    return counted.input_tokens


async def submit_batch(client: AsyncAnthropic, settings: Settings, questions: dict[str, str]) -> str:
    """Envoie une requête par question dans UN lot ; renvoie l'ID du lot.

    custom_id = la clé du dict ; params = base_params(settings) + la question.
    """
    batch = await client.messages.batches.create(requests=[
        {"custom_id": key, "params": {**base_params(settings), "messages": [{"role": "user", "content": question}]}}
        for key, question in questions.items()
    ])
    return batch.id


async def collect(client: AsyncAnthropic, batch_id: str, poll_s: float = 30.0) -> dict[str, str]:
    """Attend la fin du lot, puis renvoie {custom_id: texte de la réponse, ou "ERREUR : <type>"}.

    - interroge client.messages.batches.retrieve(batch_id) toutes les poll_s secondes
      jusqu'à processing_status == "ended" ;
    - lit client.messages.batches.results(batch_id) : les résultats arrivent dans
      N'IMPORTE QUEL ordre, d'où le dictionnaire indexé par custom_id ;
    - result.type == "succeeded" : texte de result.message ; sinon "ERREUR : " + result.type.
    """
    while (await client.messages.batches.retrieve(batch_id)).processing_status != "ended":
        await asyncio.sleep(poll_s)
    answers: dict[str, str] = {}
    async for item in await client.messages.batches.results(batch_id):
        if item.result.type == "succeeded":
            answers[item.custom_id] = "".join(b.text for b in item.result.message.content if b.type == "text")
        else:
            answers[item.custom_id] = f"ERREUR : {item.result.type}"
    return answers
