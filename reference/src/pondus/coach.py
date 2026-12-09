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
