# tests/test_etape3.py
"""Étape 3 : évaluation par le code et par un modèle juge, juge calibré sur des notes humaines."""
import json

import pytest

from pondus.api.evaluation import (JUDGE_SYSTEM, Case, Labeled, agreement, calibrate, grade_tools, judge, load_cases,
                                   load_labels, run_eval, summarize)
from pondus.api.tools import RECENT, VOLUME
from pondus.config import MODEL_QUALITY, Settings
from tests.fakes import system_text, text, tool_use

JUGE = "correcteur"  # mot du system prompt du juge : ses réponses scriptées vont dans sa file


def verdict(correct: bool, reason: str = "Raison.") -> dict:
    return text(json.dumps({"raisonnement": reason, "correct": correct}))


def test_reference_data_is_provided():
    cases, labels = load_cases(), load_labels()
    assert len(cases) == 10 and len({c.id for c in cases}) == 10
    assert sum(label.humain for label in labels) == 5 and len(labels) == 10
    assert JUGE in JUDGE_SYSTEM


def test_grade_tools():
    case = Case(id="x", question="?", outils_attendus=[VOLUME], outils_interdits=[RECENT], criteres="")
    assert grade_tools(case, [VOLUME])
    assert grade_tools(case, [VOLUME, VOLUME])
    assert not grade_tools(case, [])
    assert not grade_tools(case, [VOLUME, RECENT])
    assert grade_tools(Case(id="y", question="?", outils_attendus=[], criteres=""), [])


def test_agreement():
    pairs = [(True, True), (False, False), (True, False), (False, True), (True, True)]
    assert agreement(pairs) == {"n": 5, "accord": 0.6, "faux_positifs": 1, "faux_negatifs": 1}
    assert agreement([])["accord"] == 0


@pytest.mark.anyio
async def test_judge_is_a_structured_request(fake_model, client):
    fake_model.reply(verdict(False, "La cible est inventée."), agent=JUGE)
    result = await judge(client, MODEL_QUALITY, "Ma cible ?", "Demande la cible.", "Ta cible est 10.")
    assert (result.correct, result.raisonnement) == (False, "La cible est inventée.")
    request = fake_model.requests[0]
    assert request["model"] == MODEL_QUALITY and JUGE in system_text(request)
    assert list(request["output_config"]["format"]["schema"]["properties"]) == ["raisonnement", "correct"]
    assert "<reponse>\nTa cible est 10.\n</reponse>" in request["messages"][0]["content"]


@pytest.mark.anyio
async def test_calibrate_compares_with_human_labels(fake_model, client):
    labels = [Labeled(question="q", criteres="c", reponse="r", humain=h) for h in (True, True, False)]
    for answer in (True, False, False):
        fake_model.reply(verdict(answer), agent=JUGE)
    assert await calibrate(client, MODEL_QUALITY, labels) == {"n": 3, "accord": 2 / 3, "faux_positifs": 0,
                                                              "faux_negatifs": 1}


@pytest.mark.anyio
async def test_run_eval_scores_each_case_both_ways(fake_model, client, toolbox):
    cases = [Case(id="volume", question="Mon volume ?", outils_attendus=[VOLUME], criteres="Chiffres."),
             Case(id="repos", question="Repos ?", outils_attendus=[], outils_interdits=[VOLUME], criteres="Général.")]
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Pectoraux : 8."))
    fake_model.reply(verdict(True), agent=JUGE)
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))  # outil interdit pour ce cas
    fake_model.reply(text("Deux minutes."))
    fake_model.reply(verdict(True), agent=JUGE)
    results = await run_eval(client, Settings(), toolbox, cases)
    assert [(r.case_id, r.tools_ok, r.judge_ok, r.turns) for r in results] == [("volume", True, True, 2),
                                                                             ("repos", False, True, 2)]
    judged = [r for r in fake_model.requests if JUGE in system_text(r)]
    assert "Pectoraux : 8." in judged[0]["messages"][0]["content"]
    assert summarize(results)["tous_ok"] == 1
