# scripts/capture_onus.py
"""Capture une page de vraies réponses de l'API d'entraînement (gratuit, lecture seule)."""
import asyncio
import json
from pathlib import Path

from pondus.onus_api import ApiClient

OUT = Path("tests/fixtures")


async def main() -> None:
    api = ApiClient.from_env()
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        workouts = await api.get_workouts(page=1, page_size=5)
        templates = await api._get("/v1/exercise_templates", page=1, pageSize=20)
    finally:
        await api.aclose()
    (OUT / "onus_workouts.json").write_text(json.dumps(workouts, indent=2, ensure_ascii=False))
    (OUT / "onus_templates.json").write_text(json.dumps(templates, indent=2, ensure_ascii=False))
    print(f"Capturé dans {OUT}/ : {len(workouts['workouts'])} séances, {len(templates['exercise_templates'])} modèles.")


asyncio.run(main())
