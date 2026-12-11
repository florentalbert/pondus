# tests/test_etape1.py
"""Étape 1 : requête de base, historique tenu par ton code, streaming, sortie structurée."""
import pytest
from pydantic import BaseModel
from typer.testing import CliRunner

from pondus.api.client import Conversation, StructuredError, ask_structured, base_params
from pondus.cli import app
from pondus.config import MODEL_DEV, Settings
from tests.fakes import system_text, text


class Reponse(BaseModel):
    muscle: str
    series: float


def test_base_params():
    params = base_params(Settings())
    assert params["model"] == MODEL_DEV and params["max_tokens"] >= 4096
    assert "Tu es Pondus" in params["system"]
    assert "output_config" not in params and "temperature" not in params
    assert base_params(Settings(effort="low"), system="Autre.") == {
        "model": MODEL_DEV, "max_tokens": params["max_tokens"], "system": "Autre.", "output_config": {"effort": "low"}}


@pytest.mark.anyio
async def test_text_is_streamed_in_chunks(fake_model, client):
    fake_model.reply(text("Deux à trois minutes."))
    chunks = []
    reply = await Conversation(client, Settings()).send("Combien de repos ?", chunks.append)
    assert len(chunks) > 1 and "".join(chunks) == reply.text == "Deux à trois minutes."
    assert fake_model.requests[0]["stream"] is True
    assert reply.stop_reason == "end_turn" and (reply.input_tokens, reply.output_tokens) == (1000, 50)


@pytest.mark.anyio
async def test_your_code_keeps_the_history(fake_model, client):
    fake_model.reply(text("Retenu."))
    fake_model.reply(text("C'est 7."))
    conversation = Conversation(client, Settings())
    await conversation.send("Retiens le chiffre 7.", lambda _: None)
    await conversation.send("Quel chiffre ?", lambda _: None)
    second = fake_model.requests[1]["messages"]
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    assert second[1]["content"] == [{"type": "text", "text": "Retenu."}]  # des blocs, pas une simple chaîne
    assert "Tu es Pondus" in system_text(fake_model.requests[1])
    assert len(conversation.messages) == 4


@pytest.mark.anyio
async def test_structured_output_sends_the_schema_and_parses(fake_model, client):
    fake_model.reply(text('{"muscle": "chest", "series": 8}'))
    answer = await ask_structured(client, Settings(), "Quel muscle ?", Reponse)
    assert answer == Reponse(muscle="chest", series=8)
    output_format = fake_model.requests[0]["output_config"]["format"]
    assert output_format["type"] == "json_schema"
    assert set(output_format["schema"]["required"]) == {"muscle", "series"}
    assert "stream" not in fake_model.requests[0]


@pytest.mark.anyio
async def test_structured_output_is_checked_defensively(fake_model, client):
    fake_model.reply(text('{"muscle": "chest"'), stop_reason="max_tokens")  # JSON coupé par max_tokens
    fake_model.reply(text('{"muscle": "chest", "series": "beaucoup"}'))  # JSON valide, schéma faux
    for _ in range(2):
        with pytest.raises(StructuredError):
            await ask_structured(client, Settings(), "Quel muscle ?", Reponse)


def test_cli_api_chat(fake_model):
    fake_model.reply(text("Salut, prêt ?"))
    result = CliRunner().invoke(app, ["api", "chat"], input="Salut\nexit\n")
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "Salut, prêt ?" in result.output and "2 messages dans l'historique" in result.output
