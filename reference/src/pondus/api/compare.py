# src/pondus/api/compare.py
"""Étape 15 (fourni) : la même évaluation, lancée sur le coach du jour 1 (API Messages) et sur celui du jour 2 (Agent SDK)."""
import time
from dataclasses import dataclass

from anthropic import AsyncAnthropic
from claude_agent_sdk import ClaudeAgentOptions, query

from pondus.agent import base_options, run_turn
from pondus.api.evaluation import Case, grade_tools, judge
from pondus.api.loop import run_agent
from pondus.api.tools import TOOLS_V1, ToolBox
from pondus.config import MODEL_QUALITY, Settings, merge_options
from pondus.onus_api import ApiClient
from pondus.tools import tool_options


@dataclass
class Row:
    implementation: str
    case_id: str
    tools_ok: bool
    judge_ok: bool
    turns: int
    input_tokens: int
    output_tokens: int
    duration_s: float


def _short(name: str) -> str:
    """mcp__onus__volume_hebdo → volume_hebdo : les deux implémentations se notent pareil."""
    return name.rsplit("__", 1)[-1]


async def compare(client: AsyncAnthropic, settings: Settings, api: ApiClient, cases: list[Case],
                  judge_model: str = MODEL_QUALITY) -> list[Row]:
    rows = []
    for case in cases:
        start = time.perf_counter()
        options = ClaudeAgentOptions(**merge_options(base_options(settings), tool_options(api)))
        sdk = await run_turn(query(prompt=case.question, options=options), lambda _: None)
        sdk_s = time.perf_counter() - start
        start = time.perf_counter()
        own = await run_agent(client, settings, ToolBox(api), [{"role": "user", "content": case.question}],
                              tools=TOOLS_V1)  # mêmes outils des deux côtés : on compare les boucles
        own_s = time.perf_counter() - start
        for name, text, tools, turns, tokens_in, tokens_out, seconds in (
            ("agent-sdk", sdk.text, [_short(t) for t in sdk.tools_used], sdk.num_turns,
             sdk.input_tokens, sdk.output_tokens, sdk_s),
            ("api", own.text, own.tools_used, own.turns, own.input_tokens, own.output_tokens, own_s),
        ):
            verdict = await judge(client, judge_model, case.question, case.criteres, text)
            rows.append(Row(name, case.id, grade_tools(case, tools), verdict.correct, turns, tokens_in, tokens_out,
                            round(seconds, 2)))
    return rows
