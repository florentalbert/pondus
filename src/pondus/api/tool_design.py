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
    # ★ À RETENIR 1 — `strict: True` garantit la FORME de l'entrée (types, champs requis, aucun champ en
    # trop). Il ne garantit ni le choix du bon outil, ni une valeur sensée.
    return {
        **tool,
        "strict": True,
        # ★ À RETENIR 2 — Le mode strict exige additionalProperties: false et refuse minimum/maximum.
        # `transform_schema` adapte le schéma et déplace les bornes dans la description : elles deviennent
        # une simple consigne. C'est pour ça que ToolBox.run continue de borner les valeurs lui-même.
        "input_schema": transform_schema(tool["input_schema"]),
        # ★ À RETENIR 3 — Les exemples montrent au modèle à quoi ressemble un bon appel. Ils doivent
        # respecter le schéma.
        "input_examples": examples,
    }


# Les descriptions de la version 2 suivent la leçon « Créer des outils que Claude choisit » :
# ce que fait l'outil, quand l'utiliser et quand ne PAS l'utiliser, ce que veut dire chaque
# paramètre, ce que l'outil ne renvoie pas.
#
# ★ À RETENIR 4 — La description est un morceau de prompt : c'est ELLE qui fait choisir le bon outil.
# Chaque bloc ci-dessous répond aux quatre questions, dans cet ordre.
_DESCRIPTIONS = {
    RECENT: (
        # Ce que fait l'outil
        "Renvoie le détail des dernières séances de l'utilisateur, de la plus récente à la plus ancienne : "
        "date, titre, durée et, pour chaque exercice, les séries de travail (charge x répétitions). "
        # Quand l'utiliser, et quand prendre l'autre
        "Utilise-le pour une question sur une séance précise ou sur un exercice : ce qui a été fait, quand, "
        "avec quelle charge. "
        "N'utilise pas cet outil pour compter un volume par groupe musculaire : volume_hebdo le calcule exactement. "
        # Ce que veut dire le paramètre
        "Le paramètre limite est le nombre de séances à lire, de 1 à 10. "
        # Ce qu'il ne renvoie pas
        "Il ne renvoie ni les muscles travaillés, ni les échauffements, ni les objectifs de l'utilisateur."
    ),
    VOLUME: (
        "Calcule le volume d'entraînement par groupe musculaire sur une période qui se termine aujourd'hui : "
        "séries pondérées (1 pour le muscle principal, 0,5 pour chaque muscle secondaire), au total et en "
        "moyenne par semaine, avec le nombre de séances. "
        "Utilise-le pour une question de volume ou d'équilibre entre muscles, et reprends ses chiffres tels "
        "quels au lieu de les recalculer. "
        "N'utilise pas cet outil pour le détail d'une séance ou d'une charge : utilise seances_recentes. "
        "Le paramètre semaines est la durée de la période, de 1 à 12 : 4 pour un mois, 12 pour trois mois. "
        "Il ne renvoie ni les charges, ni les objectifs de l'utilisateur, ni le détail semaine par semaine : "
        "pour une évolution, compare deux périodes."
    ),
}

_EXAMPLES = {
    RECENT: [{"limite": 3}],
    VOLUME: [{"semaines": 4}, {"semaines": 12}],
}

# ★ À RETENIR 5 — Seules les définitions changent : mêmes noms, même code d'exécution (ToolBox). On peut
# donc comparer v1 et v2 avec la même évaluation, en ne changeant qu'une chose à la fois.
TOOLS_V2: list[dict[str, Any]] = [
    harden({**tool, "description": _DESCRIPTIONS[tool["name"]]}, _EXAMPLES[tool["name"]]) for tool in TOOLS_V1
]
