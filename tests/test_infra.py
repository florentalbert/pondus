# tests/test_infra.py
"""Étape 0 : l'infrastructure de test fonctionne, et les doubles restent fidèles à la réalité."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import anthropic
import pytest
from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, TextBlock, query

from pondus.analysis import weighted_volume
from pondus.config import MODEL_DEV
from pondus.onus_api import ApiClient
from tests.fakes import EXPECTED_VOLUME_4W, TEMPLATES, make_workouts, sse_events, text, tool_use
from tests.shapes import missing_in, shape

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.anyio
async def test_fake_model_drives_the_real_cli(fake_model):
    fake_model.reply(text("Bonjour depuis le faux modèle"))
    options = ClaudeAgentOptions(model=MODEL_DEV, tools=[], setting_sources=[], system_prompt="Test.")
    messages = [m async for m in query(prompt="Salut", options=options)]
    texts = [b.text for m in messages if isinstance(m, AssistantMessage) for b in m.content if isinstance(b, TextBlock)]
    assert texts == ["Bonjour depuis le faux modèle"]
    assert isinstance(messages[-1], ResultMessage) and messages[-1].num_turns == 1
    assert len(fake_model.requests) == 1
    assert fake_model.requests[0]["messages"][0]["content"] == "Salut"


def test_fake_stream_is_valid_for_the_official_sdk(fake_model):
    """Le SDK anthropic, qui sait lire la vraie API, doit savoir lire le faux modèle."""
    fake_model.reply(text("Je regarde."), tool_use("volume_hebdo", {"semaines": 4}))
    client = anthropic.Anthropic(base_url=fake_model.env["ANTHROPIC_BASE_URL"], api_key="sk-fake")
    with client.messages.stream(model=MODEL_DEV, max_tokens=100, messages=[{"role": "user", "content": "x"}]) as stream:
        message = stream.get_final_message()
    assert [b.type for b in message.content] == ["text", "tool_use"]
    assert message.content[1].input == {"semaines": 4}
    assert message.stop_reason == "tool_use"


@pytest.mark.anyio
async def test_api_client_reads_the_fake_api(fake_onus):
    api = ApiClient.from_env()
    try:
        workouts = await api.get_workouts_since(datetime.now(timezone.utc) - timedelta(weeks=4))
        templates = await api.get_all_exercise_templates()
    finally:
        await api.aclose()
    assert [w["id"] for w in workouts] == ["w1", "w2", "w3", "w4"]  # pagination parcourue, w5 exclue
    assert weighted_volume(workouts, {t["id"]: t for t in templates}) == EXPECTED_VOLUME_4W


@pytest.mark.skipif(not (FIXTURES / "onus_workouts.json").exists(), reason="lance scripts/capture_onus.py")
def test_fake_api_only_uses_real_fields():
    real_workouts = json.loads((FIXTURES / "onus_workouts.json").read_text())
    real_templates = json.loads((FIXTURES / "onus_templates.json").read_text())
    fake_workouts = {"page": 1, "page_count": 1, "workouts": make_workouts(datetime.now(timezone.utc))}
    fake_templates = {"page": 1, "page_count": 1, "exercise_templates": TEMPLATES}
    assert missing_in(shape(real_workouts), shape(fake_workouts)) == []
    assert missing_in(shape(real_templates), shape(fake_templates)) == []
    real_types = {s["type"] for w in real_workouts["workouts"] for e in w["exercises"] for s in e["sets"]}
    assert real_types <= {"warmup", "normal", "failure", "dropset"}


@pytest.mark.skipif(not (FIXTURES / "sse_shapes.json").exists(), reason="lance scripts/capture_sse.py (payant)")
def test_fake_stream_only_uses_real_fields():
    real = json.loads((FIXTURES / "sse_shapes.json").read_text())
    blocks = [text("a b"), tool_use("volume_hebdo", {"semaines": 4})]
    for name, data in sse_events(blocks, MODEL_DEV, 10, 5):
        key = name + ("/" + (data.get("content_block") or data.get("delta") or {}).get("type", "")
                      if name in ("content_block_start", "content_block_delta") else "")
        assert key in real, f"événement {key} jamais vu dans la vraie API"
        assert missing_in(real[key], shape(data)) == [], key
