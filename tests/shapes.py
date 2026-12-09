# tests/shapes.py
"""Forme d'un JSON (clés et types, sans les valeurs) pour comparer doubles et captures."""


def shape(value):
    if isinstance(value, dict):
        return {key: shape(v) for key, v in sorted(value.items())}
    if isinstance(value, list):
        merged: dict = {}
        for item in value:
            s = shape(item)
            if isinstance(s, dict):
                merged.update(s)
            else:
                return [s]
        return [merged] if merged else []
    return type(value).__name__


def missing_in(reference, candidate, path: str = "$") -> list[str]:
    """Chemins présents dans candidate mais absents de reference (champs inventés par le double)."""
    problems = []
    if isinstance(candidate, dict) and isinstance(reference, dict):
        for key, sub in candidate.items():
            if key not in reference:
                problems.append(f"{path}.{key}")
            else:
                problems += missing_in(reference[key], sub, f"{path}.{key}")
    elif isinstance(candidate, list) and isinstance(reference, list) and candidate and reference:
        problems += missing_in(reference[0], candidate[0], f"{path}[]")
    return problems
