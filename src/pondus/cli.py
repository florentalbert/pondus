# src/pondus/cli.py
"""Pondus en ligne de commande (fourni). Chaque commande importe ses modules au
dernier moment : elle marche dès que les étapes qu'elle utilise sont faites."""
import json
import sys
import warnings
from datetime import date
from pathlib import Path
from typing import Annotated

import anyio
import typer
from rich.console import Console
from rich.table import Table

from pondus.config import MODEL_DEV, MODEL_QUALITY, Settings, require_api_key

# Voulu : les outils de lecture sont autorisés d'office, seul l'écriture passe par le callback.
warnings.filterwarnings("ignore", message="can_use_tool will not be invoked")

app = typer.Typer(help="Pondus, ton coach d'entraînement.", no_args_is_help=True)
console = Console()

Quality = Annotated[bool, typer.Option("--quality/--fast", help="Sonnet (qualité) ou Haiku (rapide, moins cher).")]
Effort = Annotated[str | None, typer.Option(help="Effort : low, medium, high…")]
Budget = Annotated[float, typer.Option(help="Budget maximal en dollars pour la commande.")]
Weeks = Annotated[int, typer.Option(min=1, max=12, help="Semaines à analyser.")]


def make_settings(quality: bool, effort: str | None = None, budget: float = 0.50) -> Settings:
    return Settings(model=MODEL_QUALITY if quality else MODEL_DEV, effort=effort, max_budget_usd=budget)


def write(chunk: str) -> None:
    sys.stdout.write(chunk)
    sys.stdout.flush()


def show_report(report) -> None:
    status = "[red]" + report.subtype + "[/red] · " if report.is_error else ""
    tools = f" · outils : {', '.join(report.tools_used)}" if report.tools_used else ""
    console.print(
        f"\n[dim]{status}{report.num_turns} tour(s) · {report.input_tokens} tokens en entrée "
        f"(+{report.cache_read_tokens} lus en cache) · {report.output_tokens} en sortie · "
        f"~{report.cost_usd:.4f} $ estimés{tools}[/dim]"
    )


@app.command()
def ask(question: str, quality: Quality = False, effort: Effort = None, budget: Budget = 0.10) -> None:
    """Une question, une réponse (étape 9)."""
    from claude_agent_sdk import ClaudeAgentOptions, query

    from pondus.agent import base_options, run_turn

    require_api_key()
    options = ClaudeAgentOptions(**base_options(make_settings(quality, effort, budget)))
    report = anyio.run(lambda: run_turn(query(prompt=question, options=options), write))
    show_report(report)


@app.command()
def bilan(weeks: Weeks = 4, quality: Quality = False, budget: Budget = 0.50) -> None:
    """Bilan des dernières semaines : le coach va chercher ses données avec ses outils (étape 10)."""
    from claude_agent_sdk import ClaudeAgentOptions, query

    from pondus.agent import base_options, run_turn
    from pondus.config import merge_options
    from pondus.onus_api import ApiClient
    from pondus.tools import tool_options

    require_api_key()

    async def main():
        api = ApiClient.from_env()
        try:
            options = ClaudeAgentOptions(**merge_options(base_options(make_settings(quality, budget=budget)), tool_options(api)))
            prompt = f"Fais le bilan de mes {weeks} dernières semaines, avec un tableau du volume par muscle."
            return await run_turn(query(prompt=prompt, options=options), write)
        finally:
            await api.aclose()

    show_report(anyio.run(main))


@app.command()
def chat(
    quality: Quality = False,
    budget: Budget = 1.0,
    resume: Annotated[str | None, typer.Option("--reprendre", help="ID de la session à reprendre.")] = None,
    fork: Annotated[bool, typer.Option("--bifurquer", help="Reprendre dans une nouvelle session (fork).")] = False,
) -> None:
    """Conversation avec le coach complet : outils, garde-fous, analyste, sessions (étapes 10 à 13)."""
    from pondus.analyst import agent_options
    from pondus.coach import Coach, session_options
    from pondus.config import merge_options
    from pondus.guards import guard_options
    from pondus.onus_api import ApiClient
    from pondus.tools import tool_options

    require_api_key()

    async def confirm(question: str) -> bool:
        return await anyio.to_thread.run_sync(lambda: typer.confirm(f"\n{question}", default=False))

    async def main():
        from pondus.agent import base_options

        api = ApiClient.from_env()
        options = merge_options(
            base_options(make_settings(quality, budget=budget)), tool_options(api), guard_options(confirm),
            agent_options(), session_options(resume, fork),
        )
        try:
            async with Coach(options) as coach:
                console.print("[dim]« exit » ou Ctrl+D pour quitter.[/dim]")
                while True:
                    try:
                        text = (await anyio.to_thread.run_sync(lambda: console.input("[bold cyan]toi ›[/bold cyan] "))).strip()
                    except (EOFError, KeyboardInterrupt):
                        break
                    if text.lower() in {"exit", "quit"}:
                        break
                    if text:
                        show_report(await coach.send(text, write))
                console.print(f"[dim]Session {coach.session_id} · total ~{coach.total_cost_usd:.4f} $ · "
                              f"reprendre : pondus chat --reprendre {coach.session_id}[/dim]")
        finally:
            await api.aclose()

    anyio.run(main)


@app.command()
def sessions() -> None:
    """Sessions enregistrées pour ce dossier (étape 13)."""
    from claude_agent_sdk import list_sessions

    table = Table("ID", "Modifiée", "Résumé")
    for info in list_sessions(directory=str(Path.cwd()))[:10]:
        table.add_row(info.session_id, str(info.last_modified), (info.summary or "")[:60])
    console.print(table)


@app.command()
def plan(
    weeks: Weeks = 4,
    contraintes: Annotated[str, typer.Option(help="Ex. « pas de salle jeudi ».")] = "",
    quality: Quality = False,
    budget: Budget = 0.50,
) -> None:
    """Plan de la semaine prochaine, en sortie structurée validée (étape 14)."""
    from pondus.onus_api import ApiClient
    from pondus.plan import PlanError, ask_plan

    require_api_key()

    async def main():
        api = ApiClient.from_env()
        try:
            return await ask_plan(make_settings(quality, budget=budget), api, weeks, contraintes)
        finally:
            await api.aclose()

    try:
        result, report = anyio.run(main)
    except PlanError as exc:
        console.print(f"[red]Plan inutilisable :[/red] {exc}")
        raise typer.Exit(code=1)
    table = Table("Jour", "Activité", "Focus", "Durée", "Exercices clés")
    for s in result.seances:
        table.add_row(s.jour, s.activite, s.focus, f"{s.duree_min} min", ", ".join(s.exercices_cles))
    console.print(f"[bold]{result.resume}[/bold]", table)
    for item in result.a_verifier:
        console.print(f"• À vérifier : {item}")
    path = Path("plans") / f"{date.today().isoformat()}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    console.print(f"[dim]Plan enregistré dans {path}[/dim]")
    show_report(report)


# --- Jour 1 : les mêmes services, avec l'API Messages ---------------------------------------------

api_app = typer.Typer(help="Jour 1 : le coach écrit directement avec l'API Messages.", no_args_is_help=True)
app.add_typer(api_app, name="api")

V2 = Annotated[bool, typer.Option("--v2", help="Outils réécrits de l'étape 4.")]


def run_api(work, with_onus: bool = True):
    """Lance `work(client, api)` avec un client Anthropic et un client Onus, fermés à la fin."""
    from pondus.api.client import make_client
    from pondus.onus_api import ApiClient

    require_api_key()

    async def main():
        client = make_client()
        api = ApiClient.from_env() if with_onus else None
        try:
            return await work(client, api)
        finally:
            if api:
                await api.aclose()
            await client.close()

    return anyio.run(main)


def show_usage(label: str, usage, model: str) -> None:
    """usage : n'importe quel objet avec input_tokens, output_tokens, cache_read_tokens, cache_write_tokens."""
    from types import SimpleNamespace

    api_usage = SimpleNamespace(input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                                cache_read_input_tokens=usage.cache_read_tokens,
                                cache_creation_input_tokens=usage.cache_write_tokens)
    try:
        from pondus.api.cost import cost_usd

        cost = f" · ~{cost_usd(api_usage, model):.4f} $"
    except (ModuleNotFoundError, NotImplementedError):
        cost = ""  # cost.py ne s'écrit qu'à l'étape 5 : d'ici là, pas de prix affiché
    console.print(f"\n[dim]{label} · {usage.input_tokens} tokens en entrée (+{usage.cache_read_tokens} lus, "
                  f"+{usage.cache_write_tokens} écrits en cache) · {usage.output_tokens} en sortie{cost}[/dim]")


def pick_tools(v2: bool):
    if v2:
        from pondus.api.tool_design import TOOLS_V2
        return TOOLS_V2
    from pondus.api.tools import TOOLS_V1
    return TOOLS_V1


@api_app.command("chat")
def api_chat(quality: Quality = False, effort: Effort = None) -> None:
    """Conversation en streaming ; c'est ton code qui garde l'historique (étape 1)."""
    from pondus.api.client import Conversation

    settings = make_settings(quality, effort)

    async def work(client, _):
        conversation = Conversation(client, settings)
        console.print("[dim]« exit » ou Ctrl+D pour quitter.[/dim]")
        while True:
            try:
                text = (await anyio.to_thread.run_sync(lambda: console.input("[bold cyan]toi ›[/bold cyan] "))).strip()
            except (EOFError, KeyboardInterrupt):
                break
            if text.lower() in {"exit", "quit"}:
                break
            if text:
                reply = await conversation.send(text, write)
                show_usage(f"{reply.stop_reason} · {len(conversation.messages)} messages dans l'historique",
                           reply, settings.model)

    run_api(work, with_onus=False)


@api_app.command("bilan")
def api_bilan(weeks: Weeks = 4, quality: Quality = False, v2: V2 = False,
              cache: Annotated[bool, typer.Option("--cache", help="Points de cache de l'étape 5.")] = False) -> None:
    """Bilan : ta boucle d'outils fait travailler le modèle et les outils (étapes 2, 4 et 5)."""
    from pondus.api.loop import run_agent
    from pondus.api.tools import ToolBox
    from pondus.config import coach_prompt

    settings = make_settings(quality)
    params = {"tools": pick_tools(v2), "system": coach_prompt()}
    if cache:
        from pondus.api.cost import with_cache
        params = with_cache(params)
    prompt = f"Fais le bilan de mes {weeks} dernières semaines, avec un tableau du volume par muscle."

    async def work(client, api):
        return await run_agent(client, settings, ToolBox(api), [{"role": "user", "content": prompt}],
                               on_tool=lambda name: console.print(f"[dim]→ {name}[/dim]"), **params)

    result = run_api(work)
    console.print(result.text)
    show_usage(f"{result.stop_reason} · {result.turns} appel(s) au modèle · outils : "
               f"{', '.join(result.tools_used) or 'aucun'}", result, settings.model)


@api_app.command("eval")
def api_eval(quality: Quality = False, v2: V2 = False,
             calibrer: Annotated[bool, typer.Option("--calibrer", help="Mesure d'abord l'accord du juge avec les notes humaines.")] = False) -> None:
    """Évalue le coach sur le jeu de référence (étapes 3 et 4). Payant."""
    from pondus.api.evaluation import calibrate, load_cases, load_labels, run_eval, summarize
    from pondus.api.tools import ToolBox

    settings = make_settings(quality)

    async def work(client, api):
        accord = await calibrate(client, MODEL_QUALITY, load_labels()) if calibrer else None
        return accord, await run_eval(client, settings, ToolBox(api), load_cases(), tools=pick_tools(v2))

    accord, results = run_api(work)
    if accord:
        console.print(f"Juge : accord {accord['accord']:.0%} sur {accord['n']} réponses notées · "
                      f"{accord['faux_positifs']} faux positif(s) · {accord['faux_negatifs']} faux négatif(s)")
    table = Table("Cas", "Outils", "Juge", "Outils appelés", "Tours", "Raison du juge")
    for r in results:
        table.add_row(r.case_id, "✓" if r.tools_ok else "✗", "✓" if r.judge_ok else "✗",
                      ", ".join(r.tools_used), str(r.turns), r.reason[:80])
    s = summarize(results)
    console.print(table, f"Outils {s['outils_ok']}/{s['cas']} · juge {s['juge_ok']}/{s['cas']} · "
                         f"les deux {s['tous_ok']}/{s['cas']} · {s['tours_moyens']:.1f} tours · "
                         f"{s['entree_moyenne']} tokens en entrée en moyenne")
    out = Path("evals") / f"{date.today().isoformat()}{'-v2' if v2 else ''}.jsonl"
    out.parent.mkdir(exist_ok=True)
    out.write_text("".join(json.dumps(r.__dict__, ensure_ascii=False) + "\n" for r in results),
                   encoding="utf-8")
    console.print(f"[dim]Résultats détaillés dans {out}[/dim]")


@api_app.command("lot")
def api_lot(quality: Quality = False, poll: Annotated[float, typer.Option(help="Secondes entre deux vérifications.")] = 30.0) -> None:
    """Envoie les questions du jeu de référence en un lot, à moitié prix (étape 5)."""
    from pondus.api.cost import collect, submit_batch
    from pondus.api.evaluation import load_cases

    questions = {case.id: case.question for case in load_cases()}

    async def work(client, _):
        batch_id = await submit_batch(client, make_settings(quality), questions)
        console.print(f"[dim]Lot {batch_id} envoyé, en attente des résultats…[/dim]")
        return await collect(client, batch_id, poll)

    answers = run_api(work, with_onus=False)
    for key in questions:
        console.print(f"[bold]{key}[/bold] {answers.get(key, '(absent)')[:200]}")


@api_app.command("programme")
def api_programme(question: str, quality: Quality = False, effort: Effort = None) -> None:
    """Répond à partir de ton programme, avec les passages cités (étape 6)."""
    from pondus.api.grounding import ask_document, programme

    async def work(client, _):
        return await ask_document(client, make_settings(quality, effort), question, programme())

    result = run_api(work, with_onus=False)
    if result.thinking:
        console.print(f"[dim]Réflexion : {result.thinking[:300]}[/dim]")
    console.print(result.answer if result.found else "Ton programme ne le dit pas.")
    for i, citation in enumerate(result.citations, 1):
        console.print(f"[dim][{i}] « {citation.cited_text.strip()} » (caractères {citation.start}–{citation.end})[/dim]")


@api_app.command("question")
def api_question(question: str, quality: Quality = False) -> None:
    """Le workflow : routage, puis agent, analyse parallèle ou refus poli (étape 8)."""
    from pondus.api.tools import ToolBox
    from pondus.api.workflows import answer

    async def work(client, api):
        return await answer(client, make_settings(quality), ToolBox(api), question)

    result = run_api(work)
    console.print(result.text)
    console.print(f"[dim]route : {result.route} · {result.model_calls} appel(s) au modèle[/dim]")


@api_app.command("comparer")
def api_comparer(quality: Quality = False, cas: Annotated[int, typer.Option(min=1, max=10, help="Nombre de cas.")] = 3) -> None:
    """Le même jeu de référence, sur le coach de l'API Messages et sur celui de l'Agent SDK (étape 15). Payant."""
    from pondus.api.compare import compare
    from pondus.api.evaluation import load_cases

    async def work(client, api):
        return await compare(client, make_settings(quality), api, load_cases()[:cas])

    rows = run_api(work)
    table = Table("Implémentation", "Cas", "Outils", "Juge", "Tours", "Entrée", "Sortie", "Durée s")
    for r in rows:
        table.add_row(r.implementation, r.case_id, "✓" if r.tools_ok else "✗", "✓" if r.judge_ok else "✗",
                      str(r.turns), str(r.input_tokens), str(r.output_tokens), f"{r.duration_s:.1f}")
    console.print(table)
