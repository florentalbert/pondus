# tests/fakes.py
"""Doubles de test : un faux modèle (API Messages) et une fausse API d'entraînement.

Les deux sont de vrais serveurs HTTP locaux. Le vrai CLI Claude Code (embarqué
dans le SDK) et le vrai client httpx leur parlent comme aux vrais services :
seules les réponses sont écrites à l'avance.
"""
import itertools
import json
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

_ids = itertools.count(1)


# --- Faux modèle -------------------------------------------------------------

def text(value: str) -> dict:
    """Bloc de texte d'une réponse scriptée."""
    return {"type": "text", "text": value}


def tool_use(name: str, input: dict) -> dict:
    """Bloc d'appel d'outil d'une réponse scriptée."""
    return {"type": "tool_use", "id": f"toolu_fake_{next(_ids)}", "name": name, "input": input}


def thinking(summary: str) -> dict:
    """Bloc de réflexion d'une réponse scriptée (résumé, comme avec display="summarized")."""
    return {"type": "thinking", "thinking": summary, "signature": "sig_fake"}


def cited(value: str, cited_text: str, start: int, end: int, title: str = "Programme") -> dict:
    """Bloc de texte qui cite un passage d'un document texte (citation char_location)."""
    return {"type": "text", "text": value, "citations": [{
        "type": "char_location", "cited_text": cited_text, "document_index": 0, "document_title": title,
        "start_char_index": start, "end_char_index": end}]}


def _usage(input_tokens: int, output_tokens: int, cache_read: int, cache_write: int) -> dict:
    usage = {"input_tokens": input_tokens, "output_tokens": output_tokens}
    if cache_read or cache_write:
        usage |= {"cache_read_input_tokens": cache_read, "cache_creation_input_tokens": cache_write}
    return usage


def _stop_reason(blocks: list[dict], forced: str | None) -> str:
    return forced or ("tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn")


def message_json(blocks: list[dict], model: str, input_tokens: int, output_tokens: int,
                 cache_read: int = 0, cache_write: int = 0, stop_reason: str | None = None) -> dict:
    """Une réponse complète, non streamée, de l'API Messages."""
    return {"id": f"msg_fake_{next(_ids)}", "type": "message", "role": "assistant", "model": model,
            "content": blocks, "stop_reason": _stop_reason(blocks, stop_reason), "stop_sequence": None,
            "usage": _usage(input_tokens, output_tokens, cache_read, cache_write)}


def sse_events(blocks: list[dict], model: str, input_tokens: int, output_tokens: int,
               cache_read: int = 0, cache_write: int = 0, stop_reason: str | None = None):
    """Événements SSE d'une réponse, dans l'ordre de l'API Messages en streaming."""
    yield "message_start", {"type": "message_start", "message": {
        "id": f"msg_fake_{next(_ids)}", "type": "message", "role": "assistant", "model": model,
        "content": [], "stop_reason": None, "stop_sequence": None,
        "usage": _usage(input_tokens, 1, cache_read, cache_write)}}
    for index, block in enumerate(blocks):
        if block["type"] == "text":
            yield "content_block_start", {"type": "content_block_start", "index": index,
                                          "content_block": {"type": "text", "text": ""}}
            for i, word in enumerate(block["text"].split(" ")):  # un delta par mot
                yield "content_block_delta", {"type": "content_block_delta", "index": index,
                                              "delta": {"type": "text_delta", "text": word if i == 0 else " " + word}}
        else:
            yield "content_block_start", {"type": "content_block_start", "index": index,
                                          "content_block": {**block, "input": {}}}
            yield "content_block_delta", {"type": "content_block_delta", "index": index,
                                          "delta": {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}}
        yield "content_block_stop", {"type": "content_block_stop", "index": index}
    yield "message_delta", {"type": "message_delta", "delta": {"stop_reason": _stop_reason(blocks, stop_reason),
                                                               "stop_sequence": None},
                            "usage": {"output_tokens": output_tokens}}
    yield "message_stop", {"type": "message_stop"}


def system_text(request: dict) -> str:
    system = request.get("system", [])
    if isinstance(system, str):
        return system
    return "\n".join(block["text"] for block in system)


def tool_names(request: dict) -> list[str]:
    return [t["name"] for t in request.get("tools", [])]


def tool_results(request: dict) -> list[dict]:
    """Blocs tool_result du dernier message user qui en contient.

    Le CLI peut ajouter après lui des messages à lui (rappels, environnement) :
    on ne suppose donc pas que c'est le tout dernier message.
    """
    for message in reversed(request["messages"]):
        if message["role"] == "user" and isinstance(message["content"], list):
            blocks = [b for b in message["content"] if b.get("type") == "tool_result"]
            if blocks:
                return blocks
    return []


def result_text(block: dict) -> str:
    content = block["content"]
    return content if isinstance(content, str) else "".join(c.get("text", "") for c in content)


@dataclass
class _Reply:
    blocks: list[dict]
    input_tokens: int = 1000
    output_tokens: int = 50
    cache_read: int = 0
    cache_write: int = 0
    stop_reason: str | None = None


@dataclass
class _Failure:
    status: int
    error_type: str
    message: str
    mid_stream: bool = False  # en streaming : HTTP 200, du texte, puis un événement "error"
    partial: str = "Début de réponse"


class FakeModel:
    """Rejoue des réponses écrites à l'avance et garde chaque requête reçue.

    reply(...) ajoute une réponse à la file principale. reply(..., agent="X")
    la range dans la file des requêtes dont le system prompt contient "X" :
    c'est ainsi qu'on scripte un sous-agent, un juge ou une étape de workflow.
    fail(...) ajoute une erreur HTTP à la même file.

    Le serveur répond comme l'API Messages : en SSE si la requête demande le
    streaming, en JSON sinon. Il sert aussi count_tokens et les Message Batches.
    """

    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.count_requests: list[dict] = []
        self.paths: list[str] = []
        self.batches: dict[str, dict] = {}
        self._queues: dict[str | None, list] = {None: []}
        self._lock = threading.Lock()
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def reply(self, *blocks: dict, agent: str | None = None, input_tokens: int = 1000, output_tokens: int = 50,
              cache_read: int = 0, cache_write: int = 0, stop_reason: str | None = None) -> None:
        self._queues.setdefault(agent, []).append(
            _Reply(list(blocks), input_tokens, output_tokens, cache_read, cache_write, stop_reason))

    def fail(self, status: int, error_type: str, message: str = "Erreur simulée", *,
             agent: str | None = None, mid_stream: bool = False) -> None:
        self._queues.setdefault(agent, []).append(_Failure(status, error_type, message, mid_stream))

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_port}"

    @property
    def env(self) -> dict[str, str]:
        return {"ANTHROPIC_BASE_URL": self.base_url, "ANTHROPIC_API_KEY": "sk-fake-pour-les-tests"}

    def pending(self) -> int:
        return sum(len(q) for q in self._queues.values())

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def _next_reply(self, request: dict):
        with self._lock:
            self.requests.append(request)
            system = system_text(request)
            for agent, queue in self._queues.items():
                if agent is not None and agent in system:
                    return queue.pop(0) if queue else None
            queue = self._queues[None]
            return queue.pop(0) if queue else None

    def _create_batch(self, body: dict) -> dict:
        batch_id = f"msgbatch_fake_{next(_ids)}"
        results = []
        for item in body["requests"]:
            params = item["params"]
            reply = self._next_reply(params)
            if isinstance(reply, _Reply):
                message = message_json(reply.blocks, params.get("model", "?"), reply.input_tokens,
                                       reply.output_tokens, reply.cache_read, reply.cache_write, reply.stop_reason)
                result = {"type": "succeeded", "message": message}
            else:
                error_type = reply.error_type if reply else "invalid_request_error"
                result = {"type": "errored", "error": {"type": "error", "error": {
                    "type": error_type, "message": reply.message if reply else "FakeModel : aucune réponse prévue"}}}
            results.append({"custom_id": item["custom_id"], "result": result})
        results.reverse()  # la vraie API ne garantit pas l'ordre : le faux modèle l'inverse exprès
        self.batches[batch_id] = {"results": results, "polls": 0}
        return self._batch_json(batch_id)

    def _batch_json(self, batch_id: str) -> dict:
        batch = self.batches[batch_id]
        ended = batch["polls"] >= 2  # « en cours » à la création et au premier retrieve
        succeeded = sum(r["result"]["type"] == "succeeded" for r in batch["results"])
        return {
            "id": batch_id, "type": "message_batch",
            "processing_status": "ended" if ended else "in_progress",
            "request_counts": {"processing": 0 if ended else len(batch["results"]),
                               "succeeded": succeeded if ended else 0,
                               "errored": len(batch["results"]) - succeeded if ended else 0,
                               "canceled": 0, "expired": 0},
            "created_at": "2026-12-09T10:00:00Z", "expires_at": "2026-12-10T10:00:00Z",
            "ended_at": "2026-12-09T10:01:00Z" if ended else None,
            "archived_at": None, "cancel_initiated_at": None,
            "results_url": f"{self.base_url}/v1/messages/batches/{batch_id}/results" if ended else None,
        }

    def _handler(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def _json(self, status: int, payload: dict, headers: dict | None = None) -> None:
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("request-id", f"req_fake_{next(_ids)}")
                for name, value in (headers or {}).items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def _sse(self, events) -> None:
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                for name, data in events:
                    self.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                fake.paths.append(f"GET {path}")
                parts = path.strip("/").split("/")  # v1 messages batches <id> [results]
                batch_id = parts[3] if len(parts) >= 4 else ""
                if batch_id not in fake.batches:
                    return self._json(404, {"type": "error", "error": {"type": "not_found_error", "message": path}})
                if parts[-1] == "results":
                    body = "".join(json.dumps(r) + "\n" for r in fake.batches[batch_id]["results"]).encode()
                    self.send_response(200)
                    self.send_header("content-type", "application/binary")
                    self.end_headers()
                    self.wfile.write(body)
                    return
                fake.batches[batch_id]["polls"] += 1
                self._json(200, fake._batch_json(batch_id))

            def do_POST(self) -> None:
                path = urlparse(self.path).path
                fake.paths.append(f"POST {path}")
                request = json.loads(self.rfile.read(int(self.headers["content-length"])))
                if path == "/v1/messages/count_tokens":
                    fake.count_requests.append(request)
                    # Approximation assumée : environ 4 caractères par token.
                    return self._json(200, {"input_tokens": len(json.dumps(request, ensure_ascii=False)) // 4})
                if path == "/v1/messages/batches":
                    return self._json(200, fake._create_batch(request))
                reply = fake._next_reply(request)
                if reply is None:
                    return self._json(400, {"type": "error", "error": {
                        "type": "invalid_request_error",
                        "message": "FakeModel : aucune réponse prévue pour cette requête"}})
                model = request.get("model", "?")
                if isinstance(reply, _Failure):
                    error = {"type": "error", "error": {"type": reply.error_type, "message": reply.message}}
                    if reply.mid_stream and request.get("stream"):
                        events = list(sse_events([text(reply.partial)], model, 100, 5))[:-3]  # coupé avant la fin
                        return self._sse([*events, ("error", error)])
                    # retry-after-ms : le SDK attendrait sinon jusqu'à plusieurs secondes entre deux essais.
                    return self._json(reply.status, error, {"retry-after-ms": "10"})
                if request.get("stream"):
                    return self._sse(sse_events(reply.blocks, model, reply.input_tokens, reply.output_tokens,
                                                reply.cache_read, reply.cache_write, reply.stop_reason))
                self._json(200, message_json(reply.blocks, model, reply.input_tokens, reply.output_tokens,
                                             reply.cache_read, reply.cache_write, reply.stop_reason))

        return Handler


# --- Fausse API d'entraînement ------------------------------------------------

TEMPLATES = [
    {"id": "BENCH", "title": "Bench Press (Barbell)", "type": "weight_reps",
     "primary_muscle_group": "chest", "secondary_muscle_groups": ["triceps", "shoulders"]},
    {"id": "ROW", "title": "Seated Cable Row", "type": "weight_reps",
     "primary_muscle_group": "upper_back", "secondary_muscle_groups": ["biceps"]},
    {"id": "SQUAT", "title": "Squat (Barbell)", "type": "weight_reps",
     "primary_muscle_group": "quadriceps", "secondary_muscle_groups": ["glutes", "hamstrings"]},
]


def _sets(n: int, weight: float, reps: int, warmup: bool = False) -> list[dict]:
    sets = [{"type": "warmup", "weight_kg": weight / 2, "reps": 10}] if warmup else []
    return sets + [{"type": "normal", "weight_kg": weight, "reps": reps} for _ in range(n)]


def make_workouts(now: datetime) -> list[dict]:
    """Cinq séances, de la plus récente à la plus ancienne (comme la vraie API)."""
    plan = [  # (il y a N jours, [(modèle, séries, charge, reps, échauffement)])
        (2, [("BENCH", 3, 60, 8, True), ("ROW", 3, 50, 10, False)]),
        (5, [("SQUAT", 4, 80, 6, True)]),
        (9, [("BENCH", 3, 60, 8, False), ("ROW", 3, 50, 10, False)]),
        (16, [("SQUAT", 3, 80, 6, False), ("BENCH", 2, 57.5, 8, False)]),
        (40, [("BENCH", 5, 55, 8, False)]),
    ]
    titles = {t["id"]: t["title"] for t in TEMPLATES}
    workouts = []
    for i, (days_ago, exercises) in enumerate(plan):
        start = (now - timedelta(days=days_ago)).replace(hour=18, minute=0, second=0, microsecond=0)
        workouts.append({
            "id": f"w{i + 1}", "title": f"Séance {i + 1}",
            "start_time": start.isoformat(), "end_time": (start + timedelta(minutes=60)).isoformat(),
            "exercises": [{"exercise_template_id": tid, "title": titles[tid], "sets": _sets(n, kg, reps, wu)}
                          for tid, n, kg, reps, wu in exercises],
        })
    return workouts


# Volume pondéré attendu sur 4 semaines (la séance d'il y a 40 jours est exclue).
EXPECTED_VOLUME_4W = {"chest": 8, "quadriceps": 7, "upper_back": 6, "triceps": 4, "shoulders": 4,
                      "glutes": 3.5, "hamstrings": 3.5, "biceps": 3}


class FakeOnus:
    """Fausse API d'entraînement : mêmes chemins, mêmes champs, même pagination."""

    API_KEY = "cle-de-test"

    def __init__(self) -> None:
        self.workouts = make_workouts(datetime.now(timezone.utc))
        self.paths: list[str] = []
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @property
    def env(self) -> dict[str, str]:
        return {"ONUS_API_URL": f"http://127.0.0.1:{self._server.server_port}", "ONUS_API_KEY": self.API_KEY}

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def _handler(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                url = urlparse(self.path)
                fake.paths.append(url.path)
                query = {k: int(v[0]) for k, v in parse_qs(url.query).items()}
                if self.headers.get("api-key") != FakeOnus.API_KEY:
                    return self._send(401, {"error": "Unauthorized"})
                items_key, items = {"/v1/workouts": ("workouts", fake.workouts),
                                    "/v1/exercise_templates": ("exercise_templates", TEMPLATES)}.get(url.path, (None, None))
                if items_key is None:
                    return self._send(404, {"error": "Not found"})
                page, size = query.get("page", 1), query.get("pageSize", 5)
                page_count = max(1, -(-len(items) // size))
                self._send(200, {"page": page, "page_count": page_count,
                                 items_key: items[(page - 1) * size: page * size]})

            def _send(self, status: int, payload: dict) -> None:
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.end_headers()
                self.wfile.write(body)

        return Handler
