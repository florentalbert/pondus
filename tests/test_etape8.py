# tests/test_etape8.py
"""Étape 8 : workflow (routage, parallélisation, chaînage) à côté de l'agent."""
import json

import pytest
from typer.testing import CliRunner

from pondus.api.tools import VOLUME
from pondus.api.workflows import OFF_TOPIC, PERSPECTIVES, answer, review, route
from pondus.cli import app
from pondus.config import MODEL_DEV, Settings
from tests.fakes import system_text, text, tool_use

ROUTER = "aiguilleur"
EXPERTS = {"volume": "expert du volume", "equilibre": "expert de l'équilibre",
           "recuperation": "expert de la récupération"}
SYNTHESIS = "avis de trois experts"


def routed(value: str) -> dict:
    return text(json.dumps({"route": value}))


def script_review(fake_model) -> None:
    for name, marker in EXPERTS.items():
        fake_model.reply(text(f"Avis {name}."), agent=marker)
    fake_model.reply(text("Synthèse : plus de dos."), agent=SYNTHESIS)


@pytest.mark.anyio
async def test_route_is_cheap_and_structured(fake_model, client):
    fake_model.reply(routed("conseil"), agent=ROUTER)
    assert await route(client, "Que dois-je changer ?") == "conseil"
    request = fake_model.requests[0]
    assert request["model"] == MODEL_DEV and request["output_config"]["effort"] == "low"
    assert request["output_config"]["format"]["schema"]["properties"]["route"]["enum"] == ["donnees", "conseil", "hors_sujet"]


@pytest.mark.anyio
async def test_review_runs_experts_then_chains_a_synthesis(fake_model, client):
    script_review(fake_model)
    assert await review(client, Settings(), '{"chest": 8}') == "Synthèse : plus de dos."
    experts = [r for r in fake_model.requests if SYNTHESIS not in system_text(r)]
    assert len(experts) == 3 and all('{"chest": 8}' in r["messages"][0]["content"] for r in experts)
    synthesis = fake_model.requests[-1]
    assert SYNTHESIS in system_text(synthesis)
    for name in PERSPECTIVES:
        assert f"<{name}>\nAvis {name}.\n</{name}>" in synthesis["messages"][0]["content"]


@pytest.mark.anyio
async def test_off_topic_costs_a_single_call(fake_model, client, toolbox):
    fake_model.reply(routed("hors_sujet"), agent=ROUTER)
    result = await answer(client, Settings(), toolbox, "Une recette de crêpes ?")
    assert (result.route, result.text, result.model_calls) == ("hors_sujet", OFF_TOPIC, 1)


@pytest.mark.anyio
async def test_data_questions_go_to_the_agent(fake_model, client, toolbox):
    fake_model.reply(routed("donnees"), agent=ROUTER)
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Pectoraux : 8."))
    result = await answer(client, Settings(), toolbox, "Mon volume ?")
    assert (result.route, result.text, result.model_calls) == ("donnees", "Pectoraux : 8.", 3)


@pytest.mark.anyio
async def test_advice_fetches_data_in_code_then_reviews(fake_model, client, toolbox):
    fake_model.reply(routed("conseil"), agent=ROUTER)
    script_review(fake_model)
    result = await answer(client, Settings(), toolbox, "Que dois-je changer ?")
    assert (result.route, result.model_calls) == ("conseil", 5)
    expert = next(r for r in fake_model.requests if EXPERTS["volume"] in system_text(r))
    assert "tools" not in expert  # le code a fourni les données : aucun outil proposé au modèle
    assert '"series_ponderees_total": {"chest": 8' in expert["messages"][0]["content"]
    assert toolbox.calls == [(VOLUME, {"semaines": 4})]


def test_cli_api_question(fake_model, fake_onus):
    fake_model.reply(routed("hors_sujet"), agent=ROUTER)
    result = CliRunner().invoke(app, ["api", "question", "Une recette ?"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "route : hors_sujet · 1 appel(s)" in result.output


@pytest.mark.live
@pytest.mark.anyio
async def test_live_api_accepts_every_request_of_day_1():
    """Payant : moins de 0,01 $ avec Haiku. Lance : uv run --env-file .env pytest -m live

    Vérifie que la vraie API accepte chaque forme de requête du jour 1 : streaming,
    sortie structurée, outils stricts avec exemples, points de cache, comptage, citations.
    """
    from pondus.api.client import Conversation, make_client
    from pondus.api.cost import count_tokens, with_cache
    from pondus.api.grounding import ask_document, programme
    from pondus.api.loop import run_agent
    from pondus.api.tool_design import TOOLS_V2
    from pondus.api.tools import ToolBox
    from pondus.api.workflows import route
    from pondus.config import coach_prompt
    from pondus.onus_api import ApiClient

    client, api = make_client(), ApiClient.from_env()
    settings = Settings(effort="low")
    try:
        reply = await Conversation(client, settings).send("Réponds juste : bonjour.", lambda _: None)
        assert reply.stop_reason == "end_turn" and reply.text
        assert await route(client, "Donne-moi une recette de crêpes.") == "hors_sujet"
        cached = with_cache({"tools": TOOLS_V2, "system": coach_prompt()})
        countable = {k: v for k, v in cached.items() if k != "cache_control"}  # le cache ne change pas le compte
        assert await count_tokens(client, {**countable, "model": settings.model,
                                           "messages": [{"role": "user", "content": "x"}]}) > 0
        result = await run_agent(client, settings, ToolBox(api), [{"role": "user", "content":
                                 "Combien de séries pondérées pour les triceps sur 4 semaines ?"}], **cached)
        assert result.stop_reason == "end_turn" and VOLUME in result.tools_used
        grounded = await ask_document(client, settings, "Quel jour n'ai-je pas accès à la salle ?", programme())
        assert grounded.found and grounded.citations
    finally:
        await api.aclose()
        await client.close()
