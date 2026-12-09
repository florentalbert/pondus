# tests/conftest.py
"""Fixtures partagées : faux modèle, fausse API, environnement isolé."""
import pytest

from tests.fakes import FakeModel, FakeOnus


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    """Garde le résultat de chaque phase du test (item.rep_call…) pour les fixtures."""
    report = yield
    setattr(item, f"rep_{report.when}", report)
    return report


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"  # le SDK s'appuie sur anyio ; trio n'est pas installé


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch, request):
    """Chaque test a son propre répertoire Claude et son répertoire de travail.

    CLAUDE_CONFIG_DIR évite de lire ta config ~/.claude (réglages, hooks, plugins,
    identifiants) et d'y écrire les sessions des tests. Les clés sont retirées de
    l'environnement, sauf pour les tests `live`, qui en ont besoin pour appeler
    la vraie API.
    """
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-config"))
    monkeypatch.setenv("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", "1")
    if request.node.get_closest_marker("live") is None:
        for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ONUS_API_KEY", "ONUS_API_URL"):
            monkeypatch.delenv(name, raising=False)
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    return workdir


@pytest.fixture
def fake_model(monkeypatch, request):
    fake = FakeModel()
    for name, value in fake.env.items():
        monkeypatch.setenv(name, value)
    yield fake
    fake.close()
    # Un test qui passe alors qu'une réponse prévue n'a jamais été demandée a un scénario faux.
    if getattr(request.node, "rep_call", None) and request.node.rep_call.passed:
        assert fake.pending() == 0, f"{fake.pending()} réponse(s) scriptée(s) jamais demandée(s) par le CLI"


@pytest.fixture
def fake_onus(monkeypatch):
    fake = FakeOnus()
    for name, value in fake.env.items():
        monkeypatch.setenv(name, value)
    yield fake
    fake.close()


@pytest.fixture
async def client(fake_model):
    """Client Anthropic du jour 1, branché sur le faux modèle. max_retries=0 : un test d'erreur
    voit l'erreur tout de suite ; l'étape 7 règle elle-même les nouvelles tentatives."""
    from pondus.api.client import make_client

    api_client = make_client(max_retries=0)
    yield api_client
    await api_client.close()


@pytest.fixture
async def toolbox(fake_onus):
    from pondus.api.tools import ToolBox
    from pondus.onus_api import ApiClient

    api = ApiClient.from_env()
    yield ToolBox(api)
    await api.aclose()
