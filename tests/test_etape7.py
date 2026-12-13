# tests/test_etape7.py
"""Étape 7 : les erreurs de l'API, traitées chacune comme il faut."""
import anthropic
import pytest

from pondus.api.client import base_params, make_client
from pondus.api.resilience import TryLater, naive_ask, robust_ask, robust_stream
from pondus.config import MODEL_DEV, MODEL_QUALITY, Settings
from tests.fakes import text

PARAMS = {**base_params(Settings(model=MODEL_QUALITY)), "messages": [{"role": "user", "content": "Salut"}]}


@pytest.fixture
async def retrying_client(fake_model):
    client = make_client(max_retries=2)  # le réglage par défaut du SDK
    yield client
    await client.close()


@pytest.mark.anyio
async def test_the_sdk_already_retries_rate_limits(fake_model, retrying_client):
    fake_model.fail(429, "rate_limit_error")
    fake_model.reply(text("Enfin."))
    message = await robust_ask(retrying_client, PARAMS)
    assert message.content[0].text == "Enfin." and len(fake_model.requests) == 2


@pytest.mark.anyio
async def test_rate_limit_after_the_sdk_retries_says_when_to_come_back(fake_model, retrying_client):
    for _ in range(3):
        fake_model.fail(429, "rate_limit_error")
    with pytest.raises(TryLater) as caught:
        await robust_ask(retrying_client, PARAMS)
    assert caught.value.retry_after == pytest.approx(0.01) and len(fake_model.requests) == 3


@pytest.mark.anyio
async def test_overload_falls_back_to_another_model(fake_model, retrying_client):
    for _ in range(3):
        fake_model.fail(529, "overloaded_error")
    fake_model.reply(text("Réponse de secours."))
    message = await robust_ask(retrying_client, PARAMS, fallback_model=MODEL_DEV)
    assert message.content[0].text == "Réponse de secours."
    assert [r["model"] for r in fake_model.requests] == [MODEL_QUALITY] * 3 + [MODEL_DEV]


@pytest.mark.anyio
async def test_a_bad_request_is_not_retried(fake_model, retrying_client):
    fake_model.fail(400, "invalid_request_error", "max_tokens: field required")
    with pytest.raises(anthropic.BadRequestError):
        await robust_ask(retrying_client, PARAMS)
    assert len(fake_model.requests) == 1


@pytest.mark.anyio
async def test_overload_in_the_middle_of_a_stream(fake_model, retrying_client):
    fake_model.fail(200, "overloaded_error", mid_stream=True)
    fake_model.reply(text("Réponse complète."))
    shown, resets = [], []
    final = await robust_stream(retrying_client, PARAMS, shown.append, lambda: resets.append(True))
    assert final == "Réponse complète."  # pas « Début de réponseRéponse complète. »
    assert resets == [True] and "".join(shown).startswith("Début de réponse")
    assert fake_model.requests[1]["model"] == MODEL_DEV


@pytest.mark.anyio
async def test_naive_ask_shows_its_defects(fake_model, retrying_client, monkeypatch):
    async def no_sleep(_):
        return None
    monkeypatch.setattr("pondus.api.resilience.asyncio.sleep", no_sleep)
    for _ in range(5):
        fake_model.fail(400, "invalid_request_error")
    assert await naive_ask(retrying_client, PARAMS) is None  # l'erreur a disparu…
    assert len(fake_model.requests) == 5  # … après cinq requêtes identiques, toutes vouées à l'échec



@pytest.mark.anyio
async def test_spend_limit_is_not_a_rate_limit():
    """Ajout au tuto : un plafond de dépense ne doit pas devenir « réessaie plus tard ».

    Le SDK reconnaît ce cas à error.details.error_code, que FakeModel n'envoie pas :
    le client est donc remplacé par un objet qui lève l'erreur telle que le SDK la construirait.
    """
    import httpx
    from types import SimpleNamespace

    from anthropic._error_classes import make_status_error

    body = {"type": "error", "error": {"type": "rate_limit_error", "message": "Plafond atteint",
                                       "details": {"error_code": "enforced_spend_limit_reached"}}}
    response = httpx.Response(429, json=body, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
    error = make_status_error("429", body=body, response=response)
    assert isinstance(error, anthropic.EnforcedSpendLimitReachedError)

    async def create(**_):
        raise error

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    with pytest.raises(anthropic.EnforcedSpendLimitReachedError):
        await robust_ask(client, PARAMS)
