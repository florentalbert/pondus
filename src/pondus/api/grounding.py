# src/pondus/api/grounding.py
"""Étape 6 : répondre à partir d'un document, avec ses citations, et savoir dire « je ne sais pas »."""
from dataclasses import dataclass, field
from importlib.resources import files
from typing import Any

from anthropic import AsyncAnthropic

from pondus.api.client import base_params
from pondus.config import Settings

NOT_FOUND = "NON_TROUVÉ"

# ★ À RETENIR 1 — La « porte de sortie » : le modèle a explicitement le DROIT de ne pas savoir, avec une
# réponse exacte que le code peut détecter. Sans elle, il a tendance à combler les trous.
GROUNDING_SYSTEM = f"""Tu es Pondus, un coach de musculation. Tu réponds en français, en tutoyant.
Réponds uniquement à partir du document fourni, en t'appuyant sur ses passages.
Si le document ne contient pas la réponse, réponds exactement {NOT_FOUND} et rien d'autre."""


def programme() -> str:
    """Le programme de l'utilisateur (fourni, dans data/programme.md)."""
    return (files("pondus") / "data" / "programme.md").read_text(encoding="utf-8")


@dataclass
class Citation:
    cited_text: str
    start: int
    end: int


@dataclass
class Grounded:
    answer: str
    found: bool
    citations: list[Citation] = field(default_factory=list)
    thinking: str = ""


def document_block(text: str, title: str) -> dict[str, Any]:
    """Bloc « document » texte, citations activées.

    {"type": "document", "source": {"type": "text", "media_type": "text/plain", "data": text},
     "title": title, "citations": {"enabled": True}}
    """
    # ★ À RETENIR 2 — Un document est un BLOC de contenu, comme du texte ou une image. Les citations
    # s'activent sur le document lui-même, pas sur la requête.
    return {
        "type": "document",
        "source": {"type": "text", "media_type": "text/plain", "data": text},
        "title": title,
        "citations": {"enabled": True},
    }


async def ask_document(client: AsyncAnthropic, settings: Settings, question: str, text: str,
                       title: str = "Programme") -> Grounded:
    """Pose une question sur un document et renvoie la réponse, ses citations et le résumé de la réflexion.

    - un seul message user : le document_block AVANT la question (bloc texte) ;
    - base_params(settings, GROUNDING_SYSTEM) : l'effort de settings s'applique ;
    - thinking={"type": "adaptive", "display": "summarized"} : la réflexion est rendue
      sous forme de résumé (par défaut, son texte serait vide) ;
    - answer : le texte de tous les blocs text, mis bout à bout ; la réponse est
      découpée en plusieurs blocs, et seuls certains portent des citations ;
    - citations : cited_text, start_char_index et end_char_index de chaque citation ;
    - found : faux si la réponse contient NOT_FOUND ;
    - thinking : le texte des blocs thinking.
    Pas de sortie structurée ici : l'API refuse les citations avec output_config.format.
    """
    message = await client.messages.create(
        **base_params(settings, GROUNDING_SYSTEM),
        # ★ À RETENIR 3 — Le document d'abord, la question à la fin, dans le même message.
        messages=[{"role": "user", "content": [document_block(text, title), {"type": "text", "text": question}]}],
        # ★ À RETENIR 4 — Réflexion adaptative : le modèle décide s'il réfléchit, `effort` règle combien.
        # "summarized" renvoie un résumé lisible, mais TOUTE la réflexion est facturée en sortie.
        thinking={"type": "adaptive", "display": "summarized"},
    )

    # ★ À RETENIR 5 — La réponse est découpée en plusieurs blocs `text` : seuls certains portent des
    # `citations` (None sinon). Une citation donne le passage exact et sa position dans le document.
    answer = "".join(b.text for b in message.content if b.type == "text")
    citations = [
        Citation(c.cited_text, c.start_char_index, c.end_char_index)
        for b in message.content if b.type == "text"
        for c in (b.citations or [])
    ]
    thinking = "".join(b.thinking for b in message.content if b.type == "thinking")
    return Grounded(answer=answer, found=NOT_FOUND not in answer, citations=citations, thinking=thinking)
