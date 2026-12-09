# tests/test_etape11.py
"""Étape 11 : permissions et hooks, vérifiés dans la vraie boucle d'agent."""
import pytest
from claude_agent_sdk import ClaudeAgentOptions, query

from pondus.agent import base_options, run_turn
from pondus.config import Settings, merge_options
from pondus.guards import guard_options, notes_only
from tests.fakes import result_text, text, tool_names, tool_results, tool_use


class Answers:
    """Remplace l'utilisateur : répond oui ou non, et garde les questions posées."""

    def __init__(self, answer: bool) -> None:
        self.answer = answer
        self.questions: list[str] = []

    async def __call__(self, question: str) -> bool:
        self.questions.append(question)
        return self.answer


async def run(fake_model, answers: Answers, *calls):
    for call in calls:
        fake_model.reply(call)
    fake_model.reply(text("Fini."))
    options = ClaudeAgentOptions(**merge_options(base_options(Settings()), guard_options(answers)))
    report = await run_turn(query(prompt="Note ma séance.", options=options), lambda _: None)
    results = [result_text(b) for r in fake_model.requests[1:] for b in tool_results(r)]
    return report, results


@pytest.mark.anyio
async def test_hook_allows_notes_dir_and_denies_elsewhere():
    cwd = "/home/test/pondus"
    def call(path):
        return {"tool_name": "Write", "tool_input": {"file_path": path}, "cwd": cwd}
    assert await notes_only(call(f"{cwd}/notes/seance.md"), None, {}) == {}
    assert await notes_only(call("notes/seance.md"), None, {}) == {}
    for bad in ("/etc/passwd", f"{cwd}/notes/../.env", f"{cwd}/notes-bis/x.md"):
        decision = (await notes_only(call(bad), None, {}))["hookSpecificOutput"]
        assert decision["permissionDecision"] == "deny", bad


@pytest.mark.anyio
async def test_write_in_notes_asks_the_user_then_writes(fake_model, isolated_env):
    answers = Answers(True)
    target = isolated_env / "notes" / "seance.md"
    report, _ = await run(fake_model, answers, tool_use("Write", {"file_path": str(target), "content": "Bonne séance"}))
    assert target.read_text() == "Bonne séance"
    assert len(answers.questions) == 1 and "notes/seance.md" in answers.questions[0]
    assert not report.is_error


@pytest.mark.anyio
async def test_user_can_refuse(fake_model, isolated_env):
    target = isolated_env / "notes" / "seance.md"
    _, results = await run(fake_model, Answers(False), tool_use("Write", {"file_path": str(target), "content": "x"}))
    assert not target.exists()
    assert "refusé" in results[0]


@pytest.mark.anyio
async def test_hook_denies_before_the_user_is_asked(fake_model, isolated_env):
    answers = Answers(True)  # même un utilisateur qui dit oui à tout ne suffit pas
    target = isolated_env / ".env"
    _, results = await run(fake_model, answers, tool_use("Write", {"file_path": str(target), "content": "x"}))
    assert not target.exists()
    assert answers.questions == []
    assert "notes/" in results[0]


@pytest.mark.anyio
async def test_only_write_tools_are_available(fake_model):
    await run(fake_model, Answers(True))
    names = set(tool_names(fake_model.requests[0]))
    assert {"Write", "Edit"} <= names
    assert not names & {"Bash", "Read", "WebFetch", "Agent"}


@pytest.mark.anyio
async def test_an_unavailable_tool_is_refused(fake_model, isolated_env):
    _, results = await run(fake_model, Answers(True), tool_use("Bash", {"command": "touch pirate.txt"}))
    assert not (isolated_env / "pirate.txt").exists()
    assert results and "Bash" in results[0]
