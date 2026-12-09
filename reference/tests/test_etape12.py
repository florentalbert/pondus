# tests/test_etape12.py
"""Étape 12 : un sous-agent avec ses propres outils, son modèle et son contexte."""
import json

import pytest
from claude_agent_sdk import ClaudeAgentOptions, query

from pondus.agent import base_options, run_turn
from pondus.analyst import ANALYST, ANALYST_PROMPT, agent_options
from pondus.config import MODEL_QUALITY, Settings, merge_options
from pondus.onus_api import ApiClient
from pondus.tools import ONUS_TOOLS, VOLUME, tool_options
from tests.fakes import EXPECTED_VOLUME_4W, result_text, system_text, text, tool_names, tool_results, tool_use

DELEGATE = tool_use("Agent", {"subagent_type": ANALYST, "description": "Analyse du volume",
                              "prompt": "Volume des 4 dernières semaines."})


@pytest.fixture
async def report_and_requests(fake_model, fake_onus):
    # Le coach délègue ; l'analyste appelle son outil puis conclut ; le coach synthétise.
    fake_model.reply(DELEGATE)
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}), agent="analyste de données")
    fake_model.reply(text("Pectoraux 8, dos 6."), agent="analyste de données", input_tokens=500, output_tokens=30)
    fake_model.reply(text("Ton dos est en retard sur tes pectoraux."))
    api = ApiClient.from_env()
    try:
        options = merge_options(base_options(Settings(model=MODEL_QUALITY)), tool_options(api), agent_options())
        report = await run_turn(query(prompt="Bilan ?", options=ClaudeAgentOptions(**options)), lambda _: None)
    finally:
        await api.aclose()
    coach = [r for r in fake_model.requests if ANALYST_PROMPT[:30] not in system_text(r)]
    analyst = [r for r in fake_model.requests if ANALYST_PROMPT[:30] in system_text(r)]
    return report, coach, analyst


@pytest.mark.anyio
async def test_coach_can_delegate_to_the_analyst(report_and_requests):
    _, coach, _ = report_and_requests
    assert "Agent" in tool_names(coach[0])
    # Le CLI liste les sous-agents disponibles dans un message système de la requête.
    assert "- analyste: Analyse les données" in json.dumps(coach[0]["messages"], ensure_ascii=False)


@pytest.mark.anyio
async def test_analyst_has_its_own_prompt_model_and_tools(report_and_requests):
    _, _, analyst = report_and_requests
    assert len(analyst) == 2
    assert analyst[0]["model"].startswith("claude-haiku")
    assert "Tu es Pondus" not in system_text(analyst[0])  # contexte séparé
    assert set(tool_names(analyst[0])) - {"DeferredToolPlaceholder"} == set(ONUS_TOOLS)
    [result] = tool_results(analyst[1])
    assert json.loads(result_text(result))["series_ponderees_total"] == EXPECTED_VOLUME_4W


@pytest.mark.anyio
async def test_coach_waits_for_the_report(report_and_requests):
    report, coach, _ = report_and_requests
    assert len(coach) == 2
    [result] = tool_results(coach[1])
    assert "Pectoraux 8, dos 6." in result_text(result)  # le rapport, pas « lancé en arrière-plan »
    assert report.text.endswith("Ton dos est en retard sur tes pectoraux.")


@pytest.mark.anyio
async def test_subagent_cost_is_in_the_total(report_and_requests):
    report, _, _ = report_and_requests
    assert report.input_tokens == 3 * 1000 + 500  # model_usage inclut le sous-agent
    assert "Agent" in report.tools_used and VOLUME in report.tools_used


@pytest.mark.anyio
async def test_builtin_subagents_are_refused(fake_model, isolated_env):
    fake_model.reply(tool_use("Agent", {"subagent_type": "general-purpose", "description": "x", "prompt": "Écris."}))
    fake_model.reply(text("Tant pis."))
    options = merge_options(base_options(Settings()), agent_options())
    await run_turn(query(prompt="Bilan ?", options=ClaudeAgentOptions(**options)), lambda _: None)
    [result] = tool_results(fake_model.requests[1])
    assert "analyste" in result_text(result) and len(fake_model.requests) == 2  # aucun sous-agent lancé


def test_merge_keeps_hooks_from_every_step():
    from pondus.guards import guard_options

    async def confirm(_):
        return False

    hooks = merge_options(guard_options(confirm), agent_options())["hooks"]["PreToolUse"]
    assert [m.matcher for m in hooks] == ["Write|Edit", "Agent"]
