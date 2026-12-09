# src/pondus/onus_api.py
"""Client asynchrone minimal pour l'API d'entraînement (repris d'Onus)."""
import os
from datetime import datetime

import httpx

WORKOUTS_PAGE_SIZE = 10
TEMPLATES_PAGE_SIZE = 100


class OnusError(Exception):
    """Erreur prévue, avec un message qui dit quoi faire."""


def parse_time(value: str) -> datetime:
    """Convertit un horodatage ISO 8601 en datetime avec fuseau."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class ApiClient:
    def __init__(self, api_key: str, base_url: str) -> None:
        self._http = httpx.AsyncClient(
            base_url=base_url,
            headers={"api-key": api_key, "accept": "application/json"},
            timeout=httpx.Timeout(10.0),
        )

    @classmethod
    def from_env(cls) -> "ApiClient":
        try:
            return cls(os.environ["ONUS_API_KEY"], os.environ["ONUS_API_URL"])
        except KeyError as exc:
            raise OnusError(f"Variable {exc.args[0]} absente : lance la commande avec `uv run --env-file .env`.") from exc

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _get(self, path: str, **params) -> dict:
        try:
            response = await self._http.get(path, params=params)
        except httpx.RequestError as exc:
            raise OnusError(f"API injoignable ({exc.__class__.__name__}) : vérifie ONUS_API_URL et le réseau.") from exc
        if response.status_code == 401:
            raise OnusError("Clé API refusée : vérifie ONUS_API_KEY.")
        if response.status_code == 429:
            raise OnusError("Limite de requêtes atteinte : attends une minute.")
        if response.is_error:
            raise OnusError(f"Erreur API {response.status_code} : {response.text[:200]}")
        return response.json()

    async def get_workouts(self, page: int = 1, page_size: int = WORKOUTS_PAGE_SIZE) -> dict:
        return await self._get("/v1/workouts", page=page, pageSize=page_size)

    async def get_workouts_since(self, since: datetime) -> list[dict]:
        """Séances depuis `since`, de la plus récente à la plus ancienne."""
        result: list[dict] = []
        page = 1
        while True:
            data = await self.get_workouts(page=page)
            workouts = data.get("workouts", [])
            for workout in workouts:
                if parse_time(workout["start_time"]) < since:
                    return result
                result.append(workout)
            if not workouts or page >= data.get("page_count", page):
                return result
            page += 1

    async def get_all_exercise_templates(self) -> list[dict]:
        templates: list[dict] = []
        page = 1
        while True:
            data = await self._get("/v1/exercise_templates", page=page, pageSize=TEMPLATES_PAGE_SIZE)
            templates.extend(data.get("exercise_templates", []))
            if page >= data.get("page_count", page):
                return templates
            page += 1
