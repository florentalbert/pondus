# src/pondus/api/tool_design.py
"""Étape 4 : des outils que Claude choisit bien. Descriptions réécrites, schéma strict, exemples."""
from typing import Any

from anthropic import transform_schema

from pondus.api.tools import RECENT, TOOLS_V1, VOLUME


def harden(tool: dict[str, Any], examples: list[dict[str, Any]]) -> dict[str, Any]:
    """Copie de `tool` en mode strict, avec des exemples d'entrée.

    - "strict": True : l'entrée du tool_use respectera exactement le schéma ;
    - input_schema passé par anthropic.transform_schema : il ajoute
      additionalProperties: false (et garde required), et déplace dans la description
      les contraintes que le mode strict ne gère pas (minimum, maximum…) ;
    - "input_examples" : les exemples, qui doivent eux-mêmes respecter le schéma
      (sinon l'API répond en général 400).
    `tool` n'est pas modifié.
    """
    return {**tool, "strict": True, "input_schema": transform_schema(tool["input_schema"]), "input_examples": examples}


# Les descriptions de la version 2 suivent la leçon « Créer des outils que Claude choisit » :
# ce que fait l'outil, quand l'utiliser et quand ne PAS l'utiliser, ce que veut dire chaque
# paramètre, ce que l'outil ne renvoie pas.
_DESCRIPTIONS = {
    RECENT: (
        "Renvoie le détail des dernières séances de l'utilisateur, de la plus récente à la plus ancienne : "
        "date, titre, durée, et pour chaque exercice les séries de travail (charge x répétitions). "
        "Utilise-le pour une question sur une séance précise ou sur un exercice : ce qui a été fait, "
        "quand, avec quelle charge. "
        "N'utilise pas cet outil pour compter un volume par groupe musculaire : volume_hebdo le calcule "
        "exactement, échauffements exclus. "
        "Le paramètre limite est le nombre de séances à lire, de 1 à 10 ; 3 suffit pour « la dernière fois ». "
        "Il ne renvoie ni les muscles travaillés ni de cible d'entraînement."
    ),
    VOLUME: (
        "Calcule le volume d'entraînement par groupe musculaire sur une période : séries de travail "
        "pondérées (1 pour le muscle principal, 0,5 pour chaque muscle secondaire), au total et par semaine, "
        "plus le nombre de séances. "
        "Utilise-le pour toute question de volume, d'équilibre entre muscles ou d'évolution sur plusieurs semaines, "
        "et reprends ses chiffres tels quels au lieu de recompter. "
        "N'utilise pas cet outil pour le détail d'une séance ou d'une charge : utilise seances_recentes. "
        "Le paramètre semaines est la période en semaines, de 1 à 12 : 4 pour un mois, 12 pour trois mois. "
        "Il ne renvoie ni les charges, ni les cibles de l'utilisateur : demande-les s'il en faut."
    ),
}

_EXAMPLES = {
    RECENT: [{"limite": 3}],
    VOLUME: [{"semaines": 4}, {"semaines": 12}],
}

TOOLS_V2: list[dict[str, Any]] = [
    harden({**tool, "description": _DESCRIPTIONS[tool["name"]]}, _EXAMPLES[tool["name"]]) for tool in TOOLS_V1
]
