# src/pondus/api/workflows.py
"""Étape 8 : un workflow, où c'est ton code qui décide des étapes, à côté de l'agent de l'étape 2."""
import asyncio
import json
from dataclasses import dataclass
from typing import Any, Literal

from anthropic import AsyncAnthropic
from pydantic import BaseModel

from pondus.api.client import ask_structured, base_params
from pondus.api.loop import run_agent
from pondus.api.tools import VOLUME, ToolBox
from pondus.config import MODEL_DEV, Settings

Route = Literal["donnees", "conseil", "hors_sujet"]

ROUTER_SYSTEM = """Tu es l'aiguilleur de Pondus, un coach de musculation.
Classe la question de l'utilisateur :
- donnees : elle porte sur ses séances, ses charges ou son volume passés ;
- conseil : elle demande une analyse ou des recommandations sur son entraînement ;
- hors_sujet : elle ne concerne ni l'entraînement ni la santé sportive."""

PERSPECTIVES = {
    "volume": "Tu es l'expert du volume de Pondus. À partir des données, dis en trois phrases au plus "
              "quels groupes musculaires reçoivent trop ou trop peu de séries.",
    "equilibre": "Tu es l'expert de l'équilibre de Pondus. À partir des données, dis en trois phrases au plus "
                 "si les muscles antagonistes (pectoraux et dos, quadriceps et ischio-jambiers) sont équilibrés.",
    "recuperation": "Tu es l'expert de la récupération de Pondus. À partir des données, dis en trois phrases au plus "
                    "si la fréquence des séances laisse assez de récupération.",
}

SYNTHESIS_SYSTEM = """Tu es Pondus, un coach de musculation. Tu réponds en français, en tutoyant.
Tu reçois l'avis de trois experts. Fais-en une synthèse : au plus trois recommandations,
actionnables dès la séance suivante. Ne contredis pas les chiffres des experts."""

OFF_TOPIC = "Je suis ton coach d'entraînement : je ne peux t'aider que sur tes séances et ta progression."


class Routage(BaseModel):
    route: Route


@dataclass
class WorkflowResult:
    route: Route
    text: str
    model_calls: int


async def route(client: AsyncAnthropic, question: str) -> Route:
    """Classe la question : Haiku, effort "low", sortie structurée Routage, système ROUTER_SYSTEM."""
    routage = await ask_structured(client, Settings(model=MODEL_DEV, effort="low"), question, Routage,
                                   system=ROUTER_SYSTEM)
    return routage.route


async def _text(client: AsyncAnthropic, settings: Settings, system: str, prompt: str) -> str:
    """Une requête simple, sans outil (fourni)."""
    message = await client.messages.create(**base_params(settings, system),
                                           messages=[{"role": "user", "content": prompt}])
    return "".join(b.text for b in message.content if b.type == "text")


async def review(client: AsyncAnthropic, settings: Settings, data: str) -> str:
    """Parallélisation, puis chaînage.

    1. les trois PERSPECTIVES lisent les mêmes données EN MÊME TEMPS (asyncio.gather),
       chacune avec son system prompt ; le prompt est data dans des balises <donnees> ;
    2. la synthèse (SYNTHESIS_SYSTEM) reçoit les trois avis, chacun dans une balise
       au nom de la perspective (<volume>…</volume>, etc.).
    Renvoie le texte de la synthèse.
    """
    prompt = f"<donnees>\n{data}\n</donnees>"
    opinions = await asyncio.gather(*(_text(client, settings, system, prompt) for system in PERSPECTIVES.values()))
    tagged = "\n".join(f"<{name}>\n{opinion}\n</{name}>" for name, opinion in zip(PERSPECTIVES, opinions))
    return await _text(client, settings, SYNTHESIS_SYSTEM, tagged)


async def answer(client: AsyncAnthropic, settings: Settings, toolbox: ToolBox, question: str,
                 weeks: int = 4) -> WorkflowResult:
    """Le point d'entrée : le code route, puis choisit la suite.

    - "hors_sujet" : OFF_TOPIC, sans autre appel au modèle ;
    - "donnees" : l'agent de l'étape 2 (run_agent), qui choisit ses outils ;
    - "conseil" : le code récupère lui-même le volume (toolbox.run(VOLUME, {"semaines": weeks})),
      sans demander au modèle, puis review().
    model_calls compte TOUS les appels au modèle, routage compris.
    """
    chosen = await route(client, question)
    if chosen == "hors_sujet":
        return WorkflowResult(chosen, OFF_TOPIC, 1)
    if chosen == "donnees":
        run = await run_agent(client, settings, toolbox, [{"role": "user", "content": question}])
        return WorkflowResult(chosen, run.text, 1 + run.turns)
    outcome = await toolbox.run(VOLUME, {"semaines": weeks})
    data: Any = outcome.content if outcome.is_error else json.loads(outcome.content)
    text = await review(client, settings, json.dumps({"question": question, "volume": data}, ensure_ascii=False))
    return WorkflowResult(chosen, text, 1 + len(PERSPECTIVES) + 1)
