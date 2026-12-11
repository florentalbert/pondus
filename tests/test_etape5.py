# tests/test_etape5.py
"""Étape 5 : coût d'une réponse, points de cache, comptage des tokens, traitement par lots."""
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from pondus.api.client import base_params
from pondus.api.cost import collect, cost_usd, count_tokens, submit_batch, with_cache
from pondus.api.loop import run_agent
from pondus.api.tools import TOOLS_V1
from pondus.cli import app
from pondus.config import MODEL_DEV, MODEL_QUALITY, Settings
from tests.fakes import text

EPHEMERAL = {"type": "ephemeral"}


def usage(input_tokens=0, output_tokens=0, read=None, write=None):
    return SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens,
                           cache_read_input_tokens=read, cache_creation_input_tokens=write)


def test_cost_counts_each_kind_of_token():
    assert cost_usd(usage(1_000_000), MODEL_DEV) == pytest.approx(0.10)
    assert cost_usd(usage(0, 1_000_000), MODEL_QUALITY) == pytest.approx(10.0)
    assert cost_usd(usage(0, 0, read=1_000_000), MODEL_DEV) == pytest.approx(0.01)
    assert cost_usd(usage(0, 0, write=1_000_000), MODEL_DEV) == pytest.approx(0.125)
    assert cost_usd(usage(1_000_000, 1_000_000), MODEL_DEV, batch=True) == pytest.approx(0.30)


def test_with_cache_marks_three_layers():
    params = {**base_params(Settings()), "tools": TOOLS_V1, "messages": []}
    cached = with_cache(params)
    assert cached["tools"][-1]["cache_control"] == EPHEMERAL and "cache_control" not in cached["tools"][0]
    assert cached["system"] == [{"type": "text", "text": params["system"], "cache_control": EPHEMERAL}]
    assert cached["cache_control"] == EPHEMERAL
    assert "cache_control" not in params["tools"][-1] and isinstance(params["system"], str)  # original intact


@pytest.mark.anyio
async def test_cached_requests_report_cache_usage(fake_model, client, toolbox):
    fake_model.reply(text("OK."), input_tokens=50, cache_read=3000, cache_write=200)
    cached = with_cache({"tools": TOOLS_V1, "system": "Tu es Pondus."})
    result = await run_agent(client, Settings(), toolbox, [{"role": "user", "content": "?"}], **cached)
    request = fake_model.requests[0]
    assert request["cache_control"] == EPHEMERAL and request["system"][0]["cache_control"] == EPHEMERAL
    assert (result.cache_read_tokens, result.cache_write_tokens) == (3000, 200)


@pytest.mark.anyio
async def test_count_tokens_calls_the_free_endpoint(fake_model, client):
    params = {**base_params(Settings()), "messages": [{"role": "user", "content": "Bonjour"}]}
    assert await count_tokens(client, params) > 0
    assert fake_model.requests == [] and "max_tokens" not in fake_model.count_requests[0]


@pytest.mark.anyio
async def test_batch_results_are_matched_by_custom_id(fake_model, client):
    fake_model.reply(text("Réponse A"))
    fake_model.fail(500, "api_error")
    fake_model.reply(text("Réponse C"))
    batch_id = await submit_batch(client, Settings(), {"a": "Question A", "b": "Question B", "c": "Question C"})
    answers = await collect(client, batch_id, poll_s=0)
    assert answers == {"a": "Réponse A", "b": "ERREUR : errored", "c": "Réponse C"}
    assert fake_model.paths.count(f"GET /v1/messages/batches/{batch_id}") >= 2  # on a bien attendu la fin


def test_cli_api_lot(fake_model):
    for _ in range(10):
        fake_model.reply(text("Réponse."))
    result = CliRunner().invoke(app, ["api", "lot", "--poll", "0"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert result.output.count("Réponse.") == 10
