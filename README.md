# Pondus

A half-day tutorial (in French, about 4 h) for building Pondus, a command-line training coach, directly with the Claude Messages API. It ends with a comparison with the Claude Agent SDK: what the SDK does for you, and when to choose which. Pondus works from your Hevy workout data. The tutorial is meant as practice for the *Claude Certified Developer – Foundations* exam, which focuses mostly on the Messages API.

The half-day version is a shorter path through a full two-day tutorial, which is also in this repository. It uses the exercises, tests and solutions of day 1, so keep both documents open.

> **Note:** This repository exists only to try out the Claude Agent SDK and the Messages API. It is a learning project and is not meant for production use.

The exercises cover only the technology. All coaching code (volume calculation, workout data, evaluation cases, the training programme) is provided.

## Contents

| Path | What it is |
| --- | --- |
| `docs/Tuto — Pondus, demi-journée — l'API Messages.md` | **Start here** (about 4 h): steps 0, 1, 2, 5 and 7, a summary of steps 3, 4, 6 and 8, and the comparison with the Agent SDK |
| `docs/Tuto — Pondus, jour 1 — l'API Messages.md` | Full version, day 1 (about 7 h 30): steps 0 to 8, with the Messages API (`anthropic` package) |
| `docs/Tuto — Pondus, jour 2 — le Claude Agent SDK.md` | Full version, day 2 (about 5 h 30): steps 9 to 15, with the Claude Agent SDK |
| `reference/` | The complete, tested reference project. It contains every solution, so only open it after doing the exercises. |

The two full-version documents have exercises with tests, comprehension questions, and appendices for solutions, provided code and answers. The half-day document points to the relevant sections of day 1.

## What the tutorial covers

The half-day version includes the exercises for the steps in bold. The other steps are only in the full version.

| Step | Concept | Deliverable |
| --- | --- | --- |
| **0** | Setup and test doubles | uv project, fake model, fake workout API |
| **1** | Requests, history kept by your code, streaming, structured output | `api/client.py`, `pondus api chat` |
| **2** | A hand-written tool loop, with parallel tool calls | `api/loop.py`, `pondus api bilan` |
| 3 | Evaluation: code-based grading, an LLM judge calibrated on human labels | `api/evaluation.py`, `pondus api eval` |
| 4 | Tool descriptions, strict tools, input examples | `api/tool_design.py`, `--v2` |
| **5** | Prompt caching, token counting, batches | `api/cost.py`, `pondus api lot` |
| 6 | Documents, citations, adaptive thinking | `api/grounding.py`, `pondus api programme` |
| **7** | Error handling: retries, rate limits, overload, errors in a stream | `api/resilience.py` |
| 8 | Workflows: routing, parallelisation, chaining | `api/workflows.py`, `pondus api question` |
| 9 | Agent SDK: agent loop and streaming | `agent.py`, `pondus ask` |
| 10 | Custom tools in an in-process MCP server | `tools.py`, `pondus bilan` |
| 11 | Permissions and hooks | `guards.py` |
| 12 | Subagents (guided reading) | `analyst.py` |
| 13 | Sessions: multi-turn, resume, fork | `coach.py`, `pondus chat`, `pondus sessions` |
| 14 | Structured output (guided reading) | `plan.py`, `pondus plan` |
| 15 | The same evaluation, run against both implementations | `pondus api comparer` |

## Running the reference project

Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```sh
cd reference
uv sync
uv run pytest -q
```

The default test suite makes no network calls and costs nothing. Your code drives the real SDKs (and, on day 2, the bundled Claude Code CLI). Only the model is replaced, by a local HTTP server that `ANTHROPIC_BASE_URL` points to.

The real commands need a `.env` file with `ANTHROPIC_API_KEY`, `ONUS_API_KEY` and `ONUS_API_URL` (the code never names Hevy directly):

```sh
uv run --env-file .env pondus api bilan
uv run --env-file .env pondus ask "How was my week?"
uv run --env-file .env pytest -m live   # two paid end-to-end tests, about 2 cents in total
```

Haiku 5.5 is used for development, and Sonnet 5.5 is used with `--quality`. The "Points non vérifiés" section of each full-version document lists what has not been checked against the real model yet.
