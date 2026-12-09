# src/pondus/analysis.py
"""Calculs purs sur les séances (solutions de l'étape 4 d'Onus) : aucun appel réseau."""
from collections import defaultdict
from datetime import datetime

from pondus.onus_api import parse_time

WORKING_SET_TYPES = {"normal", "failure", "dropset"}
SYNERGIST_WEIGHT = 0.5


def working_sets(exercise: dict) -> list[dict]:
    return [s for s in exercise.get("sets", []) if s.get("type") in WORKING_SET_TYPES]


def summarize_workout(workout: dict) -> dict:
    """Résumé compact d'une séance : ce dont le modèle a besoin, pas plus."""
    start = parse_time(workout["start_time"])
    end = parse_time(workout["end_time"]) if workout.get("end_time") else None
    return {
        "date": start.date().isoformat(),
        "titre": workout.get("title"),
        "duree_min": round((end - start).total_seconds() / 60) if end else None,
        "exercices": [
            {"nom": e.get("title"), "series": [f"{s.get('weight_kg') or 0} kg x {s.get('reps') or 0}" for s in working_sets(e)]}
            for e in workout.get("exercises", [])
        ],
    }


def weighted_volume(workouts: list[dict], templates_by_id: dict[str, dict]) -> dict[str, float]:
    """Séries pondérées par groupe musculaire, de la plus grande à la plus petite."""
    totals: dict[str, float] = defaultdict(float)
    for workout in workouts:
        for exercise in workout.get("exercises", []):
            count = len(working_sets(exercise))
            template = templates_by_id.get(exercise.get("exercise_template_id"))
            if template is None:
                totals["(exercice inconnu)"] += count
                continue
            totals[template["primary_muscle_group"]] += count
            for muscle in template.get("secondary_muscle_groups", []):
                totals[muscle] += count * SYNERGIST_WEIGHT
    return dict(sorted(totals.items(), key=lambda item: -item[1]))


def volume_report(workouts: list[dict], templates_by_id: dict[str, dict], since: datetime, weeks: int) -> dict:
    totals = weighted_volume(workouts, templates_by_id)
    return {
        "depuis": since.date().isoformat(),
        "semaines": weeks,
        "seances": len(workouts),
        "series_ponderees_total": totals,
        "series_ponderees_par_semaine": {m: round(v / weeks, 1) for m, v in totals.items()},
    }
