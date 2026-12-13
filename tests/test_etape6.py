# tests/test_etape6.py
"""Étape 6 : réponse appuyée sur un document, citations, « non trouvé », effort et réflexion."""
import pytest
from typer.testing import CliRunner

from pondus.api.grounding import NOT_FOUND, ask_document, document_block, programme
from pondus.cli import app
from pondus.config import Settings
from tests.fakes import cited, text, thinking

DOC = "Pas de salle le jeudi. Cibles : dos 12 séries."


def test_document_block():
    block = document_block(DOC, "Programme")
    assert block["source"] == {"type": "text", "media_type": "text/plain", "data": DOC}
    assert block["citations"] == {"enabled": True} and block["title"] == "Programme"


@pytest.mark.anyio
async def test_answer_comes_with_its_citations(fake_model, client):
    fake_model.reply(thinking("Le document parle du jeudi."), text("Non : "),
                     cited("tu n'as pas accès à la salle le jeudi.", "Pas de salle le jeudi.", 0, 22), text("."))
    result = await ask_document(client, Settings(effort="low"), "Je peux aller à la salle jeudi ?", DOC)
    assert result.found and result.answer == "Non : tu n'as pas accès à la salle le jeudi.."
    assert [(c.cited_text, c.start, c.end) for c in result.citations] == [("Pas de salle le jeudi.", 0, 22)]
    assert DOC[0:22] == "Pas de salle le jeudi."  # les indices pointent dans le document
    assert result.thinking == "Le document parle du jeudi."
    request = fake_model.requests[0]
    content = request["messages"][0]["content"]
    assert [b["type"] for b in content] == ["document", "text"]  # le document AVANT la question
    assert request["thinking"] == {"type": "adaptive", "display": "summarized"}
    assert request["output_config"] == {"effort": "low"} and NOT_FOUND in request["system"]


@pytest.mark.anyio
async def test_not_found(fake_model, client):
    fake_model.reply(text(NOT_FOUND))
    result = await ask_document(client, Settings(), "Quel est mon record au soulevé de terre ?", DOC)
    assert not result.found and result.citations == []


def test_cli_api_programme(fake_model):
    fake_model.reply(cited("Douze séries par semaine.", "haut du dos 12", 10, 24))
    result = CliRunner().invoke(app, ["api", "programme", "Ma cible pour le dos ?"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "Douze séries" in result.output and "« haut du dos 12 »" in result.output
    assert "haut du dos 12" in programme()
