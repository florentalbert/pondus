# tests/test_etape9.py
"""Étape 9 : boucle d'agent, streaming des messages, options de base."""
import pytest
from claude_agent_sdk import ClaudeAgentOptions, query
from typer.testing import CliRunner

from pondus.agent import TurnReport, base_options, run_turn
from pondus.cli import app
from pondus.config import MODEL_DEV, Settings
from tests.fakes import system_text, text, tool_names, tool_use


async def ask(prompt: str, settings: Settings = Settings()) -> tuple[TurnReport, list[str]]:
    chunks: list[str] = []
    report = await run_turn(query(prompt=prompt, options=ClaudeAgentOptions(**base_options(settings))), chunks.append)
    return report, chunks


@pytest.mark.anyio
async def test_text_is_streamed_in_chunks(fake_model):
    fake_model.reply(text("Repos de deux à trois minutes."))
    report, chunks = await ask("Combien de repos ?")
    assert len(chunks) > 1, "le texte doit arriver en plusieurs morceaux (include_partial_messages)"
    assert "".join(chunks) == report.text == "Repos de deux à trois minutes."


@pytest.mark.anyio
async def test_report_has_session_cost_and_tokens(fake_model):
    fake_model.reply(text("OK."), input_tokens=1000, output_tokens=50)
    report, _ = await ask("Salut")
    assert report.session_id and report.subtype == "success" and not report.is_error
    assert report.num_turns == 1
    assert (report.input_tokens, report.output_tokens) == (1000, 50)
    assert report.cost_usd > 0  # estimation calculée par le CLI à partir de sa table de prix


@pytest.mark.anyio
async def test_options_send_the_coach_prompt_and_no_builtin_tool(fake_model):
    fake_model.reply(text("OK."))
    await ask("Salut")
    request = fake_model.requests[0]
    assert "Tu es Pondus" in system_text(request)
    assert tool_names(request) == []
    assert request["model"] == MODEL_DEV


@pytest.mark.anyio
async def test_no_extra_request_to_name_the_session(fake_model, monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC")  # seul base_options doit suffire
    fake_model.reply(text("OK."))
    await ask("Combien de repos entre deux séries lourdes ?")  # un prompt trop court n'aurait pas de titre
    assert len(fake_model.requests) == 1


@pytest.mark.anyio
async def test_effort_is_sent_only_when_set(fake_model):
    fake_model.reply(text("OK."))
    fake_model.reply(text("OK."))
    await ask("a")
    await ask("b", Settings(effort="low"))
    assert fake_model.requests[1]["output_config"]["effort"] == "low"
    assert "effort" not in base_options(Settings())


@pytest.mark.anyio
async def test_max_turns_stops_the_loop_without_raising(fake_model):
    fake_model.reply(tool_use("Read", {"file_path": "/tmp/x"}))  # le modèle veut continuer…
    report, _ = await ask("Boucle", Settings(max_turns=1))
    assert report.is_error and report.subtype == "error_max_turns"  # … le CLI s'arrête au premier tour
    assert len(fake_model.requests) == 1


def test_cli_ask(fake_model):
    fake_model.reply(text("Deux à trois minutes."))
    result = CliRunner().invoke(app, ["ask", "Combien de repos ?"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "Deux à trois minutes." in result.output
    assert "$" in result.output  # le coût estimé est affiché
