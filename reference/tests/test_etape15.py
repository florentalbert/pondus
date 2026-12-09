# tests/test_etape15.py
"""Étape 15 : la même évaluation sur le coach du jour 1 (API Messages) et sur celui du jour 2 (Agent SDK)."""
import json

import pytest

from pondus.api.compare import compare
from pondus.api.evaluation import Case
from pondus.config import Settings
from pondus.onus_api import ApiClient
from pondus.tools import VOLUME as SDK_VOLUME
from pondus.api.tools import VOLUME
from tests.fakes import text, tool_use


@pytest.mark.anyio
async def test_compare_runs_both_implementations(fake_model, fake_onus, client):
    case = Case(id="volume", question="Mon volume ?", outils_attendus=[VOLUME], criteres="Chiffres.")
    fake_model.reply(tool_use(SDK_VOLUME, {"semaines": 4}))  # jour 2 : le CLI de l'Agent SDK
    fake_model.reply(text("Pectoraux : 8."))
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))  # jour 1 : ta boucle
    fake_model.reply(text("Pectoraux : 8."))
    for _ in range(2):
        fake_model.reply(text(json.dumps({"raisonnement": "Juste.", "correct": True})), agent="correcteur")
    api = ApiClient.from_env()
    try:
        rows = await compare(client, Settings(), api, [case])
    finally:
        await api.aclose()
    assert [(r.implementation, r.tools_ok, r.judge_ok, r.turns) for r in rows] == [
        ("agent-sdk", True, True, 2), ("api", True, True, 2)]



@pytest.mark.live
@pytest.mark.anyio
async def test_live_compare_on_one_case():
    """Payant : environ 0,01 $ (Haiku pour le coach, Sonnet pour le juge). Lance : uv run --env-file .env pytest -m live

    Fait tourner les deux implémentations sur un vrai cas, avec le vrai modèle, et les fait noter.
    """
    from pondus.api.client import make_client
    from pondus.api.evaluation import load_cases

    client, api = make_client(), ApiClient.from_env()
    try:
        rows = await compare(client, Settings(effort="low", max_budget_usd=0.05), api, load_cases()[:1])
    finally:
        await api.aclose()
        await client.close()
    assert [r.implementation for r in rows] == ["agent-sdk", "api"]
    for row in rows:
        assert row.input_tokens > 0 and row.turns >= 1, row
