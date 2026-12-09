# Tuto — Pondus, jour 2 : le Claude Agent SDK

Dec 9, 2026 · @Florent A.

## Objectif et périmètre

Au [jour 1](<Tuto — Pondus, jour 1 — l'API Messages.md>), tu as écrit le coach avec l'API Messages : l'historique, la boucle d'outils, le cache, les erreurs, tout passait par ton code. Aujourd'hui, tu reconstruis le même coach avec le **Claude Agent SDK** : le SDK Python d'Anthropic qui fait tourner la boucle d'agent de Claude Code dans ton propre programme. Tu vas voir ce qu'il fait à ta place, et ce qu'il ajoute : un serveur MCP intégré, des permissions et des hooks, des sous-agents, des sessions qu'on reprend.

C'est le **jour 2 d'un parcours de deux jours** qui prépare la certification *Claude Certified Developer – Foundations* (CCDV-F). L'examen porte surtout sur l'API Messages et ses concepts : ce jour est donc **plus court** (environ 5 h 30). Deux étapes sont des **lectures guidées** : le code est fourni, tu le lis, tu fais passer les tests et tu réponds aux questions.

À ne pas confondre :

| Paquet | Ce que c'est | Dans ce tuto |
| --- | --- | --- |
| `anthropic` (`import anthropic`) | Le SDK client de l'API Messages. Une requête, une réponse ; la boucle, c'est à toi de l'écrire. | Le jour 1 |
| `claude-agent-sdk` (`import claude_agent_sdk`) | Le Claude Agent SDK. Il pilote le CLI Claude Code, fourni dans le paquet. La boucle d'agent, les outils, les permissions, les hooks et les sessions sont gérés pour toi. | Ce jour |
| « Claude Code SDK » (`claude-code-sdk`) | L'ancien nom du Claude Agent SDK | À ne plus utiliser (voir « Ce qui a changé ») |

Notions pratiquées. La dernière colonne renvoie aux domaines du guide d'examen CCDV-F (v1.1) : 1 Agents et workflows, 2 Applications et intégration, 3 Claude Code, 4 Évaluation, tests et débogage, 5 Choix du modèle et optimisation, 6 Prompt et contexte, 7 Sécurité, 8 Outils et MCP.

| Étape | Notion | Commande ou module | Forme | Domaines |
| --- | --- | --- | --- | --- |
| 9 | Boucle d'agent, types de messages, streaming, system prompt et réglages | `pondus ask` | Exercice | 1, 5 |
| 10 | Outils personnalisés dans un serveur MCP intégré au SDK | `pondus bilan` | Exercice | 8 |
| 11 | Permissions (`tools`, `allowed_tools`, `can_use_tool`) et hooks | `guards.py` | Exercice | 1, 7 |
| 12 | Sous-agents | `analyst.py` | Lecture guidée | 1, 6 |
| 13 | Sessions : multi-tour, reprise, fork | `pondus chat`, `pondus sessions` | Exercice | 6 |
| 14 | Sortie structurée | `pondus plan` | Lecture guidée | 6 |
| 15 | Les deux coachs côte à côte, leviers de coût, choix de l'outil | `pondus api comparer` | Mesure | 1, 2, 5 |

**Nommage.** Comme dans Onus, le code ne mentionne jamais Hevy : le client s'appelle `onus_api`, les variables d'environnement `ONUS_API_KEY` et `ONUS_API_URL`. Le tuto, lui, parle de Hevy quand il décrit l'API.

### Comment travailler avec ce tuto

Les règles du jour 1 s'appliquent :

- **Le code d'infrastructure et le code métier sont fournis** : ils sont tous en place depuis l'étape 0 du jour 1.
- **Le code qui applique les notions du SDK est à écrire toi-même**, sauf aux étapes 12 et 14 (lecture guidée). Chaque exercice donne le squelette : signatures, docstrings (la consigne), indices et tests. Les fonctions à écrire contiennent `raise NotImplementedError  # Exercice`. Les solutions sont dans l'**Annexe A**.
- **Les tests exercent l'application comme elle sera réellement utilisée.** Ton code appelle le vrai SDK, qui lance le vrai CLI Claude Code, qui fait tourner la vraie boucle d'agent avec ses permissions, ses hooks, ses serveurs MCP et ses sessions. Seul le modèle est simulé, par le faux modèle du jour 1.
- **Un seul test est payant**, marqué `live` et exclu par défaut (étape 15).
- **Chaque étape finit par des questions de compréhension**, avec les réponses dans l'**Annexe C**. Chaque réponse qui décrit un comportement du SDK a été vérifiée par une expérience, citée dans la réponse.

### Prérequis

- [ ] Le jour 1 terminé : `uv run pytest -q tests/test_infra.py tests/test_etape[1-8].py` passe
- [ ] Node.js n'est **pas** nécessaire : le paquet `claude-agent-sdk` contient déjà le CLI Claude Code

## Planning de la journée

La journée fait environ 5 h 30 de travail effectif.

| Créneau | Étape | Livrable | Point de contrôle |
| --- | --- | --- | --- |
| 10:00 – 10:15 | Mise en place | Le CLI qui tourne contre le faux modèle | `test_infra.py` : inchangé |
| 10:15 – 11:15 | 9. Boucle d'agent | `agent.py`, `pondus ask` | `test_etape9.py` : 7 tests OK |
| 11:15 – 12:30 | 10. Outils MCP | `tools.py`, `pondus bilan` | `test_etape10.py` : 7 tests OK |
| 12:30 – 13:30 | Pause |  |  |
| 13:30 – 14:30 | 11. Permissions et hooks | `guards.py` | `test_etape11.py` : 6 tests OK |
| 14:30 – 14:50 | 12. Sous-agents (lecture guidée) | `analyst.py` | `test_etape12.py` : 6 tests OK |
| 14:50 – 15:35 | 13. Sessions | `coach.py`, `pondus chat` | `test_etape13.py` : 6 tests OK |
| 15:35 – 15:55 | 14. Sortie structurée (lecture guidée) | `plan.py`, `pondus plan` | `test_etape14.py` : 4 tests OK |
| 15:55 – 16:30 | 15. Les deux coachs côte à côte | tableau rempli | `test_etape15.py` : 1 test OK, puis le test `live` |

## Ce qui a changé

### Claude Code SDK → Claude Agent SDK

Si tu trouves des exemples en ligne, vérifie leur date. D'après le [guide de migration](https://code.claude.com/docs/en/agent-sdk/migration-guide.md) et le [CHANGELOG](https://github.com/anthropics/claude-agent-sdk-python/blob/main/CHANGELOG.md) :

| Ancien | Actuel |
| --- | --- |
| Paquet `claude-code-sdk`, `import claude_code_sdk` | Paquet `claude-agent-sdk`, `import claude_agent_sdk` |
| `ClaudeCodeOptions` | `ClaudeAgentOptions` |
| Le system prompt de Claude Code par défaut | Un prompt minimal par défaut. Vérifié dans les requêtes : « You are a Claude agent, built on Anthropic's Claude Agent SDK. ». Ton `system_prompt` le remplace (le SDK passe `--system-prompt`) ; le CLI garde cette ligne d'identité devant (observé). Le prompt complet de Claude Code s'obtient avec `{"type": "preset", "preset": "claude_code"}`. |
| Outil `Task` pour lancer un sous-agent | Il s'appelle `Agent` dans les `tool_use`. La liste du message `init` l'appelle encore `Task` (vérifié). |

Un piège reste d'actualité : **sans `setting_sources`, le SDK charge les réglages utilisateur, projet et locaux, comme le CLI**. Tes hooks, tes permissions et tes serveurs MCP personnels s'appliqueraient alors à Pondus. Le tuto passe toujours `setting_sources=[]`.

### Ce que tu as écrit hier, et ce que le SDK fera aujourd'hui

| Mécanisme | Jour 1 (API Messages) | Jour 2 (Agent SDK) |
| --- | --- | --- |
| Historique | `Conversation.messages`, renvoyé à chaque requête (étape 1) | Session enregistrée par le CLI, reprise par son ID (étape 13) |
| Boucle d'outils | `run_agent`, `run_tools` (étape 2) | Fournie (étape 9) |
| Outils | Définitions JSON + `ToolBox` (étapes 2 et 4) | Serveur MCP intégré, `@tool` (étape 10) |
| Streaming | `client.messages.stream()`, `text_stream` (étape 1) | `include_partial_messages=True` et `StreamEvent` (étape 9) |
| Permissions | Ton code n'exécute que ce qu'il connaît (étape 2) | `tools`, `allowed_tools`, `can_use_tool`, hooks (étape 11) |
| Délégation | Workflow écrit par ton code (étape 8) | Sous-agents choisis par le modèle (étape 12) |
| Sortie structurée | `messages.parse()`, `output_config.format` (étape 1) | `output_format`, outil `StructuredOutput` (étape 14) |
| Cache | `with_cache` (étape 5) | Points placés par le CLI |
| Coût | `cost_usd` à partir de `usage` (étape 5) | `ResultMessage.total_cost_usd`, avec des pièges de cumul (étape 13) |
| Erreurs | `robust_ask`, `robust_stream` (étape 7) | Gérées par le CLI |

Les modèles et leurs prix sont ceux du jour 1 : Haiku 5.5 pour le développement, Sonnet 5.5 avec `--quality`. Le CLI calcule ses estimations de coût avec les mêmes prix : 1 000 tokens en entrée et 50 en sortie lui donnent 0,000125 $ avec Haiku, ce qui correspond à la page des tarifs.

## Mise en place (15 min)

Rien à installer : `claude-agent-sdk` est dans les dépendances depuis l'étape 0 du jour 1, avec le CLI Claude Code qu'il embarque. Le premier test de `test_infra.py` le fait déjà tourner.

### Comment les tests simulent le modèle, côté SDK

```text
pytest
  └─ ton code : query(...) ou ClaudeSDKClient(...)
       │  stdin/stdout, messages JSON
       ▼
     CLI Claude Code, fourni dans le paquet claude-agent-sdk
     (vraie boucle d'agent : outils, permissions, hooks, MCP, sessions, sous-agents)
       │  HTTP POST /v1/messages, en streaming (SSE)
       ▼
     FakeModel (tests/fakes.py)          ← en production : api.anthropic.com
```

Le CLI envoie ses requêtes à `ANTHROPIC_BASE_URL`, une variable [documentée](https://code.claude.com/docs/en/env-vars) pour passer par un proxy ou une passerelle : la fixture `fake_model` la fait pointer vers le faux modèle, comme au jour 1. Deux différences avec le jour 1 :

- **Les outils sont préfixés** par le nom du serveur MCP : un scénario scripte `tool_use("mcp__onus__volume_hebdo", ...)`, pas `tool_use("volume_hebdo", ...)`.
- **Le CLI ajoute ses propres messages et outils** aux requêtes : son system prompt, ses outils intégrés si tu ne les retires pas, parfois une requête de titre de session. Les assistants de `tests/fakes.py` (`tool_names`, `tool_results`) en tiennent compte.

La fixture `isolated_env`, qui s'applique à tous les tests, définit `CLAUDE_CONFIG_DIR`, la [variable documentée](https://code.claude.com/docs/en/env-vars) qui déplace le répertoire de configuration de Claude Code, sessions comprises. Sans elle, les tests écriraient leurs sessions dans ton `~/.claude`.

### Clé API pour le SDK

D'après le [quickstart du SDK](https://code.claude.com/docs/en/agent-sdk/quickstart.md), le SDK lit `ANTHROPIC_API_KEY` dans l'environnement du processus : « it doesn't load `.env` files automatically ». Chaque commande réelle se lance donc avec `uv run --env-file .env ...`, comme au jour 1. Bedrock, Vertex et Foundry passent par d'autres variables (`CLAUDE_CODE_USE_BEDROCK=1`, etc.) : hors du périmètre de ce tuto.

Pour une application construite sur le SDK, la documentation est explicite : « Unless previously approved, Anthropic does not allow third party developers to offer claude.ai login or rate limits for their products, including agents built on the Claude Agent SDK. Use the API key authentication methods described in this document instead. » Pondus utilise donc une clé API, et `require_api_key()` (dans `config.py`) refuse de démarrer sans elle. Le CLI ne cherche jamais d'autres identifiants à sa place.

### Questions de compréhension

1. Pourquoi simuler le modèle par un serveur HTTP plutôt que par un objet Python qui remplacerait `query()` ?
2. Que se passerait-il si un test oubliait de définir `CLAUDE_CONFIG_DIR` ?

## Étape 9 — La boucle d'agent et ses messages (1 h)

Tu envoies une question et tu lis tout ce que la boucle d'agent renvoie, pas seulement le texte.

### Ce que fait `query()`

`query(prompt=..., options=ClaudeAgentOptions(...))` lance le CLI, lui envoie le prompt et renvoie un **itérateur asynchrone de messages**. Le CLI enchaîne les tours : appel au modèle, exécution des outils demandés, nouvel appel. Il s'arrête quand le modèle répond sans demander d'outil, ou quand une limite est atteinte. Les messages reçus, dans l'ordre observé dans les tests :

| Message | Quand | Ce qu'il contient |
| --- | --- | --- |
| `SystemMessage` (`subtype="init"`) | Au démarrage | `data["tools"]`, `data["mcp_servers"]`, `data["model"]`, `session_id` |
| `StreamEvent` | Pendant la génération, si `include_partial_messages=True` | `event` : un événement brut de l'API (`content_block_delta`…) |
| `AssistantMessage` | À la fin de chaque réponse du modèle | `content` : `TextBlock`, `ToolUseBlock`, `ThinkingBlock` |
| `UserMessage` | Après l'exécution d'un outil | `content` : `ToolResultBlock` |
| `ResultMessage` | À la fin | `subtype`, `is_error`, `num_turns`, `total_cost_usd`, `usage`, `model_usage`, `session_id`, `result`, `structured_output` |

Trois comportements, vérifiés par les tests de cette étape :

- **Le streaming double l'information.** Avec `include_partial_messages=True`, le texte arrive en `StreamEvent` (un delta `text_delta` par morceau), *puis* une seconde fois en entier dans l'`AssistantMessage`. Si tu affiches les deux, le texte apparaît deux fois.
- **Une limite atteinte donne d'abord un `ResultMessage`, puis une exception.** Avec `max_turns` ou `max_budget_usd`, `query()` produit un `ResultMessage` en erreur (`subtype="error_max_turns"` ou `"error_max_budget_usd"`), *puis* lève `ResultError`. La [doc des sorties structurées](https://code.claude.com/docs/en/agent-sdk/structured-outputs.md) le note aussi : « A single-shot `query()` raises after yielding an error result ».
- **`total_cost_usd` est une estimation.** La [doc du suivi des coûts](https://code.claude.com/docs/en/agent-sdk/cost-tracking.md) le précise : « client-side estimates, not authoritative billing data ». La facture fait foi dans la Console.

### Les réglages de base

| Option | Valeur dans Pondus | Pourquoi |
| --- | --- | --- |
| `system_prompt` | le contenu de `coach.md` | Ajouté après le prompt minimal du SDK (vérifié dans les requêtes) |
| `tools` | `[]` | Par défaut, le modèle reçoit les outils de Claude Code : `Agent`, `Bash`, `Edit`, `Read`, `Write`… (liste observée). Un coach n'a pas besoin d'un shell. |
| `setting_sources` | `[]` | Ne lit ni `~/.claude` ni `.claude/` : Pondus se comporte pareil sur toutes les machines |
| `model` | `claude-haiku-5-5` par défaut | `--quality` passe à Sonnet |
| `max_turns`, `max_budget_usd` | 10 tours, 0,50 $ (0,10 $ pour `ask`) | Bornes dures : un agent qui boucle s'arrête |
| `effort` | non envoyé par défaut | Le CLI envoie alors `output_config.effort = "medium"` (observé). `--effort low` réduit la réflexion. |
| `include_partial_messages` | `True` | Le texte s'affiche au fil de l'eau |
| `env` | `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` | Sans elle, le CLI envoie une requête de plus par session pour lui trouver un titre, et cette requête est facturée (voir ci-dessous) |

Le CLI fait des requêtes que tu ne vois pas. Dès que le premier prompt dépasse quelques mots, il demande au modèle un titre pour la session : la requête contient « You are naming a coding session… ». Dans les tests, cette requête apparaissait dans `model_usage` et `total_cost_usd`. `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` la supprime (vérifié par `test_no_extra_request_to_name_the_session`). La [doc des variables](https://code.claude.com/docs/en/env-vars) décrit cette variable (télémétrie, mises à jour…) sans citer le titre : c'est un comportement observé, pas un contrat.

### Exercice 9 — agent.py

Écris `base_options` et `run_turn`. `TurnReport` est fourni.

```python
# src/pondus/agent.py
"""Étape 9 : options de base et lecture du flux de messages de la boucle d'agent."""
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import AssistantMessage, ResultError, ResultMessage, ToolUseBlock
from claude_agent_sdk.types import StreamEvent

from pondus.config import Settings, coach_prompt


@dataclass
class TurnReport:
    """Ce qu'un tour d'agent a produit et coûté."""

    text: str = ""
    tools_used: list[str] = field(default_factory=list)
    session_id: str | None = None
    subtype: str = ""
    is_error: bool = False
    num_turns: int = 0
    cost_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    structured_output: Any = None


def base_options(settings: Settings) -> dict[str, Any]:
    """Options communes à toutes les commandes : le coach, isolé et borné.

    - le system prompt du coach (coach_prompt()), qui s'ajoute au prompt minimal du SDK ;
    - aucun outil intégré (bash, fichiers…) : chaque étape ajoutera ceux qu'il lui faut ;
    - aucun réglage lu sur le disque (~/.claude, .claude/ du projet) ;
    - les bornes de settings : modèle, nombre de tours, budget, effort s'il est fixé ;
    - le streaming des morceaux de texte ;
    - CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 dans l'environnement du CLI : sans
      lui, le CLI fait une requête de plus par session pour lui donner un titre.
    """
    raise NotImplementedError  # Exercice


async def run_turn(messages: AsyncIterator[Any], on_text: Callable[[str], None]) -> TurnReport:
    """Consomme les messages d'un tour d'agent et en fait un rapport.

    - chaque morceau de texte streamé (StreamEvent, delta "text_delta") est passé à
      on_text et ajouté à report.text ;
    - chaque appel d'outil (ToolUseBlock dans un AssistantMessage) ajoute son nom à
      report.tools_used ;
    - le ResultMessage remplit le reste : session, sous-type, erreur, tours, coût,
      tokens (somme de model_usage sur tous les modèles), sortie structurée ;
    - si aucun texte n'a été streamé, report.text prend ResultMessage.result.

    Un ResultError levé APRÈS le ResultMessage (budget ou tours dépassés) ne doit pas
    remonter : le rapport le signale déjà. Sans ResultMessage, il remonte.
    """
    raise NotImplementedError  # Exercice
```

Indices :

- `base_options` renvoie un simple `dict` : `ClaudeAgentOptions(**base_options(settings))` le transforme en options. N'ajoute `"effort"` que si `settings.effort` est défini : un test le vérifie.
- `StreamEvent` s'importe depuis `claude_agent_sdk.types`. `message.event` est un `dict` : teste `event.get("type") == "content_block_delta"`, puis `event["delta"].get("type") == "text_delta"`.
- Pour les tokens, additionne les valeurs de `message.model_usage` (un dict par modèle, avec les clés `inputTokens`, `outputTokens`, `cacheReadInputTokens`). `message.usage` ne compte pas les sous-agents : à l'étape 12, ce choix comptera.
- `total_cost_usd` peut valoir `None` : `message.total_cost_usd or 0.0`.
- Enveloppe la boucle `async for` dans un `try/except ResultError`.

```python
# tests/test_etape9.py
"""Étape 9 : boucle d'agent, streaming des messages, options de base."""
import pytest
from claude_agent_sdk import ClaudeAgentOptions, query
from typer.testing import CliRunner

from pondus.agent import TurnReport, base_options, run_turn
from pondus.cli import app
from pondus.config import MODEL_DEV, Settings
from tests.fakes import system_text, text, tool_names, tool_use


async def ask(prompt: str, settings: Settings = Settings()) -> tuple[TurnReport, list[str]]:
    chunks: list[str] = []
    report = await run_turn(query(prompt=prompt, options=ClaudeAgentOptions(**base_options(settings))), chunks.append)
    return report, chunks


@pytest.mark.anyio
async def test_text_is_streamed_in_chunks(fake_model):
    fake_model.reply(text("Repos de deux à trois minutes."))
    report, chunks = await ask("Combien de repos ?")
    assert len(chunks) > 1, "le texte doit arriver en plusieurs morceaux (include_partial_messages)"
    assert "".join(chunks) == report.text == "Repos de deux à trois minutes."


@pytest.mark.anyio
async def test_report_has_session_cost_and_tokens(fake_model):
    fake_model.reply(text("OK."), input_tokens=1000, output_tokens=50)
    report, _ = await ask("Salut")
    assert report.session_id and report.subtype == "success" and not report.is_error
    assert report.num_turns == 1
    assert (report.input_tokens, report.output_tokens) == (1000, 50)
    assert report.cost_usd > 0  # estimation calculée par le CLI à partir de sa table de prix


@pytest.mark.anyio
async def test_options_send_the_coach_prompt_and_no_builtin_tool(fake_model):
    fake_model.reply(text("OK."))
    await ask("Salut")
    request = fake_model.requests[0]
    assert "Tu es Pondus" in system_text(request)
    assert tool_names(request) == []
    assert request["model"] == MODEL_DEV


@pytest.mark.anyio
async def test_no_extra_request_to_name_the_session(fake_model, monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC")  # seul base_options doit suffire
    fake_model.reply(text("OK."))
    await ask("Combien de repos entre deux séries lourdes ?")  # un prompt trop court n'aurait pas de titre
    assert len(fake_model.requests) == 1


@pytest.mark.anyio
async def test_effort_is_sent_only_when_set(fake_model):
    fake_model.reply(text("OK."))
    fake_model.reply(text("OK."))
    await ask("a")
    await ask("b", Settings(effort="low"))
    assert fake_model.requests[1]["output_config"]["effort"] == "low"
    assert "effort" not in base_options(Settings())


@pytest.mark.anyio
async def test_max_turns_stops_the_loop_without_raising(fake_model):
    fake_model.reply(tool_use("Read", {"file_path": "/tmp/x"}))  # le modèle veut continuer…
    report, _ = await ask("Boucle", Settings(max_turns=1))
    assert report.is_error and report.subtype == "error_max_turns"  # … le CLI s'arrête au premier tour
    assert len(fake_model.requests) == 1


def test_cli_ask(fake_model):
    fake_model.reply(text("Deux à trois minutes."))
    result = CliRunner().invoke(app, ["ask", "Combien de repos ?"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "Deux à trois minutes." in result.output
    assert "$" in result.output  # le coût estimé est affiché
```

```bash
uv run pytest -q tests/test_etape9.py
```

Avec le squelette, les 7 tests échouent sur `NotImplementedError`. Avec ta solution, ils passent.

### Premier appel réel

Quand ta clé Anthropic est dans `.env` :

```bash
uv run --env-file .env pondus ask "Combien de repos entre deux séries lourdes ?"
uv run --env-file .env pondus ask "Combien de repos entre deux séries lourdes ?" --effort low
```

Compare le nombre de tokens en sortie et le coût affichés sous les deux réponses. Le modèle Haiku 5.5 utilise-t-il la réflexion adaptative ? Ce tuto ne l'a pas vérifié (voir « Points non vérifiés ») : affiche les `ThinkingBlock` des `AssistantMessage` pour le savoir.

**Point de contrôle :** les 7 tests de `test_etape9.py` passent ; si ta clé est prête, `pondus ask` répond en streaming et affiche son coût estimé.

### Questions de compréhension

1. Pourquoi `run_turn` lit-il le texte dans les `StreamEvent` et pas dans les `AssistantMessage` ?
2. Que se passe-t-il exactement quand `max_turns` est atteint ? Pourquoi `run_turn` attrape-t-il `ResultError` seulement si un `ResultMessage` est déjà arrivé ?
3. Que perdrait-on, et que risquerait-on, sans `tools=[]` ?
4. `total_cost_usd` est-il le montant facturé ?

## Étape 10 — Outils personnalisés dans un serveur MCP intégré (1 h 15)

Dans Onus, les outils vivaient dans un serveur MCP séparé, lancé par Claude Code en stdio. Le SDK offre un raccourci : un **serveur MCP intégré au processus** (« SDK MCP server »). Tes fonctions Python deviennent des outils, et le CLI les appelle à travers le SDK, sans sous-processus ni transport à configurer.

Différence fondamentale avec un appel direct à l'API Messages : ton code ne prépare plus les données. **Le modèle décide** d'appeler `volume_hebdo`, avec quels arguments, et quand s'arrêter.

### Ce qu'il faut savoir

D'après la [doc des outils personnalisés](https://code.claude.com/docs/en/agent-sdk/custom-tools.md), puis vérifié dans les tests :

- `@tool(nom, description, schéma)` transforme une fonction `async def f(args: dict) -> dict` en outil. Le schéma peut être un dict simple (`{"semaines": int}`) ou un vrai JSON Schema. Pondus utilise un JSON Schema pour avoir des bornes `minimum` et `maximum`.
- Le résultat a la forme `{"content": [{"type": "text", "text": ...}]}`. Ajoute `"is_error": True` pour signaler une erreur au modèle.
- `create_sdk_mcp_server(nom, tools=[...])` crée le serveur, et `mcp_servers={"onus": serveur}` le branche.
- Le modèle voit chaque outil sous le nom `mcp__<serveur>__<outil>` : `mcp__onus__volume_hebdo`.
- **Disponible ne veut pas dire autorisé.** En mode de permission par défaut, un outil MCP non autorisé est refusé. Le modèle reçoit alors « Claude requested permissions to use mcp__onus__volume_hebdo, but you haven't granted it yet. » (vérifié). `allowed_tools=[...]` autorise ces outils d'office.
- La fonction décorée garde son code dans `.handler` : un test peut l'appeler directement, sans modèle.

### Exercice 10 — tools.py

Les schémas, les noms complets et les petites fonctions `ok`/`error` sont fournis. Écris `build_tools` et `tool_options`.

```python
# src/pondus/tools.py
"""Étape 10 : les outils du coach, servis par un serveur MCP intégré au processus."""
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from claude_agent_sdk import SdkMcpTool, create_sdk_mcp_server, tool

from pondus.analysis import summarize_workout, volume_report
from pondus.onus_api import ApiClient, OnusError

SERVER = "onus"
RECENT = f"mcp__{SERVER}__seances_recentes"
VOLUME = f"mcp__{SERVER}__volume_hebdo"
ONUS_TOOLS = [RECENT, VOLUME]

RECENT_SCHEMA = {
    "type": "object",
    "properties": {"limite": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Nombre de séances."}},
    "required": ["limite"],
}
VOLUME_SCHEMA = {
    "type": "object",
    "properties": {"semaines": {"type": "integer", "minimum": 1, "maximum": 12, "description": "Période en semaines."}},
    "required": ["semaines"],
}


def ok(payload: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}


def error(message: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": message}], "is_error": True}


def build_tools(api: ApiClient) -> list[SdkMcpTool]:
    """Les deux outils du coach, liés au client `api`.

    seances_recentes(limite) : résumés (summarize_workout) des `limite` dernières séances.
    volume_hebdo(semaines) : volume_report() des `semaines` dernières semaines.

    Les descriptions disent au modèle QUAND utiliser chaque outil. Une OnusError
    devient un résultat d'erreur (is_error) dont le message dit quoi faire.
    Le catalogue d'exercices change rarement : charge-le une seule fois.
    """
    raise NotImplementedError  # Exercice


def tool_options(api: ApiClient) -> dict[str, Any]:
    """Morceau d'options : le serveur MCP "onus" et l'autorisation de ses deux outils."""
    raise NotImplementedError  # Exercice
```

Indices :

- Définis les deux outils *à l'intérieur* de `build_tools`, pour qu'ils capturent `api` (une fermeture). Le cache des modèles d'exercice peut être un `dict` de la même fonction, rempli au premier appel.
- `seances_recentes` : `await api.get_workouts(page=1, page_size=limite)`, puis `summarize_workout` sur chaque séance.
- `volume_hebdo` : `since = datetime.now(timezone.utc) - timedelta(weeks=semaines)`, puis `api.get_workouts_since(since)` et `volume_report(workouts, templates_by_id, since, semaines)`. Les modèles d'exercice viennent de `api.get_all_exercise_templates()`.
- Tu as déjà écrit ce travail hier : `ToolBox.run` et `_templates_by_id` (jour 1, `api/tools.py`) font la même chose. Seul l'emballage change.
- Convertis les arguments avec `int(...)` et borne-les toi aussi. Le CLI valide déjà le schéma, mais il laisse passer `"4"`, une chaîne (vérifié).
- Attrape `OnusError` et renvoie `error(str(exc))`. Laisse remonter les autres exceptions : ce sont des bugs.
- Écris des descriptions qui disent *quand* utiliser l'outil : c'est tout ce que le modèle lit pour choisir.

```python
# tests/test_etape10.py
"""Étape 10 : outils personnalisés dans un serveur MCP intégré au SDK."""
import json

import pytest
from claude_agent_sdk import ClaudeAgentOptions, query
from typer.testing import CliRunner

from pondus.agent import base_options, run_turn
from pondus.cli import app
from pondus.config import Settings, merge_options
from pondus.onus_api import ApiClient
from pondus.tools import ONUS_TOOLS, RECENT, VOLUME, build_tools, tool_options
from tests.fakes import EXPECTED_VOLUME_4W, result_text, text, tool_results, tool_use


@pytest.fixture
async def api(fake_onus):
    client = ApiClient.from_env()
    yield client
    await client.aclose()


def by_name(tools):
    return {t.name: t for t in tools}


@pytest.mark.anyio
async def test_volume_tool_computes_on_the_server_side(api):
    result = await by_name(build_tools(api))["volume_hebdo"].handler({"semaines": 4})
    payload = json.loads(result["content"][0]["text"])
    assert payload["series_ponderees_total"] == EXPECTED_VOLUME_4W
    assert payload["seances"] == 4
    assert not result.get("is_error")


@pytest.mark.anyio
async def test_recent_tool_returns_compact_summaries(api):
    result = await by_name(build_tools(api))["seances_recentes"].handler({"limite": 2})
    payload = json.loads(result["content"][0]["text"])
    assert [s["titre"] for s in payload] == ["Séance 1", "Séance 2"]
    assert "sets" not in result["content"][0]["text"]  # résumé, pas les séries brutes


@pytest.mark.anyio
async def test_templates_are_fetched_once(api, fake_onus):
    volume = by_name(build_tools(api))["volume_hebdo"]
    await volume.handler({"semaines": 4})
    await volume.handler({"semaines": 2})
    assert fake_onus.paths.count("/v1/exercise_templates") == 1


@pytest.mark.anyio
async def test_api_error_becomes_a_readable_tool_error(monkeypatch):
    monkeypatch.setenv("ONUS_API_KEY", "x")
    monkeypatch.setenv("ONUS_API_URL", "http://127.0.0.1:9")  # port fermé
    api = ApiClient.from_env()
    try:
        result = await by_name(build_tools(api))["volume_hebdo"].handler({"semaines": 4})
    finally:
        await api.aclose()
    assert result["is_error"] is True
    assert "ONUS_API_URL" in result["content"][0]["text"]


def test_tool_names_follow_the_mcp_convention():
    assert ONUS_TOOLS == ["mcp__onus__seances_recentes", "mcp__onus__volume_hebdo"]


@pytest.mark.anyio
async def test_agent_loop_calls_the_tool_and_reads_its_result(fake_model, api):
    fake_model.reply(text("Je regarde ton volume."), tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Pectoraux : 8 séries."))
    options = ClaudeAgentOptions(**merge_options(base_options(Settings()), tool_options(api)))
    report = await run_turn(query(prompt="Mon volume ?", options=options), lambda _: None)

    first, second = fake_model.requests
    assert {RECENT, VOLUME} <= {t["name"] for t in first["tools"]}
    schema = next(t for t in first["tools"] if t["name"] == VOLUME)["input_schema"]
    assert schema["properties"]["semaines"]["maximum"] == 12
    [result] = tool_results(second)
    assert json.loads(result_text(result))["series_ponderees_total"] == EXPECTED_VOLUME_4W
    assert report.tools_used == [VOLUME] and report.num_turns == 2


def test_cli_bilan(fake_model, fake_onus):
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(text("Bilan : pectoraux 8 séries."))
    result = CliRunner().invoke(app, ["bilan", "--weeks", "4"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    assert "Bilan : pectoraux 8 séries." in result.output
    assert "volume_hebdo" in result.output
```

```bash
uv run pytest -q tests/test_etape10.py
```

Avec le squelette, 6 tests sur 7 échouent sur `NotImplementedError`. `test_tool_names_follow_the_mcp_convention` passe déjà : il ne vérifie que des constantes fournies.

### Essai réel

```bash
uv run --env-file .env pondus bilan --weeks 4
```

Sous la réponse, la ligne de résumé liste les outils appelés et le nombre de tours. Un tour correspond ici à un appel au modèle : deux tours veulent dire « je demande l'outil », puis « je réponds avec le résultat ».

**Point de contrôle :** les 7 tests passent. Avec ta clé, `pondus bilan` appelle `volume_hebdo` et cite tes vrais chiffres.

### Questions de compréhension

1. Le modèle demande `volume_hebdo` avec `semaines=50`. Que se passe-t-il, et à quel moment ?
2. Si le handler lève une exception que tu n'as pas attrapée, la boucle d'agent s'arrête-t-elle ? Pourquoi attraper quand même `OnusError` ?
3. Pourquoi les deux outils sont-ils dans `allowed_tools` ? Que verrait le modèle sans cela ?
4. Pourquoi faire calculer le volume par l'outil plutôt que donner les séances au modèle et le laisser compter ?

## Étape 11 — Permissions et hooks (1 h)

Pondus doit pouvoir écrire une note de séance quand tu le lui demandes, mais seulement dans `notes/`, et seulement si tu l'acceptes. C'est l'occasion de comprendre comment le CLI décide qu'un outil a le droit de s'exécuter.

### Disponible, autorisé, demandé

Trois options du SDK sont faciles à confondre :

| Option | Effet | Source |
| --- | --- | --- |
| `tools=[...]` | **Disponibilité.** Seuls les outils intégrés listés sont dans le contexte du modèle. Les autres n'existent pas pour lui. | [custom-tools](https://code.claude.com/docs/en/agent-sdk/custom-tools.md) |
| `allowed_tools=[...]` | **Autorisation d'office.** Ne retire rien : « Any other tool not listed in `allowed_tools` is still available to Claude » | [permissions](https://code.claude.com/docs/en/agent-sdk/permissions.md) |
| `disallowed_tools=[...]` | **Refus.** `"Bash"` retire l'outil ; une règle ciblée comme `"Bash(rm *)"` refuse les appels correspondants | [permissions](https://code.claude.com/docs/en/agent-sdk/permissions.md) |

L'ordre d'évaluation documenté est le suivant : **hooks → règles deny → règles ask → mode de permission → règles allow → callback `can_use_tool`**. Le callback ne voit donc que ce qu'aucune étape précédente n'a tranché.

Deux conséquences, vérifiées par l'expérience :

- **Une autorisation large court-circuite le callback.** Si `Write` était dans `allowed_tools`, `can_use_tool` ne serait jamais appelé pour lui. Le SDK le signale par un `CanUseToolShadowedWarning` (c'est l'avertissement filtré dans `pyproject.toml` : pour les outils de lecture `mcp__onus__*`, c'est voulu).
- **Le callback ne voit pas tout.** Avec `Bash` disponible et un callback qui refuse tout, `ls` dans le répertoire de travail s'est exécuté *sans* que le callback soit consulté. Le CLI approuve seul certaines commandes en lecture. `touch` et `cat /etc/hostname`, eux, sont passés par le callback. Pour interdire un outil, retire-le avec `tools` au lieu de compter sur le callback.

### Hooks

Un hook est une fonction appelée par le CLI à un moment donné de la boucle : `PreToolUse`, `PostToolUse`, `UserPromptSubmit`, `Stop`, `SubagentStart`… (liste dans la [référence Python](https://code.claude.com/docs/en/agent-sdk/python.md)). Il se branche avec un `HookMatcher` :

```python
hooks={"PreToolUse": [HookMatcher(matcher="Write|Edit", hooks=[ma_fonction])]}
```

La fonction reçoit `(input_data, tool_use_id, context)`. Pour `PreToolUse`, `input_data` contient notamment `tool_name`, `tool_input`, `cwd`, `session_id` et `permission_mode` (clés observées). Elle renvoie `{}` pour ne rien décider, ou un refus :

```python
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                        "permissionDecisionReason": "Écriture refusée : ..."}}
```

Le modèle reçoit alors un résultat d'erreur avec ta raison, préfixée par le CLI : « PreToolUse:Write hook error: … » (observé).

Le hook et le callback n'ont pas le même rôle. Le **hook** est une règle de sécurité, déterministe, sans interaction : il passe en premier. Le **callback** est une décision au cas par cas, ici une question posée à l'utilisateur : il passe en dernier.

### Exercice 11 — guards.py

```python
# src/pondus/guards.py
"""Étape 11 : permissions et hooks. Le coach peut écrire des notes, et seulement là."""
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from claude_agent_sdk import HookContext, HookMatcher, PermissionResultAllow, PermissionResultDeny, ToolPermissionContext

NOTES_DIR = "notes"
WRITE_TOOLS = ["Write", "Edit"]

Confirm = Callable[[str], Awaitable[bool]]


def deny(reason: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


async def notes_only(input_data: dict[str, Any], tool_use_id: str | None, context: HookContext) -> dict[str, Any]:
    """Hook PreToolUse : refuse toute écriture hors du dossier notes/ du répertoire de travail.

    input_data contient notamment "tool_name", "tool_input" (avec "file_path") et
    "cwd". Résous les chemins (Path.resolve) pour qu'un "notes/../secret.txt" ne
    passe pas. Renvoie {} pour ne rien décider, deny(raison) pour refuser ; la raison
    cite le dossier autorisé (« notes/ ») : le modèle la lit.
    """
    raise NotImplementedError  # Exercice


def make_can_use_tool(confirm: Confirm):
    """Callback de permission : demande à l'utilisateur avant chaque écriture.

    Le CLI ne l'appelle que pour les appels qu'aucune règle n'a déjà tranchés
    (hooks, règles deny/allow, mode de permission). Renvoie une fonction
    async can_use_tool(tool_name, tool_input, context). Pour Write/Edit, pose la
    question avec confirm(), en citant tool_input["file_path"] ; si l'utilisateur
    refuse, PermissionResultDeny avec un message qui contient « refusé ». Pour tout
    autre outil, refuse : il n'aurait pas dû arriver jusqu'ici.
    """

    raise NotImplementedError  # Exercice


def guard_options(confirm: Confirm) -> dict[str, Any]:
    """Morceau d'options : outils d'écriture disponibles, mais gardés deux fois.

    Write et Edit sont dans "tools" (disponibles) et surtout PAS dans
    "allowed_tools" : une autorisation globale court-circuiterait le callback.
    """
    raise NotImplementedError  # Exercice
```

Indices :

- `Path.resolve()` normalise `notes/../.env` en `.env`, et `Path.is_relative_to()` dit si un chemin est sous un autre.
- Un `file_path` relatif se résout par rapport à `input_data["cwd"]`, pas au répertoire du processus Python.
- Le callback a la signature `async def can_use_tool(tool_name, tool_input, context)`. `PermissionResultAllow()` et `PermissionResultDeny(message=...)` sont ses deux réponses.
- Les tests lisent les textes : la question cite le chemin, le refus de l'utilisateur contient « refusé », la raison du hook cite `notes/`.
- Dans `guard_options`, ne mets surtout pas `Write` dans `allowed_tools`.

```python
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
```

```bash
uv run pytest -q tests/test_etape11.py
```

Avec le squelette, les 6 tests échouent sur `NotImplementedError`.

Le dernier test montre le refus d'un outil retiré : le modèle reçoit « No such tool available: Bash ». Ce n'est pas ton callback qui refuse, c'est le CLI : l'outil n'existe pas.

**Point de contrôle :** les 6 tests passent. Tu sais dire, pour chacun, qui a pris la décision : le hook, le callback ou le CLI.

### Questions de compréhension

1. Pourquoi `Write` ne doit-il pas figurer dans `allowed_tools` ?
2. Pourquoi retirer `Bash` avec `tools` plutôt que de le refuser dans `can_use_tool` ?
3. Le hook et le callback sont tous deux branchés sur `Write`. Lequel passe en premier, et quel test le montre ?
4. Un sous-agent qui hériterait de l'outil `Write` échapperait-il au hook ?

## Étape 12 — Sous-agents, en lecture guidée (20 min)

Un sous-agent est un agent que le modèle principal lance avec l'outil `Agent`. Il a son propre prompt, ses propres outils, éventuellement un autre modèle, et surtout **son propre contexte** : ses appels d'outils et ses résultats intermédiaires ne remplissent pas la conversation du coach. Le coach ne reçoit que son rapport final.

Pondus délègue la lecture des chiffres à un **analyste** sous Haiku, qui n'a que les outils de lecture. Le coach garde le raisonnement et les recommandations.

### Ce qu'il faut savoir

D'après la [doc des sous-agents](https://code.claude.com/docs/en/agent-sdk/subagents.md), puis vérifié :

- `agents={"analyste": AgentDefinition(description=..., prompt=..., tools=[...], model="haiku")}`. Le coach voit la `description` dans un message système de sa requête, sous « Available agent types for the Agent tool », et s'en sert pour décider de déléguer.
- L'outil `Agent` doit être disponible : `tools=["Agent"]`.
- **Par défaut, un sous-agent tourne en arrière-plan** : « By default, a subagent your main agent spawns runs in the background ». Dans les tests, le coach recevait alors « Async agent launched successfully » au lieu du rapport, répondait sans les chiffres, puis recevait le rapport dans un tour suivant. `query()` produisait deux `ResultMessage`. `AgentDefinition(background=False)` n'a rien changé. `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`, [documentée](https://code.claude.com/docs/en/env-vars) pour Claude Code et passée par `env`, fait attendre le coach (vérifié par `test_coach_waits_for_the_report`).
- **Le CLI propose aussi ses propres sous-agents** : `claude`, `general-purpose`, `Explore`, `Plan`… Dans Pondus, `general-purpose` reçoit **tous** les outils du coach, `Write` compris (observé). Le hook `PreToolUse` de l'étape 11 s'applique quand même à l'intérieur du sous-agent (vérifié), mais mieux vaut n'offrir que l'analyste. Un second hook, sur l'outil `Agent`, s'en charge. La documentation propose deux réglages qui vont dans le même sens : la variable `CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS=1` retire `general-purpose`, et `disallowed_tools=["Agent(fork)"]` interdit les forks. Le hook reste une défense en profondeur.
- **Coût** : `model_usage` et `total_cost_usd` incluent le sous-agent, mais pas `usage`, qui « counts only the top-level agent loop » ([cost-tracking](https://code.claude.com/docs/en/agent-sdk/cost-tracking.md)). C'est pourquoi `run_turn` additionne `model_usage`.

### Le code, à lire — analyst.py

C'est une lecture guidée : recopie le fichier, lis-le avec la liste ci-dessous, puis fais passer les tests.

```python
# src/pondus/analyst.py
"""Étape 12 : un sous-agent « analyste » qui lit les chiffres pour le coach."""
from typing import Any

from claude_agent_sdk import AgentDefinition, HookContext, HookMatcher

from pondus.tools import ONUS_TOOLS

ANALYST = "analyste"
ANALYST_PROMPT = """Tu es l'analyste de données de Pondus.
Tu récupères les chiffres d'entraînement avec tes outils et tu rends un constat
factuel et court : tableau du volume par muscle, écarts notables, données manquantes.
Pas de recommandation : c'est le rôle du coach."""


def analyst_agent() -> AgentDefinition:
    """Définition du sous-agent.

    - description : ce que lit le coach pour décider de déléguer ;
    - prompt : ANALYST_PROMPT (le sous-agent ne voit pas le prompt du coach) ;
    - tools : uniquement les outils de données (ONUS_TOOLS), aucun outil d'écriture ;
    - model : "haiku", moins cher, suffisant pour lire des chiffres.
    """
    return AgentDefinition(
        description="Analyse les données d'entraînement (volume par muscle, séances récentes) "
        "et rend un constat chiffré. À utiliser avant tout bilan ou plan.",
        prompt=ANALYST_PROMPT,
        tools=ONUS_TOOLS,
        model="haiku",
    )


async def only_analyst(input_data: dict[str, Any], tool_use_id: str | None, context: HookContext) -> dict[str, Any]:
    """Hook PreToolUse sur l'outil Agent : seul l'analyste peut être lancé.

    Le CLI propose aussi ses propres sous-agents (general-purpose, Explore…), qui
    héritent de TOUS les outils du coach. tool_input["subagent_type"] dit lequel
    le modèle veut lancer.
    """
    if input_data["tool_input"].get("subagent_type") != ANALYST:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": f"Seul le sous-agent {ANALYST} est disponible."}}
    return {}


def agent_options() -> dict[str, Any]:
    """Morceau d'options : l'analyste, l'outil Agent qui permet de le lancer, le hook
    qui écarte les autres sous-agents, et CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1
    pour que le coach attende le rapport au lieu de le recevoir dans un tour suivant."""
    return {
        "agents": {ANALYST: analyst_agent()},
        "tools": ["Agent"],
        "hooks": {"PreToolUse": [HookMatcher(matcher="Agent", hooks=[only_analyst])]},
        "env": {"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"},
    }
```

Ce qu'il faut repérer dans ce fichier :

- `analyst_agent()` : la `description` dit **quand** déléguer, c'est elle que lit le coach. Le `prompt` est celui de l'analyste seul : le sous-agent ne voit pas celui du coach.
- `tools=ONUS_TOOLS` : uniquement les outils de lecture. Le moindre privilège s'applique aussi aux sous-agents.
- `model="haiku"` : la lecture des chiffres se fait au tarif le plus bas, le coach garde son modèle.
- `only_analyst` : un hook `PreToolUse` sur l'outil `Agent`, qui lit `tool_input["subagent_type"]` et refuse tout autre sous-agent.
- `agent_options()` : un morceau d'options de plus pour `merge_options`, avec `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` dans `env`.

Compare avec le jour 1 : à l'étape 8, c'est **ton code** qui décidait de lancer trois experts puis une synthèse (un workflow). Ici, c'est **le modèle** qui décide de déléguer, au vu de la description.

```python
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
```

```bash
uv run pytest -q tests/test_etape12.py
```

Les 6 tests passent dès que le fichier est recopié. Lis-les : ils montrent ce que le SDK fait de chaque option.

La fixture `report_and_requests` scripte trois acteurs. Les réponses marquées `agent="analyste de données"` vont aux requêtes dont le system prompt contient ce texte, celui de l'analyste ; les autres vont au coach. L'ordre des requêtes observé est : coach, analyste, analyste, coach.

**Point de contrôle :** les 6 tests passent. Tu sais montrer dans `fake_model.requests` la requête de l'analyste, son modèle et ses outils.

### Questions de compréhension

1. Sans `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`, que produirait `query()` quand le coach délègue ?
2. Pourquoi un hook sur `Agent`, alors que l'analyste est le seul sous-agent déclaré ?
3. Le coût de l'analyste apparaît-il dans `TurnReport` ? Et dans `ResultMessage.usage` ?
4. L'analyste voit-il le system prompt du coach et l'historique de la conversation ?

## Étape 13 — Sessions : conversation, reprise, bifurcation (45 min)

Avec l'API Messages, ton code doit renvoyer tout l'historique à chaque appel. Avec le SDK, le CLI enregistre chaque échange dans une **session**, identifiée par un `session_id`. Pour continuer une conversation, tu donnes cet identifiant.

### Ce qu'il faut savoir

D'après la [doc des sessions](https://code.claude.com/docs/en/agent-sdk/sessions.md), puis vérifié :

| Besoin | Moyen |
| --- | --- |
| Plusieurs messages dans un même programme | `ClaudeSDKClient` : `connect()`, puis `query(texte)` et `receive_response()` pour chaque message. `receive_response()` s'arrête au `ResultMessage` du tour. |
| Reprendre plus tard | `resume=session_id` : même ID, l'historique est renvoyé au modèle |
| Essayer une variante sans toucher à l'original | `resume=session_id, fork_session=True` : nouvel ID, historique copié |
| Lister les sessions | `list_sessions(directory=...)` |

Les sessions sont des fichiers `$CLAUDE_CONFIG_DIR/projects/<dossier encodé>/<session_id>.jsonl` (`~/.claude/...` par défaut), où le dossier est le répertoire de travail, avec chaque caractère non alphanumérique remplacé par `-`. `list_sessions` lit la variable `CLAUDE_CONFIG_DIR` **du processus Python**, pas celle passée au CLI par `options.env` (vérifié : avec la variable seulement dans `options.env`, la liste était vide).

**Piège sur le coût.** Dans une session, `total_cost_usd` et `model_usage` sont **cumulés** depuis le début de la session, même après une reprise. `usage` et `num_turns`, eux, ne valent que pour le tour (mesuré : 0,000125 $, puis 0,00025 $, puis 0,000375 $ pour trois tours identiques, et 0,0005 $ au premier tour après reprise). La documentation le dit désormais (page *Cost tracking* : `total_cost_usd` et `modelUsage` portent le total courant, « plus any spend restored when the call resumed a session » ; `usage` ne couvre que le tour). `test_reports_are_per_turn_although_the_sdk_counts_cumulatively` protège ce comportement. Autre conséquence : `max_budget_usd` ne compte que la dépense de l'appel, et avec `ClaudeSDKClient` ce total s'accumule d'un message à l'autre. Dans `pondus chat`, les 0,50 $ plafonnent donc toute la conversation, pas chaque message.

### Exercice 13 — coach.py

```python
# src/pondus/coach.py
"""Étape 13 : une conversation suivie, enregistrée en session, qu'on peut reprendre ou bifurquer."""
from collections.abc import Callable
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient

from pondus.agent import TurnReport, run_turn

COUNTERS = ("cost_usd", "input_tokens", "output_tokens", "cache_read_tokens")


def session_options(resume: str | None = None, fork: bool = False) -> dict[str, Any]:
    """Morceau d'options pour repartir d'une session existante.

    - rien à reprendre : {} (nouvelle session) ;
    - resume : on continue la session `resume`, sous le même ID ;
    - resume + fork : on part de son historique dans une NOUVELLE session,
      sans toucher à l'originale ;
    - fork sans resume n'a pas de sens : ValueError.
    """
    raise NotImplementedError  # Exercice


class Coach:
    """Un client SDK connecté pour toute la conversation : le CLI reste lancé entre deux messages."""

    def __init__(self, options: dict[str, Any]) -> None:
        self._client = ClaudeSDKClient(ClaudeAgentOptions(**options))
        self.session_id: str | None = None
        self._totals = dict.fromkeys(COUNTERS, 0)  # compteurs cumulés déjà comptés

    @property
    def total_cost_usd(self) -> float:
        return self._totals["cost_usd"]

    async def __aenter__(self) -> "Coach":
        await self._client.connect()
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self._client.disconnect()

    async def send(self, text: str, on_text: Callable[[str], None]) -> TurnReport:
        """Envoie un message et renvoie le rapport de CE tour.

        Utilise client.query() puis run_turn() sur client.receive_response(), qui
        s'arrête au ResultMessage du tour. Mémorise session_id.

        Attention : dans une session, total_cost_usd et model_usage sont CUMULÉS
        depuis le début de la session. Convertis les compteurs de COUNTERS en
        valeurs du tour (différence avec le cumul précédent) et mets à jour self._totals.
        """
        raise NotImplementedError  # Exercice
```

Indices :

- `send` tient en une dizaine de lignes : `await self._client.query(text)`, puis `run_turn(self._client.receive_response(), on_text)`.
- Pour chaque compteur de `COUNTERS` : valeur du tour = cumul reçu − `self._totals[nom]`, puis `self._totals[nom] = cumul reçu`. `getattr` et `setattr` évitent de répéter quatre fois la même ligne.

```python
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
```

```bash
uv run pytest -q tests/test_etape13.py
```

Avec le squelette, les 6 tests échouent sur `NotImplementedError` : `session_options` d'abord, puis `Coach.send`.

### Essai réel

```bash
uv run --env-file .env pondus chat
# toi › Fais-moi un bilan détaillé de mes 4 dernières semaines.
# toi › Note les trois ajustements dans notes/ajustements.md
# toi › exit
uv run --env-file .env pondus sessions
uv run --env-file .env pondus chat --reprendre <ID>               # le coach se souvient
uv run --env-file .env pondus chat --reprendre <ID> --bifurquer   # variante, nouvelle session
```

`chat` assemble tout : outils (étape 10), garde-fous (étape 11), analyste (étape 12), session (étape 13). L'écriture dans `notes/` te demande confirmation.

**Point de contrôle :** les 6 tests passent. En vrai, une conversation reprise le lendemain se souvient de la veille.

### Questions de compréhension

1. Quelle différence entre plusieurs appels à `query()` et un `ClaudeSDKClient` ? Lequel choisir pour `pondus chat` ?
2. Pourquoi `Coach.send` calcule-t-il des différences au lieu de recopier `total_cost_usd` ?
3. Que vaut le coût du premier tour affiché après `--reprendre` ? Est-ce le coût réel de ce tour ?
4. Pourquoi `pondus sessions` ne montre-t-il jamais les sessions créées par les tests ?

## Étape 14 — Sortie structurée, en lecture guidée (20 min)

`pondus plan` doit produire un plan exploitable par du code. Le modèle Pydantic `PlanSemaine` décrit ce plan. Son champ `a_verifier` donne au modèle une place pour dire ce qu'il ignore au lieu de l'inventer.

### Ce qu'il faut savoir

D'après la [doc des sorties structurées](https://code.claude.com/docs/en/agent-sdk/structured-outputs.md), puis vérifié :

- `output_format={"type": "json_schema", "schema": {...}}`. `PlanSemaine.model_json_schema()` produit ce schéma, avec `$defs` et `$ref` pour `Seance`, que le CLI résout (vérifié).
- Le CLI ajoute un outil `StructuredOutput`, dont le schéma d'entrée est le tien, et le modèle l'appelle pour rendre sa réponse.
- **Le CLI valide la sortie** contre le schéma, bornes comprises. Une réponse invalide revient au modèle comme résultat d'erreur, par exemple « Output does not match required schema: /seances/0/duree_min: must be <= 120 », et le modèle réessaie.
- Après un appel `StructuredOutput` **valide**, le tour s'arrête **sans nouvel appel au modèle**. `num_turns` compte quand même cette étape : un seul appel au modèle donne 2 tours.
- Le résultat validé est dans `ResultMessage.structured_output`. Après plusieurs échecs, le sous-type devient `error_max_structured_output_retries` : 5 appels invalides dans la version testée.

Pourquoi valider encore avec Pydantic ? Le schéma JSON ne garantit pas tout : un `ResultMessage` en erreur n'a pas de sortie, et tes règles métier peuvent dépasser le schéma. Pydantic donne aussi un objet typé au reste du code.

### Le code, à lire — plan.py

C'est une lecture guidée : recopie le fichier, lis-le avec la liste ci-dessous, puis fais passer les tests.

```python
# src/pondus/plan.py
"""Étape 14 : le plan de la semaine en sortie structurée, validée deux fois."""
from typing import Any, Literal

import pydantic
from claude_agent_sdk import ClaudeAgentOptions, query
from pydantic import BaseModel, Field

from pondus.agent import TurnReport, base_options, run_turn
from pondus.config import Settings, merge_options
from pondus.onus_api import ApiClient
from pondus.tools import tool_options

Jour = Literal["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


class Seance(BaseModel):
    jour: Jour
    activite: Literal["musculation", "course", "mobilite", "repos"]
    focus: str = Field(description="Groupes musculaires ou objectif de la séance.")
    duree_min: int = Field(ge=0, le=120, description="Durée prévue en minutes.")
    exercices_cles: list[str] = Field(description="Au plus six exercices, vide pour le repos.")


class PlanSemaine(BaseModel):
    resume: str = Field(description="Deux phrases au plus.")
    seances: list[Seance] = Field(min_length=7, max_length=7, description="Une entrée par jour, du lundi au dimanche.")
    ajustements: list[str] = Field(description="Au plus trois changements par rapport à la période analysée.")
    a_verifier: list[str] = Field(description="Informations manquantes à demander à l'utilisateur.")


class PlanError(Exception):
    """Le modèle n'a pas produit de plan exploitable."""


def plan_options() -> dict[str, Any]:
    """Morceau d'options : la sortie doit respecter le schéma JSON de PlanSemaine."""
    return {"output_format": {"type": "json_schema", "schema": PlanSemaine.model_json_schema()}}


def parse_plan(report: TurnReport) -> PlanSemaine:
    """Transforme la sortie structurée d'un tour en PlanSemaine, ou lève PlanError.

    - tour en erreur (report.is_error, par ex. error_max_structured_output_retries) : PlanError ;
    - pas de report.structured_output : PlanError ;
    - sinon PlanSemaine.model_validate(...) ; une ValidationError devient une PlanError.
    """
    if report.is_error:
        raise PlanError(f"le tour a échoué ({report.subtype}).")
    if report.structured_output is None:
        raise PlanError("aucune sortie structurée.")
    try:
        return PlanSemaine.model_validate(report.structured_output)
    except pydantic.ValidationError as exc:
        raise PlanError(str(exc)) from exc


async def ask_plan(settings: Settings, api: ApiClient, weeks: int, contraintes: str) -> tuple[PlanSemaine, TurnReport]:
    prompt = (
        f"Analyse mes {weeks} dernières semaines avec tes outils, puis propose le plan de la semaine prochaine. "
        f"Contraintes : {contraintes or 'aucune particulière'}."
    )
    options = ClaudeAgentOptions(**merge_options(base_options(settings), tool_options(api), plan_options()))
    report = await run_turn(query(prompt=prompt, options=options), lambda _: None)
    return parse_plan(report), report
```

Ce qu'il faut repérer dans ce fichier :

- `Seance` et `PlanSemaine` : le schéma vient de Pydantic (`model_json_schema()`), contraintes comprises (`le=120`, `min_length=7`). Les `description` de `Field` passent dans le schéma : le modèle les lit.
- `a_verifier` : une place prévue pour ce que le modèle ignore. C'est la porte de sortie de l'étape 6 du jour 1 (`NON_TROUVÉ`), sous une autre forme.
- `plan_options()` : `output_format={"type": "json_schema", "schema": ...}`. Le CLI le traduit en un outil `StructuredOutput`.
- `parse_plan` : trois cas d'échec distincts, tous transformés en `PlanError` (tour en erreur, pas de sortie, sortie non conforme).

Compare avec le jour 1 : `ask_structured` (étape 1) recevait directement un JSON contraint par `output_config.format`. Ici, le CLI passe par un outil, valide la sortie et fait réessayer le modèle lui-même.

```python
# tests/test_etape14.py
"""Étape 14 : sortie structurée, validée par le CLI puis par Pydantic."""
import json

import pytest
from typer.testing import CliRunner

from pondus.agent import TurnReport
from pondus.cli import app
from pondus.onus_api import ApiClient
from pondus.plan import PlanError, PlanSemaine, ask_plan, parse_plan, plan_options
from pondus.config import Settings
from pondus.tools import VOLUME
from tests.fakes import result_text, tool_names, tool_results, tool_use

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def a_plan(**changes) -> dict:
    seances = [{"jour": j, "activite": "repos", "focus": "récupération", "duree_min": 0, "exercices_cles": []} for j in JOURS]
    seances[0] = {"jour": "lundi", "activite": "musculation", "focus": "dos", "duree_min": 60, "exercices_cles": ["Rowing"]}
    return {"resume": "Priorité au dos.", "seances": seances, "ajustements": ["+2 séries de dos"],
            "a_verifier": ["Ta cible de volume pour le dos"]} | changes


def test_schema_is_sent_as_json_schema():
    schema = plan_options()["output_format"]["schema"]
    assert plan_options()["output_format"]["type"] == "json_schema"
    assert schema["$defs"]["Seance"]["properties"]["jour"]["enum"] == JOURS


def test_parse_plan_rejects_errors_and_invalid_output():
    with pytest.raises(PlanError):
        parse_plan(TurnReport(is_error=True, subtype="error_max_structured_output_retries"))
    with pytest.raises(PlanError):
        parse_plan(TurnReport(subtype="success"))
    with pytest.raises(PlanError):
        parse_plan(TurnReport(subtype="success", structured_output=a_plan(seances=[])))
    assert isinstance(parse_plan(TurnReport(subtype="success", structured_output=a_plan())), PlanSemaine)


@pytest.mark.anyio
async def test_invalid_output_is_sent_back_to_the_model_then_corrected(fake_model, fake_onus):
    bad = a_plan()
    bad["seances"][0]["duree_min"] = 200  # au-delà de le=120
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(tool_use("StructuredOutput", bad))
    fake_model.reply(tool_use("StructuredOutput", a_plan()))  # valide : le tour s'arrête là
    api = ApiClient.from_env()
    try:
        plan, report = await ask_plan(Settings(), api, 4, "pas de salle jeudi")
    finally:
        await api.aclose()
    assert plan.seances[0].focus == "dos" and report.num_turns >= 3
    assert "StructuredOutput" in tool_names(fake_model.requests[0])
    [rejected] = tool_results(fake_model.requests[2])
    assert rejected["is_error"] and "duree_min" in result_text(rejected)  # le CLI dit au modèle quoi corriger
    assert "pas de salle jeudi" in json.dumps(fake_model.requests[0]["messages"], ensure_ascii=False)


def test_cli_plan_saves_the_validated_plan(fake_model, fake_onus, isolated_env):
    fake_model.reply(tool_use("StructuredOutput", a_plan()))
    result = CliRunner().invoke(app, ["plan"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    [saved] = (isolated_env / "plans").glob("*.json")
    assert PlanSemaine.model_validate_json(saved.read_text()).resume == "Priorité au dos."
```

```bash
uv run pytest -q tests/test_etape14.py
```

Les 4 tests passent dès que le fichier est recopié. Lis-les : ils montrent ce que le SDK fait de chaque option.

### Essai réel

```bash
uv run --env-file .env pondus plan --contraintes "pas de salle jeudi"
uv run --env-file .env pondus plan --quality
```

Le plan validé est enregistré dans `plans/AAAA-MM-JJ.json`. C'est le code qui l'écrit, pas l'agent : ici, pas besoin de lui donner `Write`.

**Point de contrôle :** les 4 tests passent ; en vrai, le plan a 7 séances et `a_verifier` cite ce que ton `<contexte>` ne précise pas.

### Questions de compréhension

1. Qui vérifie que `duree_min` ne dépasse pas 120, et à quel moment ?
2. Pourquoi le scénario de test n'a-t-il pas de réponse texte après le `StructuredOutput` valide ?
3. Que renvoie Pondus si le modèle n'arrive jamais à produire un plan valide ?

## Étape 15 — Les deux coachs côte à côte (35 min)

### Comparer les deux implémentations

`compare.py` (fourni, Annexe B) lance le même cas sur ta boucle du jour 1 (API Messages) et sur le coach d'aujourd'hui (Agent SDK), avec les mêmes outils, puis note les deux réponses avec le juge de l'étape 3 du jour 1.

```python
# tests/test_etape15.py
"""Étape 15 : la même évaluation sur le coach du jour 1 (API Messages) et sur celui du jour 2 (Agent SDK)."""
import json

import pytest

from pondus.api.compare import compare
from pondus.api.evaluation import Case
from pondus.config import Settings
from pondus.onus_api import ApiClient
from pondus.tools import VOLUME as SDK_VOLUME
from pondus.api.tools import VOLUME
from tests.fakes import text, tool_use


@pytest.mark.anyio
async def test_compare_runs_both_implementations(fake_model, fake_onus, client):
    case = Case(id="volume", question="Mon volume ?", outils_attendus=[VOLUME], criteres="Chiffres.")
    fake_model.reply(tool_use(SDK_VOLUME, {"semaines": 4}))  # jour 2 : le CLI de l'Agent SDK
    fake_model.reply(text("Pectoraux : 8."))
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))  # jour 1 : ta boucle
    fake_model.reply(text("Pectoraux : 8."))
    for _ in range(2):
        fake_model.reply(text(json.dumps({"raisonnement": "Juste.", "correct": True})), agent="correcteur")
    api = ApiClient.from_env()
    try:
        rows = await compare(client, Settings(), api, [case])
    finally:
        await api.aclose()
    assert [(r.implementation, r.tools_ok, r.judge_ok, r.turns) for r in rows] == [
        ("agent-sdk", True, True, 2), ("api", True, True, 2)]



@pytest.mark.live
@pytest.mark.anyio
async def test_live_compare_on_one_case():
    """Payant : environ 0,01 $ (Haiku pour le coach, Sonnet pour le juge). Lance : uv run --env-file .env pytest -m live

    Fait tourner les deux implémentations sur un vrai cas, avec le vrai modèle, et les fait noter.
    """
    from pondus.api.client import make_client
    from pondus.api.evaluation import load_cases

    client, api = make_client(), ApiClient.from_env()
    try:
        rows = await compare(client, Settings(effort="low", max_budget_usd=0.05), api, load_cases()[:1])
    finally:
        await api.aclose()
        await client.close()
    assert [r.implementation for r in rows] == ["agent-sdk", "api"]
    for row in rows:
        assert row.input_tokens > 0 and row.turns >= 1, row
```

```bash
uv run pytest -q tests/test_etape15.py
```

Ce test passe dès que les étapes 1 à 3 du jour 1 et les étapes 9 et 10 sont faites. Le test `live` est exclu par défaut.

### En vrai

```bash
uv run --env-file .env pytest -m live -q              # les deux tests payants du parcours : environ 0,02 $
uv run --env-file .env pondus api comparer --cas 3    # environ 0,03 $
```

| Implémentation | Outils OK | Juge OK | Tours (moy.) | Entrée (moy.) | Sortie (moy.) | Durée (moy.) |
| --- | --- | --- | --- | --- | --- | --- |
| API Messages (jour 1) | /3 | /3 |  |  |  |  |
| Agent SDK (jour 2) | /3 | /3 |  |  |  |  |

Pour interpréter : à outils égaux, l'écart de tokens en entrée vient de ce que le CLI ajoute à chaque requête (son system prompt, les définitions d'outils sous leur nom MCP `mcp__onus__…`). Les réglages ne sont pas égaux non plus : le CLI envoie la réflexion adaptative, `effort: "medium"` et un `max_tokens` de 128 000, alors que la boucle du jour 1 n'envoie ni `thinking` ni `effort` (mais les modèles 5.5 réfléchissent par défaut). Une partie de l'écart en sortie et en durée vient de là (observé dans les requêtes du faux modèle). L'écart de durée vient en partie du démarrage du CLI. Le SDK n'a pas de « tours » au sens du jour 1 : `num_turns` compte aussi certaines étapes internes du CLI (voir l'étape 14).

### Les leviers de coût du SDK

| Levier | Effet | Où dans Pondus |
| --- | --- | --- |
| `model` | Haiku 5.5 coûte 20 fois moins que Sonnet 5.5, en entrée comme en sortie | `--quality/--fast` |
| `max_budget_usd` | Arrête la boucle quand l'*estimation* du CLI dépasse le budget. La doc prévient : « The estimate can pass this value, so leave headroom ». Vérifié : budget 0,02 $, arrêt après la requête qui l'a porté à 0,021 $. | `--budget` |
| `max_turns` | Arrête un agent qui boucle | `Settings.max_turns` |
| `effort` | Réduit la réflexion | `--effort` |
| `tools=[]` et outils minimaux | Moins de définitions d'outils dans chaque requête | étapes 9 à 11 |
| Sous-agent sous Haiku | La lecture des chiffres se fait au tarif Haiku | étape 12 |
| `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` | Pas de requête de titre de session | étape 9 |
| Cache de prompt | Le CLI marque le system prompt `cache_control: ephemeral` (observé). Une lecture en cache coûte 0,01 $ par million de tokens avec Haiku 5.5, au lieu de 0,10 $. | automatique |

Au jour 1, ces leviers étaient tous dans ton code : modèle et `effort` dans `base_params`, `max_turns` dans `run_agent`, points de cache dans `with_cache`. Seul `max_budget_usd` n'avait pas d'équivalent : il faudrait l'écrire, à partir de `cost_usd`.

### Quel outil pour quel besoin

| Besoin | Choix |
| --- | --- |
| Une tâche bien définie : classer, extraire, résumer, répondre sur un document | Une requête à l'API Messages |
| Des étapes connues à l'avance | Un workflow écrit avec l'API Messages |
| Un agent avec tes outils, dans ton application, avec un contrôle fin de chaque requête | Ta boucle avec l'API Messages, ou le *Tool Runner* du SDK `anthropic` |
| Un agent qui lit, écrit et exécute des fichiers, avec permissions, hooks et sessions | Le Claude Agent SDK |
| Un agent hébergé, avec son bac à sable, sans infrastructure à faire tourner | Claude Managed Agents |

**Point de contrôle final :** `uv run pytest -q` passe sur les deux jours (85 tests OK, 2 ignorés tant que les captures manquent, 2 exclus `live`) ; le tableau est rempli.

### Questions de compréhension

1. Cite trois mécanismes que tu as écrits au jour 1 et que le SDK a faits pour toi aujourd'hui, avec les étapes correspondantes.
2. Pour chacun des besoins suivants, API Messages, Agent SDK ou Managed Agents ? (a) classer 10 000 messages de support pendant la nuit ; (b) un assistant qui corrige le code d'un dépôt et lance les tests ; (c) un agent pour des clients, sans serveur à maintenir.
3. `max_budget_usd` vaut 0,05 $. La session peut-elle coûter 0,06 $ ? Comment obtiendrais-tu la même garantie au jour 1 ?

## Pièges de configuration rencontrés

Tous ont été rencontrés en écrivant et en vérifiant ce tuto. Les pièges de mise en place (pytest, uv, scripts) sont au jour 1.

| Piège | Symptôme | Solution |
| --- | --- | --- |
| `setting_sources` omis | Pondus hérite de tes réglages, hooks et serveurs MCP de Claude Code | `setting_sources=[]` |
| `CLAUDE_CONFIG_DIR` dans `options.env` seulement | `list_sessions()` ne trouve pas les sessions | La variable doit être dans l'environnement du processus Python |
| Requête de titre de session | Une requête facturée de plus par session ; dans les tests, une réponse scriptée consommée par la mauvaise requête | `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` |
| Sous-agent en arrière-plan | Le coach répond sans le rapport ; deux `ResultMessage` | `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` |
| Réponse scriptée après un `StructuredOutput` valide | La fixture signale une réponse jamais demandée | Le tour s'arrête après la sortie structurée : ne rien scripter après |
| Le CLI ajoute ses propres messages | Le dernier message d'une requête n'est pas toujours le résultat d'outil | `tool_results()` cherche le dernier message `user` qui en contient |

## Pour aller plus loin

- **Injection ou outils** : donner au modèle les séances en JSON (dans des balises `<donnees>`) au lieu des outils, et mesurer la justesse et les tokens des deux approches sur la question « quel muscle a reçu le plus de séries ? ». La réponse attendue se calcule avec `analysis.weighted_volume`.
- **Hooks de journalisation** : un hook `PostToolUse` qui enregistre la durée et la taille de chaque résultat d'outil, pour repérer l'outil qui gonfle le contexte.
- **Le serveur MCP d'Onus comme serveur externe** : `mcp_servers={"onus": {"type": "stdio", "command": "uv", "args": [...]}}` à la place du serveur intégré, puis la comparaison de l'étape 15 refaite.
- **Comparer plan prévu et séances réalisées**, à partir des fichiers `plans/*.json`.

## Annexe A — Solutions des exercices

Chaque fichier est complet et identique au code testé. Les fichiers des étapes 12 et 14 sont dans leur étape.

### Étape 9 — agent.py

```python
# src/pondus/agent.py
"""Étape 9 : options de base et lecture du flux de messages de la boucle d'agent."""
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import AssistantMessage, ResultError, ResultMessage, ToolUseBlock
from claude_agent_sdk.types import StreamEvent

from pondus.config import Settings, coach_prompt


@dataclass
class TurnReport:
    """Ce qu'un tour d'agent a produit et coûté."""

    text: str = ""
    tools_used: list[str] = field(default_factory=list)
    session_id: str | None = None
    subtype: str = ""
    is_error: bool = False
    num_turns: int = 0
    cost_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    structured_output: Any = None


def base_options(settings: Settings) -> dict[str, Any]:
    """Options communes à toutes les commandes : le coach, isolé et borné.

    - le system prompt du coach (coach_prompt()), qui s'ajoute au prompt minimal du SDK ;
    - aucun outil intégré (bash, fichiers…) : chaque étape ajoutera ceux qu'il lui faut ;
    - aucun réglage lu sur le disque (~/.claude, .claude/ du projet) ;
    - les bornes de settings : modèle, nombre de tours, budget, effort s'il est fixé ;
    - le streaming des morceaux de texte ;
    - CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 dans l'environnement du CLI : sans
      lui, le CLI fait une requête de plus par session pour lui donner un titre.
    """
    options: dict[str, Any] = {
        "model": settings.model,
        "system_prompt": coach_prompt(),
        "tools": [],
        "setting_sources": [],
        "max_turns": settings.max_turns,
        "max_budget_usd": settings.max_budget_usd,
        "include_partial_messages": True,
        "env": {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"},
    }
    if settings.effort:
        options["effort"] = settings.effort
    return options


async def run_turn(messages: AsyncIterator[Any], on_text: Callable[[str], None]) -> TurnReport:
    """Consomme les messages d'un tour d'agent et en fait un rapport.

    - chaque morceau de texte streamé (StreamEvent, delta "text_delta") est passé à
      on_text et ajouté à report.text ;
    - chaque appel d'outil (ToolUseBlock dans un AssistantMessage) ajoute son nom à
      report.tools_used ;
    - le ResultMessage remplit le reste : session, sous-type, erreur, tours, coût,
      tokens (somme de model_usage sur tous les modèles), sortie structurée ;
    - si aucun texte n'a été streamé, report.text prend ResultMessage.result.

    Un ResultError levé APRÈS le ResultMessage (budget ou tours dépassés) ne doit pas
    remonter : le rapport le signale déjà. Sans ResultMessage, il remonte.
    """
    report = TurnReport()
    seen_result = False
    try:
        async for message in messages:
            if isinstance(message, StreamEvent):
                event = message.event
                if event.get("type") == "content_block_delta" and event["delta"].get("type") == "text_delta":
                    chunk = event["delta"]["text"]
                    report.text += chunk
                    on_text(chunk)
            elif isinstance(message, AssistantMessage):
                report.tools_used += [b.name for b in message.content if isinstance(b, ToolUseBlock)]
            elif isinstance(message, ResultMessage):
                seen_result = True
                report.session_id = message.session_id
                report.subtype = message.subtype
                report.is_error = message.is_error
                report.num_turns = message.num_turns
                report.cost_usd = message.total_cost_usd or 0.0
                report.structured_output = message.structured_output
                for usage in (message.model_usage or {}).values():
                    report.input_tokens += usage.get("inputTokens", 0)
                    report.output_tokens += usage.get("outputTokens", 0)
                    report.cache_read_tokens += usage.get("cacheReadInputTokens", 0)
                if not report.text and message.result:
                    report.text = message.result
    except ResultError:
        if not seen_result:
            raise
    return report
```

### Étape 10 — tools.py

```python
# src/pondus/tools.py
"""Étape 10 : les outils du coach, servis par un serveur MCP intégré au processus."""
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from claude_agent_sdk import SdkMcpTool, create_sdk_mcp_server, tool

from pondus.analysis import summarize_workout, volume_report
from pondus.onus_api import ApiClient, OnusError

SERVER = "onus"
RECENT = f"mcp__{SERVER}__seances_recentes"
VOLUME = f"mcp__{SERVER}__volume_hebdo"
ONUS_TOOLS = [RECENT, VOLUME]

RECENT_SCHEMA = {
    "type": "object",
    "properties": {"limite": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Nombre de séances."}},
    "required": ["limite"],
}
VOLUME_SCHEMA = {
    "type": "object",
    "properties": {"semaines": {"type": "integer", "minimum": 1, "maximum": 12, "description": "Période en semaines."}},
    "required": ["semaines"],
}


def ok(payload: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}


def error(message: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": message}], "is_error": True}


def build_tools(api: ApiClient) -> list[SdkMcpTool]:
    """Les deux outils du coach, liés au client `api`.

    seances_recentes(limite) : résumés (summarize_workout) des `limite` dernières séances.
    volume_hebdo(semaines) : volume_report() des `semaines` dernières semaines.

    Les descriptions disent au modèle QUAND utiliser chaque outil. Une OnusError
    devient un résultat d'erreur (is_error) dont le message dit quoi faire.
    Le catalogue d'exercices change rarement : charge-le une seule fois.
    """
    templates: dict[str, dict] = {}

    async def templates_by_id() -> dict[str, dict]:
        if not templates:
            templates.update({t["id"]: t for t in await api.get_all_exercise_templates()})
        return templates

    @tool(
        "seances_recentes",
        "Liste compacte des dernières séances (date, exercices, séries de travail). "
        "Pour répondre à « qu'ai-je fait récemment ? ». Pour le volume par muscle, utilise volume_hebdo.",
        RECENT_SCHEMA,
    )
    async def seances_recentes(args: dict[str, Any]) -> dict[str, Any]:
        limite = max(1, min(int(args["limite"]), 10))
        try:
            data = await api.get_workouts(page=1, page_size=limite)
        except OnusError as exc:
            return error(str(exc))
        return ok([summarize_workout(w) for w in data.get("workouts", [])])

    @tool(
        "volume_hebdo",
        "Volume pondéré (séries) par groupe musculaire sur les dernières semaines, total et par semaine. "
        "Une série compte 1 pour le muscle principal, 0,5 pour chaque secondaire. Calcul exact : "
        "utilise ces chiffres tels quels plutôt que de recompter.",
        VOLUME_SCHEMA,
    )
    async def volume_hebdo(args: dict[str, Any]) -> dict[str, Any]:
        semaines = max(1, min(int(args["semaines"]), 12))
        since = datetime.now(timezone.utc) - timedelta(weeks=semaines)
        try:
            workouts = await api.get_workouts_since(since)
            report = volume_report(workouts, await templates_by_id(), since, semaines)
        except OnusError as exc:
            return error(str(exc))
        return ok(report)

    return [seances_recentes, volume_hebdo]


def tool_options(api: ApiClient) -> dict[str, Any]:
    """Morceau d'options : le serveur MCP "onus" et l'autorisation de ses deux outils."""
    return {
        "mcp_servers": {SERVER: create_sdk_mcp_server(SERVER, tools=build_tools(api))},
        "allowed_tools": ONUS_TOOLS,
    }
```

### Étape 11 — guards.py

```python
# src/pondus/guards.py
"""Étape 11 : permissions et hooks. Le coach peut écrire des notes, et seulement là."""
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from claude_agent_sdk import HookContext, HookMatcher, PermissionResultAllow, PermissionResultDeny, ToolPermissionContext

NOTES_DIR = "notes"
WRITE_TOOLS = ["Write", "Edit"]

Confirm = Callable[[str], Awaitable[bool]]


def deny(reason: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


async def notes_only(input_data: dict[str, Any], tool_use_id: str | None, context: HookContext) -> dict[str, Any]:
    """Hook PreToolUse : refuse toute écriture hors du dossier notes/ du répertoire de travail.

    input_data contient notamment "tool_name", "tool_input" (avec "file_path") et
    "cwd". Résous les chemins (Path.resolve) pour qu'un "notes/../secret.txt" ne
    passe pas. Renvoie {} pour ne rien décider, deny(raison) pour refuser ; la raison
    cite le dossier autorisé (« notes/ ») : le modèle la lit.
    """
    notes = (Path(input_data["cwd"]) / NOTES_DIR).resolve()
    target = Path(input_data["tool_input"].get("file_path", ""))
    if not target.is_absolute():
        target = Path(input_data["cwd"]) / target
    if not target.resolve().is_relative_to(notes):
        return deny(f"Écriture refusée : Pondus n'écrit que dans {NOTES_DIR}/.")
    return {}


def make_can_use_tool(confirm: Confirm):
    """Callback de permission : demande à l'utilisateur avant chaque écriture.

    Le CLI ne l'appelle que pour les appels qu'aucune règle n'a déjà tranchés
    (hooks, règles deny/allow, mode de permission). Renvoie une fonction
    async can_use_tool(tool_name, tool_input, context). Pour Write/Edit, pose la
    question avec confirm(), en citant tool_input["file_path"] ; si l'utilisateur
    refuse, PermissionResultDeny avec un message qui contient « refusé ». Pour tout
    autre outil, refuse : il n'aurait pas dû arriver jusqu'ici.
    """

    async def can_use_tool(tool_name: str, tool_input: dict[str, Any], context: ToolPermissionContext):
        if tool_name in WRITE_TOOLS:
            if await confirm(f"Pondus veut écrire dans {tool_input.get('file_path')}. Tu acceptes ?"):
                return PermissionResultAllow()
            return PermissionResultDeny(message="L'utilisateur a refusé l'écriture.")
        return PermissionResultDeny(message=f"Outil {tool_name} non prévu pour Pondus.")

    return can_use_tool


def guard_options(confirm: Confirm) -> dict[str, Any]:
    """Morceau d'options : outils d'écriture disponibles, mais gardés deux fois.

    Write et Edit sont dans "tools" (disponibles) et surtout PAS dans
    "allowed_tools" : une autorisation globale court-circuiterait le callback.
    """
    return {
        "tools": WRITE_TOOLS,
        "hooks": {"PreToolUse": [HookMatcher(matcher="Write|Edit", hooks=[notes_only])]},
        "can_use_tool": make_can_use_tool(confirm),
    }
```

### Étape 13 — coach.py

```python
# src/pondus/coach.py
"""Étape 13 : une conversation suivie, enregistrée en session, qu'on peut reprendre ou bifurquer."""
from collections.abc import Callable
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient

from pondus.agent import TurnReport, run_turn

COUNTERS = ("cost_usd", "input_tokens", "output_tokens", "cache_read_tokens")


def session_options(resume: str | None = None, fork: bool = False) -> dict[str, Any]:
    """Morceau d'options pour repartir d'une session existante.

    - rien à reprendre : {} (nouvelle session) ;
    - resume : on continue la session `resume`, sous le même ID ;
    - resume + fork : on part de son historique dans une NOUVELLE session,
      sans toucher à l'originale ;
    - fork sans resume n'a pas de sens : ValueError.
    """
    if fork and not resume:
        raise ValueError("--bifurquer demande une session à reprendre (--reprendre ID).")
    options: dict[str, Any] = {}
    if resume:
        options["resume"] = resume
    if fork:
        options["fork_session"] = True
    return options


class Coach:
    """Un client SDK connecté pour toute la conversation : le CLI reste lancé entre deux messages."""

    def __init__(self, options: dict[str, Any]) -> None:
        self._client = ClaudeSDKClient(ClaudeAgentOptions(**options))
        self.session_id: str | None = None
        self._totals = dict.fromkeys(COUNTERS, 0)  # compteurs cumulés déjà comptés

    @property
    def total_cost_usd(self) -> float:
        return self._totals["cost_usd"]

    async def __aenter__(self) -> "Coach":
        await self._client.connect()
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self._client.disconnect()

    async def send(self, text: str, on_text: Callable[[str], None]) -> TurnReport:
        """Envoie un message et renvoie le rapport de CE tour.

        Utilise client.query() puis run_turn() sur client.receive_response(), qui
        s'arrête au ResultMessage du tour. Mémorise session_id.

        Attention : dans une session, total_cost_usd et model_usage sont CUMULÉS
        depuis le début de la session. Convertis les compteurs de COUNTERS en
        valeurs du tour (différence avec le cumul précédent) et mets à jour self._totals.
        """
        await self._client.query(text)
        report = await run_turn(self._client.receive_response(), on_text)
        self.session_id = report.session_id
        for name in COUNTERS:
            cumulative = getattr(report, name)
            setattr(report, name, cumulative - self._totals[name])
            self._totals[name] = cumulative
        return report
```

## Annexe B — Fichiers fournis

Les fichiers communs aux deux jours (`pyproject.toml`, `config.py`, `onus_api.py`, `analysis.py`, `cli.py`, `tests/conftest.py`, `tests/fakes.py`…) sont à l'étape 0 et dans l'Annexe B du jour 1.

### api/compare.py

```python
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
```

## Annexe C — Réponses aux questions de compréhension

Quand une réponse décrit un comportement du SDK, elle cite l'expérience ou le test qui l'a vérifié avec `claude-agent-sdk` 0.2.190 et son CLI 2.1.337.

### Mise en place

1. Le but est de tester ce que fait le SDK : permissions, hooks, appels d'outils MCP, sessions, sous-agents. Tout cela se passe dans le CLI. Un objet Python à la place de `query()` court-circuiterait le CLI, et les tests ne vérifieraient plus que ton propre code de test. Avec un faux serveur HTTP, seul le modèle est remplacé. C'est aussi pour cela que les tests prennent environ une seconde chacun : chaque test lance un vrai CLI.
2. Le CLI utiliserait ton `~/.claude` : chaque test y écrirait une session (`projects/<dossier>/<id>.jsonl`, emplacement vérifié avec `CLAUDE_CONFIG_DIR`), et `pondus sessions` les afficherait. Sans `setting_sources=[]`, il lirait aussi tes réglages.

### Étape 9

1. Avec `include_partial_messages=True`, le même texte arrive deux fois : en deltas dans les `StreamEvent`, puis en entier dans l'`AssistantMessage`. Vérifié : 4 deltas (« Un », « deux », « trois », « quatre ») puis 1 `AssistantMessage`. Lire les deux afficherait le texte en double. Les deltas permettent l'affichage au fil de l'eau.
2. Le CLI arrête la boucle. `query()` produit un `ResultMessage` avec `subtype="error_max_turns"` et `is_error=True`, puis lève `ResultError` (vérifié pour `max_turns` et pour `max_budget_usd`). Le rapport contient déjà l'information : l'exception n'apporte rien de plus et ferait planter la CLI. Toute autre exception remonte, par prudence : `query()` ne construit une `ResultError` qu'à partir du `ResultMessage` d'erreur qu'il vient de produire, donc ce cas ne devrait pas arriver, et s'il arrive, le rapport ne le décrit pas. Le rapport ne décrit pas : elle doit remonter.
3. Sans `tools`, le modèle reçoit les outils par défaut, dont `Bash`, `Write`, `Edit`, `Read`, `Task` (appelé `Agent` dans les requêtes) et `WebFetch` (liste observée dans le message `init` ; certains, comme `WebFetch`, ne sont chargés dans la requête qu'à la demande). Chaque définition d'outil coûte des tokens à chaque requête, et un coach n'a aucune raison d'exécuter des commandes. En mode par défaut, l'écriture serait refusée faute d'autorisation, mais l'étape 11 montre que certaines commandes `Bash` en lecture s'exécutent quand même.
4. Non. C'est une estimation calculée par le CLI à partir de sa table de prix (doc « cost-tracking » : « client-side estimates, not authoritative billing data »). Les prix utilisés correspondent bien à la page des tarifs (vérifié : 1 000 tokens en entrée et 50 en sortie donnent 0,000125 $ avec Haiku 5.5). La facture fait foi dans la Console.

### Étape 10

1. Le CLI valide l'entrée contre le schéma **avant** d'appeler le handler. Le modèle reçoit un résultat d'erreur, « Input validation error: 50 is greater than the maximum of 12 », et ton code n'est pas appelé. Il en va de même pour un argument manquant (« 'semaines' is a required property »). En revanche, `"4"` (une chaîne) est passé au handler : d'où le `int(...)`. Vérifié en scriptant les trois appels.
2. Non. Vérifié avec un outil qui lève `RuntimeError("kaput")` : le modèle reçoit un résultat `is_error` dont le texte est « kaput », et la boucle continue. Attraper `OnusError` donne un message utile, qui dit quoi faire (« vérifie ONUS_API_URL »), au lieu d'un message interne. Les autres exceptions sont des bugs : il vaut mieux les voir.
3. En mode de permission par défaut, un outil sans autorisation est refusé. Le modèle reçoit « Claude requested permissions to use mcp__onus__volume_hebdo, but you haven't granted it yet. » (vérifié avec `allowed_tools=[]`). Ces outils ne font que lire : les autoriser d'office est sans risque.
4. Le calcul en Python est exact et testé, et le modèle ne reçoit qu'un résumé. L'injection, elle, fait payer toutes les séances dans le prompt et confie au modèle une arithmétique de pondération où il peut se tromper. C'est une intuition, pas une mesure : « Pour aller plus loin » propose de la vérifier.

### Étape 11

1. L'ordre d'évaluation documenté place les règles allow avant le callback : un outil autorisé d'office ne passe jamais par `can_use_tool`. Le SDK le signale par un `CanUseToolShadowedWarning`, vérifié avec `allowed_tools=["mcp__onus__volume_hebdo", "Read"]` : « can_use_tool will not be invoked for: mcp__onus__volume_hebdo, Read ».
2. Parce que le callback ne voit pas tout. Vérifié : avec `Bash` disponible et un callback qui refuse tout, `ls` s'est exécuté sans que le callback soit appelé ; `cat /etc/hostname`, `touch` et `rm` sont passés par le callback. Retiré par `tools`, l'outil n'existe plus : « No such tool available: Bash » (`test_an_unavailable_tool_is_refused`).
3. Le hook, en premier (première étape de l'ordre documenté). `test_hook_denies_before_the_user_is_asked` le montre : écriture vers `.env` refusée, et `answers.questions` vide, donc l'utilisateur n'a rien eu à décider.
4. Non. Vérifié : le sous-agent intégré `general-purpose`, lancé par le coach, a tenté `Write` vers un fichier hors de `notes/`. Le modèle a reçu « PreToolUse:Write hook error: Écriture refusée : Pondus n'écrit que dans notes/. », et le fichier n'a pas été créé.

### Étape 12

1. Le coach recevrait « Async agent launched successfully » comme résultat de l'outil `Agent`. Il répondrait donc sans les chiffres, et le rapport arriverait plus tard, dans un tour suivant. Avec `query()`, on obtient deux `ResultMessage` successifs (vérifié). Le comportement avec `ClaudeSDKClient` n'a pas été testé (voir « Points non vérifiés »).
2. Parce que le CLI propose aussi ses sous-agents intégrés (`claude`, `general-purpose`, `Explore`, `Plan`…). Ils sont listés dans la requête du coach, et `general-purpose` hérite de tous ses outils, `Write` et `Edit` compris (vérifié). La règle `disallowed_tools=["Agent(general-purpose)"]` les refuse aussi (vérifié : « Agent type 'general-purpose' has been denied by permission rule »), mais il faudrait connaître et lister chaque nom. Le hook, lui, n'accepte que ce qui est prévu.
3. Dans `TurnReport`, oui, parce que `run_turn` additionne `model_usage`, qui inclut le sous-agent. `test_subagent_cost_is_in_the_total` le vérifie : deux requêtes du coach et une de l'analyste à 1 000 tokens, plus une de l'analyste à 500, soit 3 500. `ResultMessage.usage`, lui, ne compte que la boucle principale (doc « cost-tracking »).
4. Non. Son system prompt est le sien (`test_analyst_has_its_own_prompt_model_and_tools` vérifie l'absence de « Tu es Pondus »). Il ne reçoit, comme message, que le `prompt` que le coach écrit dans l'appel à `Agent`. C'est au coach de lui transmettre le contexte utile.

### Étape 13

1. Chaque appel à `query()` lance un CLI et démarre une nouvelle session, sauf avec `resume`. `ClaudeSDKClient` garde un CLI connecté et enchaîne les messages dans la même session (même `session_id` à chaque tour, vérifié). Pour `chat`, le client : pas de redémarrage du CLI entre deux messages, et une session unique.
2. Parce que `total_cost_usd` et `model_usage` sont cumulés sur la session (mesuré : 0,000125 $, puis 0,00025 $, puis 0,000375 $ pour trois tours identiques). Recopier la valeur afficherait 3 fois le coût réel au troisième tour.
3. Il inclut le coût de toute la session reprise. Mesuré : après trois tours à 0,000125 $, le premier tour après `resume` annonçait 0,0005 $ cumulés. `Coach` part de zéro et affiche donc 0,0005 $ pour ce tour au lieu de 0,000125 $. Pour corriger, il faudrait connaître le cumul de la session avant la reprise, par exemple en le gardant à la fin de la session précédente.
4. Les tests définissent `CLAUDE_CONFIG_DIR` vers un dossier temporaire (fixture `isolated_env`) : leurs sessions sont écrites là, puis effacées. `pondus sessions` lit ton répertoire réel et le dossier courant.

### Étape 14

1. Le CLI, avant de terminer le tour. Il valide l'appel `StructuredOutput` contre le schéma, bornes comprises, et renvoie l'erreur au modèle (« /seances/0/duree_min: must be <= 120 »), qui réessaie. `test_invalid_output_is_sent_back_to_the_model_then_corrected` le vérifie. `parse_plan` revalide ensuite avec Pydantic.
2. Parce que le CLI termine le tour dès qu'il a une sortie structurée valide, sans rappeler le modèle (vérifié : une réponse scriptée après le `StructuredOutput` n'est jamais demandée).
3. Après 5 sorties invalides (version testée), le `ResultMessage` a `subtype="error_max_structured_output_retries"` et `is_error=True`. `parse_plan` lève `PlanError`, et la CLI affiche « Plan inutilisable » avec un code de sortie 1.

### Étape 15

1. Par exemple : l'historique (`Conversation`, étape 1 ; sessions du CLI, étape 13), la boucle d'outils (`run_agent`, étape 2 ; fournie, étape 9), le cache (`with_cache`, étape 5 ; placé par le CLI), le coût (`cost_usd`, étape 5 ; `total_cost_usd`, étape 13), les erreurs (`robust_ask`, étape 7 ; gérées par le CLI).
2. (a) API Messages, en traitement par lots : une tâche bien définie, non urgente, à moitié prix. (b) Claude Agent SDK (ou Claude Code) : lire, écrire, exécuter, avec permissions et hooks, c'est ce qu'il fournit. (c) Claude Managed Agents : l'agent et son bac à sable sont hébergés par Anthropic.
3. Oui : le budget est comparé à une *estimation*, après chaque requête. La doc prévient : « The estimate can pass this value, so leave headroom », et l'expérience citée dans le tableau des leviers l'a montré (budget 0,02 $, arrêt à 0,021 $). Au jour 1, il faudrait cumuler `cost_usd` de chaque réponse dans `run_agent` et arrêter la boucle quand le cumul dépasse le budget, avec le même dépassement possible d'une requête.

## Vérifications effectuées

Vérifié le 8 décembre 2026, sous Linux, avec Python 3.13 et uv 0.13.13.

**Versions installées par `uv sync` :** `claude-agent-sdk` 0.2.190, qui embarque le CLI Claude Code 2.1.337 ; `anthropic` 2.18.0 ; `anyio` 4.16.0 ; `httpx` 0.29.0 ; `pydantic` 2.14.4 ; `pytest` 9.2.0 ; `typer` 0.29.3.

**Reconstruction à partir des documents seuls**, revérifiée le 9 décembre 2026 après la réorganisation des deux jours. Un script extrait chaque bloc de code dont la première ligne indique un chemin, reconstruit le projet à partir des deux documents, puis teste chaque squelette seul, avec les solutions des autres étapes :

| Vérification | Résultat |
| --- | --- |
| Projet reconstruit (solutions) | Identique, fichier par fichier, au projet de référence ; 85 OK, 2 ignorés (captures absentes), 2 exclus (`live`) |
| Étape 9, squelette de `agent.py` | 7/7 en échec sur `NotImplementedError`, puis 7/7 |
| Étape 10, squelette de `tools.py` | 6/7 en échec, puis 7/7 |
| Étape 11, squelette de `guards.py` | 6/6 en échec, puis 6/6 |
| Étape 12, lecture guidée de `analyst.py` | 6/6 dès le fichier recopié |
| Étape 13, squelette de `coach.py` | 6/6 en échec, puis 6/6 |
| Étape 14, lecture guidée de `plan.py` | 4/4 dès le fichier recopié |
| Étape 15 | 1/1 (le test `live` n'a pas été exécuté) |

**Expériences sur le SDK**, avec le vrai CLI et le faux modèle, à l'origine des affirmations marquées « vérifié » ou « observé » :

- requêtes envoyées par défaut, avec `system_prompt`, avec `tools=[]` et avec `effort` : prompt minimal, liste des outils, `output_config.effort`, réflexion adaptative demandée ;
- streaming : 4 deltas puis 1 `AssistantMessage` ;
- `max_turns` et `max_budget_usd` : `ResultMessage` en erreur, puis `ResultError` ; budget 0,02 $ dépassé à 0,021 $ ;
- permissions : `allowed_tools` qui masque `can_use_tool`, `ls` approuvé seul, `cat`/`touch`/`rm` soumis au callback, refus en mode `default` et `dontAsk` ;
- outils MCP : validation du schéma avant le handler, exception non rattrapée renvoyée au modèle ;
- sous-agents : exécution en arrière-plan par défaut, sans effet de `background=False`, effet de `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`, outils hérités par `general-purpose`, hook appliqué dans le sous-agent, refus par `Agent(general-purpose)` ;
- sessions : reprise, fork, emplacement des fichiers, `list_sessions` et `CLAUDE_CONFIG_DIR`, cumul de `total_cost_usd` et `model_usage` ;
- sortie structurée : `$ref` résolus, validation des bornes, fin du tour après sortie valide, 5 essais avant `error_max_structured_output_retries` ;
- requête de titre de session et son effet sur le coût ;
- prix utilisés par le CLI, comparés à la page des tarifs.

**API Hevy réelle** (lecture seule, gratuite) : forme des séances, des séries et des modèles d'exercice, et ordre du plus récent au plus ancien, vérifiés sur une capture. `test_fake_api_only_uses_real_fields` passe contre cette capture.

**Aucun appel au vrai modèle n'a été fait** : pas de clé Anthropic au moment de la rédaction. Tout ce qui en dépend est listé ci-dessous.

## Points non vérifiés

| Point | Source actuelle | Comment vérifier |
| --- | --- | --- |
| Comportement du vrai modèle : appelle-t-il les bons outils, délègue-t-il à l'analyste, respecte-t-il « n'invente jamais de cible » ? | Les scénarios des tests sont écrits à la main | `uv run --env-file .env pytest -m live`, puis les essais réels des étapes 9 à 14 |
| Le vrai flux SSE n'a pas de champ que le faux modèle ignorerait mal, et inversement | `test_fake_stream_is_valid_for_the_official_sdk` (parseur officiel) uniquement | `python -m scripts.capture_sse`, puis `test_fake_stream_only_uses_real_fields` |
| Haiku 5.5 produit-il des blocs de réflexion ? | Le CLI envoie `thinking: {"type": "adaptive"}` pour Haiku (observé) ; la réponse du modèle n'a pas été observée | Afficher les `ThinkingBlock` lors d'un `pondus ask` réel |
| `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` supprime la requête de titre de session | Observé ; la doc des variables ne cite pas le titre | Relire la [doc des variables](https://code.claude.com/docs/en/env-vars) à chaque mise à jour ; `test_no_extra_request_to_name_the_session` le détecte |
| `total_cost_usd` et `model_usage` cumulés sur une session | Observé ; non trouvé dans la [doc du suivi des coûts](https://code.claude.com/docs/en/agent-sdk/cost-tracking.md) | `test_reports_are_per_turn_although_the_sdk_counts_cumulatively` |
| Règles exactes d'approbation automatique des commandes `Bash` en lecture | Observé pour `ls` ; règles non lues | [Doc des permissions](https://code.claude.com/docs/en/agent-sdk/permissions.md) |
| Nombre d'essais de sortie structurée (5) | Observé dans la version testée | Script de l'expérience, ou doc des sorties structurées |
| Sous-agent en arrière-plan avec `ClaudeSDKClient` | Non testé : Pondus désactive l'arrière-plan | Retirer la variable et scripter le scénario dans `test_etape13.py` |
| Sans `ANTHROPIC_API_KEY`, le CLI utiliserait-il d'autres identifiants (connexion Claude Code) ? | Non testé ; `require_api_key()` l'empêche | Doc [authentification](https://code.claude.com/docs/en/agent-sdk/quickstart.md) |
| Entrées du CHANGELOG entre 0.2.179 et 0.2.190 | Seules les entrées jusqu'à 0.2.178 ont été lues | [CHANGELOG](https://github.com/anthropics/claude-agent-sdk-python/blob/main/CHANGELOG.md) |
| Identifiants `claude-haiku-5-5` et `claude-sonnet-5-5` acceptés par la vraie API | Reconnus par la table de prix du CLI (`canonicalModel`) ; la page des tarifs donne les noms d'affichage | Premier `pondus ask` réel |

## Sources

**Sources primaires**

- Code source du paquet installé `claude-agent-sdk` 0.2.190 : `types.py` (`ClaudeAgentOptions`, `AgentDefinition`, `_configure_can_use_tool`, `McpStdioServerConfig`), `_internal/transport/subprocess_cli.py` (environnement transmis au CLI), `client.py` (`receive_response`), `_bundled/claude.version` (CLI 2.1.337).
- Requêtes réelles du CLI 2.1.337, capturées par le faux modèle (voir « Vérifications effectuées »).
- Documentation du Claude Agent SDK, lue le 8 décembre 2026 :
  [overview](https://code.claude.com/docs/en/agent-sdk/overview.md),
  [quickstart](https://code.claude.com/docs/en/agent-sdk/quickstart.md),
  [migration guide](https://code.claude.com/docs/en/agent-sdk/migration-guide.md),
  [référence Python](https://code.claude.com/docs/en/agent-sdk/python.md),
  [permissions](https://code.claude.com/docs/en/agent-sdk/permissions.md),
  [hooks](https://code.claude.com/docs/en/agent-sdk/hooks.md),
  [custom tools](https://code.claude.com/docs/en/agent-sdk/custom-tools.md),
  [subagents](https://code.claude.com/docs/en/agent-sdk/subagents.md),
  [sessions](https://code.claude.com/docs/en/agent-sdk/sessions.md),
  [structured outputs](https://code.claude.com/docs/en/agent-sdk/structured-outputs.md),
  [cost tracking](https://code.claude.com/docs/en/agent-sdk/cost-tracking.md),
  [streaming output](https://code.claude.com/docs/en/agent-sdk/streaming-output.md).
- Documentation de Claude Code : [variables d'environnement](https://code.claude.com/docs/en/env-vars) (`ANTHROPIC_BASE_URL`, `CLAUDE_CONFIG_DIR`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`, `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS`).
- [CHANGELOG du SDK Python](https://github.com/anthropics/claude-agent-sdk-python/blob/main/CHANGELOG.md), jusqu'à 0.2.178.
- [Tarifs de l'API](https://platform.claude.com/docs/en/about-claude/pricing), lus le 8 décembre 2026.
- API Hevy : réponses réelles de `/v1/workouts` et `/v1/exercise_templates`.

**Sources secondaires**

- Le tuto Onus du 8 décembre 2026 : client HTTP, calcul du volume, format des tests.
- Le jour 1 de ce parcours (API Messages) : faux modèle, outils, juge, comparaison.

**Connaissances générales, documentation non consultée pour ce tuto** : uv, pytest et son plugin anyio, Typer, Rich. Leur comportement est couvert par l'exécution des tests, pas par une lecture de leur documentation.
