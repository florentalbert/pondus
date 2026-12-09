# tests/test_etape10.py
"""Étape 10 : outils personnalisés dans un serveur MCP intégré au SDK."""
import json

import pytest
from claude_agent_sdk import ClaudeAgentOptions, query
from typer.testing import CliRunner

from pondus.agent import base_options, run_turn
from pondus.cli import app
from pondus.config import Settings, merge_options
from pondus.onus_api import ApiClient
from pondus.tools import ONUS_TOOLS, RECENT, VOLUME, build_tools, tool_options
from tests.fakes import EXPECTED_VOLUME_4W, result_text, text, tool_results, tool_use


@pytest.fixture
async def api(fake_onus):
    client = ApiClient.from_env()
    yield client
    await client.aclose()


def by_name(tools):
    return {t.name: t for t in tools}


@pytest.mark.anyio
async def test_volume_tool_computes_on_the_server_side(api):
    result = await by_name(build_tools(api))["volume_hebdo"].handler({"semaines": 4})
    payload = json.loads(result["content"][0]["text"])
    assert payload["series_ponderees_total"] == EXPECTED_VOLUME_4W
    assert payload["seances"] == 4
    assert not result.get("is_error")


@pytest.mark.anyio
async def test_recent_tool_returns_compact_summaries(api):
    result = await by_name(build_tools(api))["seances_recentes"].handler({"limite": 2})
    payload = json.loads(result["content"][0]["text"])
    assert [s["titre"] for s in payload] == ["Séance 1", "Séance 2"]
    assert "sets" not in result["content"][0]["text"]  # résumé, pas les séries brutes


@pytest.mark.anyio
async def test_templates_are_fetched_once(api, fake_onus):
    volume = by_name(build_tools(api))["volume_hebdo"]
    await volume.handler({"semaines": 4})
    await volume.handler({"semaines": 2})
    assert fake_onus.paths.count("/v1/exercise_templates") == 1


@pytest.mark.anyio
async def test_api_error_becomes_a_readable_tool_error(monkeypatch):
    monkeypatch.setenv("ONUS_API_KEY", "x")
    monkeypatch.setenv("ONUS_API_URL", "http://127.0.0.1:9")  # port fermé
    api = ApiClient.from_env()
    try:
        result = await by_name(build_tools(api))["volume_hebdo"].handler({"semaines": 4})
    finally:
        await api.aclose()
    assert result["is_error"] is True
    assert "ONUS_API_URL" in result["content"][0]["text"]


def test_tool_names_follow_the_mcp_convention():
    assert ONUS_TOOLS == ["mcp__onus__seances_recentes", "mcp__onus__volume_hebdo"]


@pytest.mark.anyio
async def test_agent_loop_calls_the_tool_and_reads_its_result(fake_model, api):
    fake_model.reply(text("Je regarde ton volume."), tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Pectoraux : 8 séries."))
    options = ClaudeAgentOptions(**merge_options(base_options(Settings()), tool_options(api)))
    report = await run_turn(query(prompt="Mon volume ?", options=options), lambda _: None)

    first, second = fake_model.requests
    assert {RECENT, VOLUME} <= {t["name"] for t in first["tools"]}
    schema = next(t for t in first["tools"] if t["name"] == VOLUME)["input_schema"]
    assert schema["properties"]["semaines"]["maximum"] == 12
    [result] = tool_results(second)
    assert json.loads(result_text(result))["series_ponderees_total"] == EXPECTED_VOLUME_4W
    assert report.tools_used == [VOLUME] and report.num_turns == 2


def test_cli_bilan(fake_model, fake_onus):
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Bilan : pectoraux 8 séries."))
    result = CliRunner().invoke(app, ["bilan", "--weeks", "4"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "Bilan : pectoraux 8 séries." in result.output
    assert "volume_hebdo" in result.output
