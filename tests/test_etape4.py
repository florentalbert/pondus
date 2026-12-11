# tests/test_etape4.py
"""Étape 4 : des descriptions qui font choisir le bon outil, un schéma strict, des exemples valides."""
import re

import jsonschema
import pytest

from pondus.api.loop import run_agent
from pondus.api.tool_design import TOOLS_V2, harden
from pondus.api.tools import RECENT, TOOLS_V1, VOLUME
from pondus.config import Settings
from tests.fakes import text

OTHER = {RECENT: VOLUME, VOLUME: RECENT}


def test_harden_makes_a_strict_copy():
    tool = TOOLS_V1[1]
    hardened = harden(tool, [{"semaines": 4}])
    assert hardened["strict"] is True and hardened["input_examples"] == [{"semaines": 4}]
    schema = hardened["input_schema"]
    assert schema["additionalProperties"] is False and schema["required"] == ["semaines"]
    assert "maximum" not in schema["properties"]["semaines"]  # contrainte non gérée par le mode strict…
    assert "maximum: 12" in schema["properties"]["semaines"]["description"]  # … déplacée dans la description
    assert "strict" not in tool and "maximum" in tool["input_schema"]["properties"]["semaines"]  # original intact


@pytest.mark.parametrize("tool", TOOLS_V2, ids=lambda t: t["name"])
def test_v2_tools_follow_the_lesson(tool):
    description = tool["description"]
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", description) if s.strip()]
    assert len(sentences) >= 3, "au moins 3 à 4 phrases"
    assert OTHER[tool["name"]] in description, "dire quand utiliser l'autre outil"
    assert "N'utilise pas" in description or "ne pas utiliser" in description.lower()
    assert tool["strict"] is True and tool["input_examples"]
    original = next(t for t in TOOLS_V1 if t["name"] == tool["name"])
    for example in tool["input_examples"]:
        jsonschema.validate(example, original["input_schema"])  # sinon l'API répond 400


@pytest.mark.anyio
async def test_v2_tools_are_sent_as_is(fake_model, client, toolbox):
    fake_model.reply(text("OK."))
    await run_agent(client, Settings(), toolbox, [{"role": "user", "content": "?"}], tools=TOOLS_V2)
    sent = {t["name"]: t for t in fake_model.requests[0]["tools"]}
    assert sent[VOLUME]["strict"] is True and sent[VOLUME]["input_examples"] == [{"semaines": 4}, {"semaines": 12}]
