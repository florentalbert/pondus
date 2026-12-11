# src/pondus/api/evaluation.py
"""Étape 3 : évaluer le coach sur un jeu de référence, par du code et par un modèle juge."""
import json
from dataclasses import dataclass, field
from importlib.resources import files
from typing import Any

from anthropic import AsyncAnthropic
from pydantic import BaseModel

from pondus.api.client import ask_structured
from pondus.api.loop import run_agent
from pondus.api.tools import TOOLS_V1, ToolBox
from pondus.config import MODEL_QUALITY, Settings


class Case(BaseModel):
    """Un cas du jeu de référence (fourni, dans data/golden.json)."""

    id: str
    question: str
    outils_attendus: list[str]
    outils_interdits: list[str] = []
    criteres: str


class Labeled(BaseModel):
    """Une réponse notée par un humain (fourni, dans data/judge_labels.json)."""

    question: str
    criteres: str
    reponse: str
    humain: bool


class Verdict(BaseModel):
    """La sortie structurée du juge. Le raisonnement vient AVANT le verdict."""

    # ★ À RETENIR 1 — L'ordre des champs compte : le modèle les écrit dans l'ordre du schéma.
    raisonnement: str
    correct: bool


@dataclass
class CaseResult:
    case_id: str
    tools_ok: bool
    judge_ok: bool
    tools_used: list[str] = field(default_factory=list)
    answer: str = ""
    reason: str = ""
    turns: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


def load_cases() -> list[Case]:
    return [Case(**c) for c in json.loads((files("pondus") / "data" / "golden.json").read_text(encoding="utf-8"))]


def load_labels() -> list[Labeled]:
    return [Labeled(**c) for c in json.loads((files("pondus") / "data" / "judge_labels.json").read_text(encoding="utf-8"))]


JUDGE_SYSTEM = """Tu es le correcteur d'un coach de musculation.
Tu reçois une question, les critères d'une bonne réponse et la réponse du coach.
Tu juges uniquement si la réponse remplit TOUS les critères. Le style ne compte pas.
Explique d'abord ton raisonnement en deux phrases au plus, puis donne ton verdict."""


def judge_prompt(question: str, criteres: str, reponse: str) -> str:
    return f"<question>\n{question}\n</question>\n<criteres>\n{criteres}\n</criteres>\n<reponse>\n{reponse}\n</reponse>"


def grade_tools(case: Case, tools_used: list[str]) -> bool:
    """Notation par du code : chaque outil attendu a été appelé, aucun outil interdit ne l'a été."""
    # ★ À RETENIR 2 — Ce qui se vérifie exactement se note par du code : gratuit, instantané, et
    # toujours le même résultat. `<=` teste l'inclusion d'ensembles, `isdisjoint` l'absence de point commun.
    used = set(tools_used)
    return set(case.outils_attendus) <= used and used.isdisjoint(case.outils_interdits)


async def judge(client: AsyncAnthropic, model: str, question: str, criteres: str, reponse: str) -> Verdict:
    """Notation par un modèle : sortie structurée Verdict, avec JUDGE_SYSTEM et judge_prompt()."""
    # ★ À RETENIR 3 — Un « LLM juge » n'est qu'une requête ordinaire : un system prompt de correcteur,
    # des critères explicites, des balises XML qui séparent les données, une sortie structurée.
    # Il ne voit QUE ce prompt : ni les outils appelés, ni les données qu'ils ont renvoyées.
    return await ask_structured(client, Settings(model=model), judge_prompt(question, criteres, reponse),
                                Verdict, system=JUDGE_SYSTEM)


def agreement(pairs: list[tuple[bool, bool]]) -> dict[str, float]:
    """Accord entre le juge et l'humain. pairs : (verdict du juge, verdict humain).

    Renvoie n, accord (proportion d'accords, 0 si n == 0), faux_positifs (le juge
    accepte, l'humain refuse) et faux_negatifs (le juge refuse, l'humain accepte).
    """
    # ★ À RETENIR 4 — L'accord seul ne suffit pas : il faut savoir DANS QUEL SENS le juge se trompe.
    # Un faux positif laisse passer une mauvaise réponse ; un faux négatif en rejette une bonne.
    n = len(pairs)
    return {
        "n": n,
        "accord": sum(juge == humain for juge, humain in pairs) / n if n else 0.0,
        "faux_positifs": sum(juge and not humain for juge, humain in pairs),
        "faux_negatifs": sum(humain and not juge for juge, humain in pairs),
    }


async def calibrate(client: AsyncAnthropic, model: str, labels: list[Labeled]) -> dict[str, float]:
    """Fait juger chaque réponse notée par un humain, puis mesure l'accord."""
    # ★ À RETENIR 5 — Calibrer, c'est évaluer le JUGE avant de s'en servir : il note des réponses déjà
    # notées par un humain, et on compare. Il ne reçoit jamais la note humaine.
    pairs = []
    for label in labels:
        verdict = await judge(client, model, label.question, label.criteres, label.reponse)
        pairs.append((verdict.correct, label.humain))
    return agreement(pairs)


async def run_eval(client: AsyncAnthropic, settings: Settings, toolbox: ToolBox, cases: list[Case],
                   tools: list[dict[str, Any]] = TOOLS_V1, judge_model: str = MODEL_QUALITY) -> list[CaseResult]:
    """Lance le coach (run_agent) sur chaque cas, puis note par le code ET par le juge.

    Chaque cas part d'une conversation vide. Les cas tournent l'un après l'autre :
    l'ordre des requêtes reste ainsi prévisible (et le débit, raisonnable).
    """
    results = []
    for case in cases:
        # ★ À RETENIR 6 — Une liste `messages` NEUVE par cas : comme l'historique est la seule mémoire,
        # les cas sont indépendants et une réponse ne peut pas influencer la suivante.
        run = await run_agent(client, settings, toolbox, [{"role": "user", "content": case.question}], tools=tools)

        # ★ À RETENIR 7 — Deux modèles, deux rôles : `settings.model` répond, `judge_model` note.
        verdict = await judge(client, judge_model, case.question, case.criteres, run.text)

        # Les deux notes restent séparées : on sait ainsi si c'est le choix d'outil ou la rédaction qui pèche.
        results.append(CaseResult(
            case_id=case.id,
            tools_ok=grade_tools(case, run.tools_used),
            judge_ok=verdict.correct,
            tools_used=run.tools_used,
            answer=run.text,
            reason=verdict.raisonnement,
            turns=run.turns,
            input_tokens=run.input_tokens,
            output_tokens=run.output_tokens,
        ))
    return results


def summarize(results: list[CaseResult]) -> dict[str, float]:
    """Totaux d'une évaluation (fourni)."""
    n = len(results) or 1
    return {
        "cas": len(results),
        "outils_ok": sum(r.tools_ok for r in results),
        "juge_ok": sum(r.judge_ok for r in results),
        "tous_ok": sum(r.tools_ok and r.judge_ok for r in results),
        "tours_moyens": sum(r.turns for r in results) / n,
        "entree_moyenne": round(sum(r.input_tokens for r in results) / n),
    }
