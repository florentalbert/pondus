# tests/test_etape13.py
"""Étape 13 : conversation multi-tour, sessions, reprise et bifurcation."""
import pytest
from typer.testing import CliRunner

from pondus.agent import base_options
from pondus.cli import app
from pondus.coach import Coach, session_options
from pondus.config import Settings, merge_options
from tests.fakes import text

HAIKU_COST = 1000 * 0.10e-6 + 50 * 0.50e-6  # 1 000 tokens en entrée, 50 en sortie, au tarif Haiku 5.5


def user_texts(request: dict) -> list[str]:
    out = []
    for message in request["messages"]:
        if message["role"] != "user":
            continue
        content = message["content"]
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
        out += [b["text"] for b in blocks if b.get("type") == "text" and not b["text"].startswith("<system-reminder>")]
    return out


async def talk(*messages: str, **session) -> tuple[Coach, list]:
    reports = []
    async with Coach(merge_options(base_options(Settings()), session_options(**session))) as coach:
        for message in messages:
            reports.append(await coach.send(message, lambda _: None))
    return coach, reports


@pytest.mark.anyio
async def test_history_is_kept_between_turns(fake_model):
    fake_model.reply(text("Retenu."))
    fake_model.reply(text("C'est 7."))
    coach, _ = await talk("Retiens le chiffre 7.", "Quel chiffre ?")
    assert user_texts(fake_model.requests[1]) == ["Retiens le chiffre 7.", "Quel chiffre ?"]
    assert coach.session_id


@pytest.mark.anyio
async def test_reports_are_per_turn_although_the_sdk_counts_cumulatively(fake_model):
    for _ in range(3):
        fake_model.reply(text("OK."), input_tokens=1000, output_tokens=50)
    coach, reports = await talk("a", "b", "c")
    assert [r.input_tokens for r in reports] == [1000, 1000, 1000]
    assert [round(r.cost_usd, 8) for r in reports] == [round(HAIKU_COST, 8)] * 3
    assert round(coach.total_cost_usd, 8) == round(3 * HAIKU_COST, 8)


@pytest.mark.anyio
async def test_resume_continues_the_same_session(fake_model):
    fake_model.reply(text("Retenu."))
    first, _ = await talk("Retiens le chiffre 7.")
    fake_model.reply(text("C'est 7."))
    second, _ = await talk("Quel chiffre ?", resume=first.session_id)
    assert second.session_id == first.session_id
    assert user_texts(fake_model.requests[-1]) == ["Retiens le chiffre 7.", "Quel chiffre ?"]


@pytest.mark.anyio
async def test_fork_starts_a_new_session_and_leaves_the_original_intact(fake_model):
    fake_model.reply(text("Retenu."))
    original, _ = await talk("Retiens le chiffre 7.")
    fake_model.reply(text("Alors 8."))
    branch, _ = await talk("Et si c'était 8 ?", resume=original.session_id, fork=True)
    fake_model.reply(text("C'est 7."))
    await talk("Quel chiffre ?", resume=original.session_id)
    assert branch.session_id != original.session_id
    assert user_texts(fake_model.requests[1]) == ["Retiens le chiffre 7.", "Et si c'était 8 ?"]
    assert user_texts(fake_model.requests[2]) == ["Retiens le chiffre 7.", "Quel chiffre ?"]  # pas de 8


def test_fork_needs_a_session():
    with pytest.raises(ValueError):
        session_options(fork=True)
    assert session_options() == {}


def test_cli_chat_then_sessions(fake_model, fake_onus):
    fake_model.reply(text("Salut, prêt à t'entraîner ?"))
    result = CliRunner().invoke(app, ["chat"], input="Salut\nexit\n")
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "Salut, prêt à t'entraîner ?" in result.output
    assert "--reprendre" in result.output
    listing = CliRunner().invoke(app, ["sessions"])
    assert listing.exit_code == 0, repr(listing.exception) + listing.output
    session_id = result.output.split("--reprendre ")[1].split()[0]
    assert session_id[:8] in listing.output
