# scripts/capture_sse.py
"""Capture la FORME d'une vraie réponse en streaming de l'API Messages (payant : < 0,001 $).

N'enregistre que les clés et les types, pas le texte : le fichier ne contient
ni secret ni contenu. Sert au test qui compare le faux modèle à la réalité.
"""
import json
from pathlib import Path

import anthropic

from pondus.config import MODEL_DEV
from tests.shapes import shape

OUT = Path("tests/fixtures/sse_shapes.json")
TOOL = {"name": "volume_hebdo", "description": "Volume pondéré par muscle.",
        "input_schema": {"type": "object", "properties": {"semaines": {"type": "integer"}}, "required": ["semaines"]}}


def capture(prompt: str, **extra) -> dict[str, dict]:
    shapes: dict[str, dict] = {}
    with anthropic.Anthropic().messages.create(
        model=MODEL_DEV, max_tokens=300, stream=True,
        messages=[{"role": "user", "content": prompt}], **extra,
    ) as stream:
        for event in stream:
            data = event.model_dump(mode="json", exclude_unset=True)
            key = data["type"] + ("/" + (data.get("content_block") or data.get("delta") or {}).get("type", "")
                                  if data["type"] in ("content_block_start", "content_block_delta") else "")
            shapes.setdefault(key, {}).update(shape(data))
    return shapes


def main() -> None:
    shapes = capture("Réponds juste : bonjour.")
    shapes |= capture("Appelle volume_hebdo pour 4 semaines.", tools=[TOOL], tool_choice={"type": "tool", "name": "volume_hebdo"})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(shapes, indent=2, sort_keys=True))
    print(f"Formes de {len(shapes)} types d'événements enregistrées dans {OUT}")


main()
