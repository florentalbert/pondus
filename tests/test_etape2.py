# tests/test_etape2.py
"""Étape 2 : la boucle d'outils écrite à la main."""
import asyncio
import json
import time
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from pondus.api.loop import run_agent, run_tools
from pondus.api.tools import RECENT, VOLUME, ToolOutcome
from pondus.cli import app
from pondus.config import Settings
from tests.fakes import EXPECTED_VOLUME_4W, result_text, text, tool_names, tool_results, tool_use


def ask(question: str) -> list[dict]:
    return [{"role": "user", "content": question}]


@pytest.mark.anyio
async def test_one_tool_round_trip(fake_model, client, toolbox):
    fake_model.reply(text("Je regarde."), tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Pectoraux : 8 séries."))
    result = await run_agent(client, Settings(), toolbox, ask("Mon volume ?"))
    first, second = fake_model.requests
    assert tool_names(first) == [RECENT, VOLUME]
    [block] = tool_results(second)
    assert json.loads(result_text(block))["series_ponderees_total"] == EXPECTED_VOLUME_4W
    assert second["messages"][1]["content"][1]["type"] == "tool_use"  # la demande d'outil est dans l'historique
    assert (result.text, result.stop_reason, result.turns, result.tools_used) == ("Pectoraux : 8 séries.", "end_turn", 2, [VOLUME])
    assert result.input_tokens == 2000


@pytest.mark.anyio
async def test_parallel_calls_come_back_in_one_message(fake_model, client, toolbox):
    fake_model.reply(tool_use(RECENT, {"limite": 2}), tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Voilà."))
    await run_agent(client, Settings(), toolbox, ask("Tout ?"))
    last = fake_model.requests[1]["messages"]
    assert [m["role"] for m in last] == ["user", "assistant", "user"]
    calls = [b["id"] for b in last[1]["content"] if b["type"] == "tool_use"]
    assert [b["tool_use_id"] for b in last[2]["content"]] == calls


@pytest.mark.anyio
async def test_run_tools_runs_calls_concurrently():
    class SlowBox:
        async def run(self, name, args):
            await asyncio.sleep(0.3)
            return ToolOutcome(name)

    blocks = [SimpleNamespace(id=f"t{i}", name=f"outil{i}", input={}) for i in range(3)]
    start = time.perf_counter()
    results = await run_tools(SlowBox(), blocks)
    assert time.perf_counter() - start < 0.6, "les trois appels doivent tourner en même temps"
    assert [r["tool_use_id"] for r in results] == ["t0", "t1", "t2"]
    assert [r["content"] for r in results] == ["outil0", "outil1", "outil2"]


@pytest.mark.anyio
async def test_errors_go_back_to_the_model(fake_model, client, toolbox):
    fake_model.reply(tool_use("supprimer_seances", {}))
    fake_model.reply(text("Je ne peux pas."))
    await run_agent(client, Settings(), toolbox, ask("Efface tout."))
    [block] = tool_results(fake_model.requests[1])
    assert block["is_error"] is True and VOLUME in result_text(block)


@pytest.mark.anyio
async def test_max_turns_stops_a_looping_model(fake_model, client, toolbox):
    for _ in range(2):
        fake_model.reply(tool_use(RECENT, {"limite": 1}))
    result = await run_agent(client, Settings(), toolbox, ask("Boucle"), max_turns=2)
    assert result.stop_reason == "max_turns" and result.turns == 2 and len(fake_model.requests) == 2


@pytest.mark.anyio
async def test_other_stop_reasons_end_the_loop(fake_model, client, toolbox):
    fake_model.reply(text("Réponse coup"), stop_reason="max_tokens")
    result = await run_agent(client, Settings(), toolbox, ask("Long"))
    assert result.stop_reason == "max_tokens" and result.turns == 1


def test_cli_api_bilan(fake_model, fake_onus):
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Bilan : pectoraux 8 séries."))
    result = CliRunner().invoke(app, ["api", "bilan"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "Bilan : pectoraux 8 séries." in result.output and "→ volume_hebdo" in result.output
