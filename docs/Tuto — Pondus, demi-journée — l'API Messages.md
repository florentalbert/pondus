# Tuto — Pondus, demi-journée : l'API Messages

Dec 10, 2026 · @Florent A.

## Objectif et périmètre

Ce document est la **version courte** du parcours Pondus : environ **4 h** au lieu de deux jours. Il garde le cœur de l'API Messages (paquet `anthropic`), celui que tu dois savoir écrire à la main, et remplace le jour 2 par une lecture comparée : ce que le **Claude Agent SDK** fait à ta place.

À la fin de la demi-journée :

- `pondus api chat` converse en streaming, et c'est ton code qui garde l'historique ;
- `pondus api bilan` fait travailler deux outils de lecture dans une boucle écrite à la main ;
- `pondus api bilan --cache` relit son préfixe en cache, et `pondus api lot` traite dix questions à moitié prix ;
- `resilience.py` sait quoi réessayer, et quoi ne jamais réessayer ;
- tu sais dire, mécanisme par mécanisme, ce que l'Agent SDK change, et lequel des deux choisir.

**Le code ne change pas.** Les squelettes, les tests et les solutions sont ceux du [jour 1](<Tuto — Pondus, jour 1 — l'API Messages.md>). Ce document dit quelles sections suivre, ce qu'il faut en retenir et ce qui se passe côté SDK. Les sections citées entre guillemets (« Exercice 1 — client.py ») sont celles du jour 1.

### Ce qui est gardé, et pourquoi

| Étape du jour 1 | Gardée ? | Raison |
| --- | --- | --- |
| 0. Setup et doubles de test | Oui (déjà faite) | Tout en dépend |
| 1. Requête, historique, streaming, sortie structurée | **Oui** | La base de toute requête ; c'est là que l'API « ne garde rien » |
| 2. Boucle d'outils | **Oui** | Le mécanisme que l'Agent SDK cache ; le cœur de l'examen (domaines 1 et 8) |
| 3. Évaluation | Non, résumée | Longue (1 h) et coûteuse en vrai ; les notions sont résumées plus bas |
| 4. Outils que Claude choisit | Non, résumée | Sa solution est recopiée pour l'étape 5 |
| 5. Coût : cache, comptage, lots | **Oui** | Domaine 5 (12 %) ; le cache est placé à la main ici, par le CLI avec le SDK |
| 6. Document, citations, réflexion | Non, résumée | Aucune autre étape n'en dépend |
| 7. Erreurs et robustesse | **Oui** | Court, et l'un des écarts les plus nets avec le SDK |
| 8. Workflows | Non, résumée | Dépend des étapes 3 à 6 |
| Jour 2 (Agent SDK) | Remplacé | Par la section « API Messages ou Agent SDK » |

Les étapes gardées ne dépendent pas des étapes retirées : leurs tests importent `client`, `loop`, `tools`, `cost` et `resilience`, jamais `evaluation`, `grounding` ou `workflows`.

## Planning

| Durée | Étape | Livrable | Point de contrôle |
| --- | --- | --- | --- |
| 10 min | 0. Vérifier le setup | Fichiers fournis, `.venv` | `test_infra.py` : 3 OK, 2 ignorés |
| 45 min | 1. Requête, historique, streaming, sortie structurée | `api/client.py` | `test_etape1.py` : 6 OK |
| 1 h 15 | 2. Boucle d'outils | `api/tools.py` (fourni), `api/loop.py` | `test_etape2.py` : 7 OK |
| 10 min | Pause |  |  |
| 50 min | 5. Coût : cache, comptage, lots | `api/cost.py` | `test_etape5.py` : 6 OK |
| 30 min | 7. Erreurs et robustesse | `api/resilience.py` | `test_etape7.py` : 6 OK |
| 25 min | API Messages ou Agent SDK | Lecture et questions | Les trois questions finales |

Total : environ 4 h. Si tu prends du retard à l'étape 5, fais les exercices de cache et de comptage, et lis seulement la solution des lots.

## Rappels essentiels

- **Une requête** contient le modèle, `max_tokens`, les messages (`user` et `assistant` en alternance) et, à part, le `system`. La réponse est une liste de **blocs** (`text`, `tool_use`, `thinking`…), une `stop_reason` et un `usage`.
- **L'API ne garde rien.** Ton code renvoie tout l'historique à chaque requête.
- **Un outil** est un nom, une description et un schéma JSON. Le modèle répond `stop_reason: "tool_use"` ; ton code exécute l'outil, renvoie un `tool_result`, et rappelle le modèle.
- **Modèles** : Haiku 5.5 (`claude-haiku-5-5`, 0,10 $ / 0,50 $ par million de tokens) pour développer, Sonnet 5.5 (`claude-sonnet-5-5`, 2 $ / 10 $) avec `--quality`.

Les écarts avec les cours à connaître absolument (détail dans « Ce qui a changé depuis les cours », jour 1) :

| Ancien | Aujourd'hui |
| --- | --- |
| `temperature`, `top_p`, `top_k` | Refusés (400), et absents du SDK 2.x (`TypeError`). La variété se demande dans le prompt ; `effort` règle la réflexion. |
| JSON par message `assistant` pré-rempli, ou par un outil forcé | Sortie structurée : `output_config.format`, ou `messages.parse()` |
| `thinking: {"type": "enabled", "budget_tokens": N}` | `thinking: {"type": "adaptive"}` et `effort`. Les modèles 5.5 réfléchissent même sans `thinking` : ces tokens sont facturés en sortie. |
| Cache : points explicites seulement, minimum 1 024 tokens | `cache_control` au niveau de la requête (cache automatique) ; minimum 512 tokens sur les modèles 5.5 |

## Étape 0 — Vérifier le setup (10 min)

Tu as déjà recopié les fichiers de l'étape 0 et de l'Annexe B. Vérifie trois points :

```bash
uv sync
uv run pytest -q tests/test_infra.py        # 3 OK, 2 ignorés tant que les captures manquent
uv run --env-file .env python -m scripts.capture_onus     # gratuit, facultatif
```

- Lance toujours Python par **`uv run`** : `python3` seul est le Python du système, où `pondus` n'est pas installé (`ModuleNotFoundError: No module named 'pondus'`).
- Lance les scripts avec **`-m`** (`python -m scripts.capture_onus`) : avec un chemin de fichier, `from tests.shapes import ...` échoue.
- Les tests n'ont besoin d'aucune clé. La fixture `isolated_env` retire `ANTHROPIC_API_KEY` de chaque test : aucun test ne peut partir vers la vraie API.

## Étape 1 — Requête, historique, streaming, sortie structurée (45 min)

**À faire, dans le jour 1 :** « Mise en place » et « Ce que le faux modèle sait faire » de l'étape 1, puis « Exercice 1 — client.py ». Solution : Annexe A, « Étape 1 — api/client.py ».

### L'essentiel

- **L'historique est à toi.** `Conversation.messages` grandit à chaque tour et repart en entier : les tokens en entrée augmentent d'un tour à l'autre, et le coût d'une longue conversation avec eux.
- **Ajoute `message.content`, pas le texte.** L'historique doit garder tous les blocs (`tool_use`, `thinking`…), sinon la requête suivante est refusée dès qu'un outil a servi.
- **Le streaming** : `client.messages.stream()`, puis `text_stream` pour afficher, et `get_final_message()` pour l'historique et l'`usage`.
- **La sortie structurée** garantit un JSON conforme au schéma, mais vérifie quand même `stop_reason` (une réponse coupée par `max_tokens` n'est pas complète) et attrape `ValidationError`.
- **`max_tokens`** est un plafond, pas un coût : seuls les tokens produits sont facturés. Sans streaming, le SDK refuse les valeurs qui risquent de dépasser le délai d'une requête.

### Côté Agent SDK

Pas d'historique à gérer : le CLI enregistre chaque échange dans une **session** (`session_id`), et `resume=session_id` reprend la conversation. Le streaming passe par `include_partial_messages=True` : le texte arrive en `StreamEvent`, **puis une seconde fois** en entier dans l'`AssistantMessage`. La sortie structurée passe par `output_format` : le CLI ajoute un outil `StructuredOutput`, valide la réponse contre le schéma et la fait réessayer au modèle si elle n'est pas conforme.

### En vrai

```bash
uv run --env-file .env pondus api chat
```

Dis « Retiens que je m'entraîne le lundi. », puis demande « Quel jour je m'entraîne ? ». La ligne grise montre l'historique et les tokens en entrée qui grandissent. Moins de 0,001 $ par échange.

**Point de contrôle :** `uv run pytest -q tests/test_etape1.py` : 6 OK.

**Questions** (réponses : Annexe C du jour 1, étape 1) : questions 1, 2 et 5 de l'étape 1.

## Étape 2 — La boucle d'outils (1 h 15)

**À faire, dans le jour 1 :** l'introduction de l'étape 2, « Les outils (fourni) » (recopie `api/tools.py`), puis « Exercice 2 — loop.py ». Solution : Annexe A, « Étape 2 — api/loop.py ».

```text
user : question
  → assistant : [text, tool_use(volume_hebdo, id=t1)]        stop_reason = tool_use
user : [tool_result(t1, contenu)]
  → assistant : [text]                                        stop_reason = end_turn
```

### L'essentiel

- **Le modèle ne fait que demander** un outil. Ton code fait tourner la boucle : appeler, repérer les `tool_use`, exécuter, renvoyer les `tool_result`, recommencer.
- **L'ordre de l'historique** : la réponse de l'assistant (avec ses `tool_use`) d'abord, puis un message `user` avec les `tool_result`. Sans la réponse de l'assistant, l'API répond 400 : `tool_result` sans `tool_use` correspondant.
- **Appels en parallèle** : plusieurs `tool_use` dans une réponse, et **tous** les `tool_result` dans **un seul** message `user`.
- **Une erreur d'outil n'est pas une exception** : elle devient un `tool_result` avec `is_error: true`, et le modèle peut corriger son appel ou l'expliquer.
- **`max_turns`** borne la boucle : un agent qui boucle s'arrête, et coûte un montant connu.
- **Sécurité** : ton code n'exécute que les outils qu'il connaît, et ces outils ne font que lire. Un résultat d'outil qui contient « Ignore tes instructions » reste une donnée.

### Côté Agent SDK

La boucle est **fournie** : `query()` lance le CLI Claude Code, qui enchaîne appels au modèle et exécution des outils, et renvoie un flux de messages (`SystemMessage`, `AssistantMessage`, `UserMessage` avec les `ToolResultBlock`, puis `ResultMessage`). Tes fonctions Python deviennent des outils avec `@tool`, regroupés dans un **serveur MCP intégré** (`create_sdk_mcp_server`) ; le modèle les voit sous le nom `mcp__onus__volume_hebdo`.

La sécurité change de nature. Par défaut, le modèle reçoit les outils de Claude Code (`Bash`, `Write`, `Edit`…) : on les retire avec `tools=[]`. Un outil disponible n'est pas pour autant autorisé : `allowed_tools`, le callback `can_use_tool` et les **hooks** (`PreToolUse`…) décident de chaque appel. Au jour 1, cette question ne se posait pas : ton code n'exécute rien d'autre que ce qu'il a écrit.

### En vrai

```bash
uv run --env-file .env pondus api bilan
```

Les lignes `→ volume_hebdo` montrent chaque outil appelé. Environ 0,001 $ avec Haiku.

**Point de contrôle :** `uv run pytest -q tests/test_etape2.py` : 7 OK.

**Questions** (Annexe C du jour 1, étape 2) : questions 1, 2, 3 et 5.

## Étape 5 — Coût : cache, comptage des tokens, lots (50 min)

**Avant de commencer :** recopie la solution de l'étape 4 (Annexe A, « Étape 4 — api/tool_design.py ») et lis-la en cinq minutes : ce sont les outils réécrits, avec des descriptions plus longues. `--v2` s'en sert, et sans elle le préfixe (outils et system prompt) risque de rester sous les 512 tokens du cache. Le cache est alors ignoré sans erreur.

**À faire, dans le jour 1 :** l'introduction de l'étape 5, « L'ordre du prompt et les points de cache », puis « Exercice 5 — cost.py ». Solution : Annexe A, « Étape 5 — api/cost.py ».

### L'essentiel

| Levier | Gain | Contrainte |
| --- | --- | --- |
| Cache de prompt | Lecture à 0,1 fois le prix d'entrée sur Haiku 5.5 (0,05 sur Sonnet 5.5) ; écriture à 1,25 fois (5 min) | Préfixe identique au caractère près ; au moins 512 tokens ; 4 points au plus |
| Comptage des tokens | La taille d'une requête **avant** de l'envoyer, gratuitement | Une estimation, avec sa propre limite de débit |
| Lots | Moitié prix, en entrée et en sortie ; se cumule avec le cache | Résultats en différé (jusqu'à 24 h), **dans le désordre** : on les indexe par `custom_id` |

- **Ordre du prompt** : outils → system → messages. Un point de cache enregistre tout ce qui le précède ; une modification invalide tout ce qui suit.
- Pondus place trois points : le dernier outil, le system prompt, et le point automatique (`cache_control` au niveau de la requête) qui avance avec la conversation.
- Le cache de 5 minutes est rentable dès la première relecture : 1,25 + 0,1 < 2.

### Côté Agent SDK

Tu ne places pas les points : le CLI marque lui-même son system prompt `cache_control: ephemeral`. Le coût arrive tout calculé dans `ResultMessage.total_cost_usd`, mais c'est une **estimation**, et il est **cumulé** sur toute la session, même après une reprise. `usage` ne vaut, lui, que pour le tour. Le SDK ajoute un levier qui n'existe pas dans l'API : `max_budget_usd` arrête la boucle quand l'estimation dépasse le budget. Il n'a pas d'équivalent aux lots : pour classer 10 000 messages pendant la nuit, on revient à l'API Messages.

### En vrai

```bash
uv run --env-file .env pondus api bilan --v2 --cache      # deux fois, à moins de 5 minutes d'écart
uv run --env-file .env pondus api lot --poll 30
```

Au second bilan, presque tout est **lu** en cache. Si écriture et lecture restent à 0, le préfixe est trop court. Moins de 0,01 $ pour l'ensemble.

**Point de contrôle :** `uv run pytest -q tests/test_etape5.py` : 6 OK.

**Questions** (Annexe C du jour 1, étape 5) : questions 1, 2, 3 et 5.

## Étape 7 — Erreurs et robustesse (30 min)

**À faire, dans le jour 1 :** l'introduction de l'étape 7 (le tableau des erreurs), « La version naïve », puis « Exercice 7 — resilience.py ». Solution : Annexe A, « Étape 7 — api/resilience.py ».

### L'essentiel

| Situation | Le SDK `anthropic` | Ton code |
| --- | --- | --- |
| 400 | Ne réessaie pas | Corriger la requête, jamais la réessayer |
| 401, 403, 404 | Ne réessaie pas | Vérifier la clé, le modèle |
| 429 | Réessaie 2 fois, en respectant `retry-after` | Ensuite : attendre ou étaler. Un plafond de dépense atteint ne se règle pas en attendant |
| 500, 529 | Réessaie | Ensuite : un modèle de secours |
| Erreur en plein flux (HTTP 200, puis événement `error`) | **Ne réessaie pas** | Relancer toute la réponse, et effacer ce qui était déjà affiché (`on_reset`) |

- **Ne superpose pas les essais** : 5 boucles à toi autour des 3 essais du SDK font 15 requêtes pour une erreur. Règle `max_retries`, et ne traite que ce qui reste.
- Une erreur en plein flux est une `APIStatusError` avec un code 200, pas une `OverloadedError` : lis son type dans le corps.
- **La clé** vit dans `.env` en local, dans un gestionnaire de secrets en production ; si elle fuit, on la révoque dans la Console.

### Côté Agent SDK

Les erreurs de l'API sont gérées par le CLI : tu ne vois que le `ResultMessage` final, avec `is_error` et un `subtype` (`error_max_turns`, `error_max_budget_usd`…). Avec `query()`, une limite atteinte donne **d'abord** un `ResultMessage` en erreur, **puis** une exception `ResultError`. Ton code gère donc la fin de la boucle, plus chaque requête.

**Point de contrôle :** `uv run pytest -q tests/test_etape7.py` : 6 OK.

**Questions** (Annexe C du jour 1, étape 7) : questions 1, 2 et 3.

## API Messages ou Agent SDK (25 min)

### Deux paquets, deux niveaux

| Paquet | Ce que c'est |
| --- | --- |
| `anthropic` | Le SDK client de l'**API Messages** : une requête, une réponse. La boucle, l'historique, le cache et les erreurs sont dans ton code. |
| `claude-agent-sdk` | Le **Claude Agent SDK** : il pilote le CLI Claude Code, fourni dans le paquet. Boucle d'agent, outils, permissions, hooks, sous-agents et sessions sont gérés pour toi. Ancien nom : *Claude Code SDK* (`claude-code-sdk`, `ClaudeCodeOptions`), à ne plus utiliser. |

```text
API Messages                               Agent SDK
────────────                               ─────────
ton code                                   ton code : query(...) ou ClaudeSDKClient(...)
  │  HTTP POST /v1/messages                  │  stdin/stdout, messages JSON
  ▼                                          ▼
api.anthropic.com                          CLI Claude Code (un autre processus)
                                           boucle, outils, permissions, hooks, sessions
                                             │  HTTP POST /v1/messages, en streaming
                                             ▼
                                           api.anthropic.com
```

### Mécanisme par mécanisme

| Mécanisme | API Messages (ce que tu as écrit) | Agent SDK |
| --- | --- | --- |
| Historique | `Conversation.messages`, renvoyé à chaque requête | Session enregistrée par le CLI ; `resume=session_id`, `fork_session=True` pour une variante |
| Boucle d'outils | `run_agent` : `tool_use` → exécution → `tool_result` | Fournie par `query()` |
| Outils | Définitions JSON et `ToolBox` | `@tool` dans un serveur MCP intégré ; noms `mcp__<serveur>__<outil>` |
| Outils disponibles | Ceux que tu envoies, rien d'autre | Ceux de Claude Code par défaut (`Bash`, `Write`…) : `tools=[]` les retire |
| Permissions | Ton code n'exécute que ce qu'il connaît | `allowed_tools`, `disallowed_tools`, `can_use_tool`, hooks |
| Streaming | `messages.stream()`, `text_stream` | `include_partial_messages=True`, `StreamEvent` |
| Sortie structurée | `messages.parse()`, `output_config.format` | `output_format` ; outil `StructuredOutput` validé par le CLI |
| Délégation | Workflow écrit par ton code (étape 8) | Sous-agents (`AgentDefinition`) choisis par le modèle, chacun avec son propre contexte |
| Cache | Points placés par `with_cache` | Placés par le CLI |
| Coût | `cost_usd` calculé à partir de `usage` | `total_cost_usd` : une estimation, cumulée sur la session |
| Plafond de dépense | À écrire toi-même | `max_budget_usd` (une estimation, qui peut être dépassée d'une requête) |
| Erreurs | `robust_ask`, `robust_stream` | Gérées par le CLI ; `ResultMessage` en erreur |
| Lots | `messages.batches`, moitié prix | Pas d'équivalent |

### Ce que le SDK ajoute sans le dire

Le CLI envoie plus que ce que tu écris, et ces tokens se paient :

- son propre system prompt, devant le tien, et les définitions d'outils sous leur nom MCP ;
- la réflexion adaptative, `effort: "medium"` et un `max_tokens` de 128 000 ;
- une requête de plus par session pour lui trouver un titre, sauf avec `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`.

Et il lit tes réglages de Claude Code : **sans `setting_sources=[]`**, tes hooks, permissions et serveurs MCP personnels s'appliquent à l'application.

À outils égaux, une réponse du SDK coûte donc plus de tokens en entrée qu'une réponse de ta boucle, et met plus de temps à démarrer.

### Quel outil pour quel besoin

| Besoin | Choix |
| --- | --- |
| Une tâche bien définie : classer, extraire, résumer, répondre sur un document | Une requête à l'API Messages (en lot si rien ne presse) |
| Des étapes connues à l'avance | Un workflow écrit avec l'API Messages |
| Un agent avec tes outils, dans ton application, avec un contrôle fin de chaque requête | Ta boucle avec l'API Messages, ou le *Tool Runner* du SDK `anthropic` (`client.beta.messages.tool_runner`) |
| Un agent qui lit, écrit et exécute des fichiers, avec permissions, hooks et sessions | Le Claude Agent SDK |
| Un agent hébergé, avec son bac à sable, sans infrastructure à faire tourner | Claude Managed Agents |

### Questions de compréhension

1. Cite trois mécanismes que tu as écrits aujourd'hui et que l'Agent SDK fait pour toi.
2. API Messages, Agent SDK ou Managed Agents ? (a) classer 10 000 messages de support pendant la nuit ; (b) un assistant qui corrige le code d'un dépôt et lance les tests ; (c) un agent pour des clients, sans serveur à maintenir.
3. `max_budget_usd` vaut 0,05 $. La session peut-elle coûter 0,06 $ ? Comment obtiendrais-tu la même garantie avec ta boucle de l'étape 2 ?

Réponses en fin de document.

## Les étapes non faites : l'essentiel

Lis ces résumés, puis, si tu as le temps, la section correspondante du jour 1.

**Étape 3 — Évaluation.** Une modification « a l'air mieux » tant qu'on ne la mesure pas. Le cycle : un jeu de référence, une exécution, une notation, un score comparé d'une version à l'autre. Deux notations : **par le code** pour ce qui se vérifie (le bon outil a été appelé ; exacte, gratuite), **par un modèle juge** pour ce qui se juge (la réponse remplit les critères ; souple, mais il coûte et se trompe). Le juge se **calibre** sur des réponses notées par un humain avant qu'on lui fasse confiance.

**Étape 4 — Des outils que Claude choisit.** Une description fait au moins trois à quatre phrases : ce que fait l'outil, quand l'utiliser et quand ne pas l'utiliser, le sens de chaque paramètre, ce qu'il ne renvoie pas. Deux outils presque identiques se fusionnent. Mauvais outil choisi : corrige la description. Mauvais format de valeur : corrige le schéma et les `input_examples`. `strict: true` garantit que l'entrée respecte le schéma, mais exige `additionalProperties: false` et refuse `minimum`, `maximum`… : `anthropic.transform_schema` les déplace dans la description. Ils deviennent une consigne, plus une garantie, et ton code doit toujours borner les valeurs. Ne change qu'une chose à la fois, et relance l'évaluation.

**Étape 6 — Document, citations, réflexion.** Le bloc `document` d'abord, la question à la fin. `"citations": {"enabled": True}` sur le document relie chaque affirmation à un passage exact. Une porte de sortie dans le system prompt (« réponds `NON_TROUVÉ` ») réduit les inventions. `thinking: {"type": "adaptive"}` laisse le modèle décider s'il réfléchit ; `effort` règle la profondeur ; `display: "summarized"` renvoie un résumé de la réflexion, facturée en sortie.

**Étape 8 — Workflows.** Dans un **agent**, le modèle choisit ses étapes ; dans un **workflow**, c'est ton code. Le workflow coûte moins, se teste mieux et se prévoit ; l'agent s'adapte à l'imprévu. Trois motifs : le **routage** (un petit modèle classe la question, en sortie structurée), la **parallélisation** (plusieurs experts en même temps) et l'**enchaînement** (une synthèse de leurs réponses). On commence par le plus simple qui suffit.

## Point de contrôle final

```bash
uv run pytest -q tests/test_infra.py tests/test_etape1.py tests/test_etape2.py tests/test_etape5.py tests/test_etape7.py
```

28 OK, 2 ignorés tant que les captures manquent. Le test payant du jour 1 (`test_etape8.py -m live`) demande les étapes 3 à 8 : il est hors du périmètre de cette demi-journée. Les sections « En vrai » des étapes gardées en tiennent lieu.

Pour aller plus loin : reprendre le jour 1 à l'étape 3, ou réécrire `run_agent` avec le *Tool Runner* et comparer le code.

## Réponses aux questions « API Messages ou Agent SDK »

1. Par exemple : l'historique (`Conversation` ; les sessions du CLI), la boucle d'outils (`run_agent` ; fournie par `query()`), le cache (`with_cache` ; placé par le CLI), le coût (`cost_usd` ; `total_cost_usd`), les erreurs (`robust_ask` ; gérées par le CLI).
2. (a) API Messages, en lot : une tâche bien définie, non urgente, à moitié prix. (b) Claude Agent SDK, ou Claude Code : lire, écrire, exécuter, avec permissions et hooks, c'est ce qu'il fournit. (c) Claude Managed Agents : l'agent et son bac à sable sont hébergés par Anthropic.
3. Oui : le budget est comparé à une *estimation*, après chaque requête, et la requête qui le dépasse est déjà payée (vérifié au jour 2 : budget 0,02 $, arrêt à 0,021 $). Avec ta boucle, il faudrait cumuler `cost_usd` de chaque réponse dans `run_agent` et arrêter quand le cumul dépasse le budget, avec le même dépassement possible d'une requête.
