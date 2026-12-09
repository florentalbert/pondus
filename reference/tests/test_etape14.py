# tests/test_etape14.py
"""Étape 14 : sortie structurée, validée par le CLI puis par Pydantic."""
import json

import pytest
from typer.testing import CliRunner

from pondus.agent import TurnReport
from pondus.cli import app
from pondus.onus_api import ApiClient
from pondus.plan import PlanError, PlanSemaine, ask_plan, parse_plan, plan_options
from pondus.config import Settings
from pondus.tools import VOLUME
from tests.fakes import result_text, tool_names, tool_results, tool_use

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def a_plan(**changes) -> dict:
    seances = [{"jour": j, "activite": "repos", "focus": "récupération", "duree_min": 0, "exercices_cles": []} for j in JOURS]
    seances[0] = {"jour": "lundi", "activite": "musculation", "focus": "dos", "duree_min": 60, "exercices_cles": ["Rowing"]}
    return {"resume": "Priorité au dos.", "seances": seances, "ajustements": ["+2 séries de dos"],
            "a_verifier": ["Ta cible de volume pour le dos"]} | changes


def test_schema_is_sent_as_json_schema():
    schema = plan_options()["output_format"]["schema"]
    assert plan_options()["output_format"]["type"] == "json_schema"
    assert schema["$defs"]["Seance"]["properties"]["jour"]["enum"] == JOURS


def test_parse_plan_rejects_errors_and_invalid_output():
    with pytest.raises(PlanError):
        parse_plan(TurnReport(is_error=True, subtype="error_max_structured_output_retries"))
    with pytest.raises(PlanError):
        parse_plan(TurnReport(subtype="success"))
    with pytest.raises(PlanError):
        parse_plan(TurnReport(subtype="success", structured_output=a_plan(seances=[])))
    assert isinstance(parse_plan(TurnReport(subtype="success", structured_output=a_plan())), PlanSemaine)


@pytest.mark.anyio
async def test_invalid_output_is_sent_back_to_the_model_then_corrected(fake_model, fake_onus):
    bad = a_plan()
    bad["seances"][0]["duree_min"] = 200  # au-delà de le=120
    fake_model.reply(tool_use(VOLUME, {"semaines": 4}))
    fake_model.reply(tool_use("StructuredOutput", bad))
    fake_model.reply(tool_use("StructuredOutput", a_plan()))  # valide : le tour s'arrête là
    api = ApiClient.from_env()
    try:
        plan, report = await ask_plan(Settings(), api, 4, "pas de salle jeudi")
    finally:
        await api.aclose()
    assert plan.seances[0].focus == "dos" and report.num_turns >= 3
    assert "StructuredOutput" in tool_names(fake_model.requests[0])
    [rejected] = tool_results(fake_model.requests[2])
    assert rejected["is_error"] and "duree_min" in result_text(rejected)  # le CLI dit au modèle quoi corriger
    assert "pas de salle jeudi" in json.dumps(fake_model.requests[0]["messages"], ensure_ascii=False)


def test_cli_plan_saves_the_validated_plan(fake_model, fake_onus, isolated_env):
    fake_model.reply(tool_use("StructuredOutput", a_plan()))
    result = CliRunner().invoke(app, ["plan"])
    assert result.exit_code == 0, repr(result.exception) + result.output
    [saved] = (isolated_env / "plans").glob("*.json")
    assert PlanSemaine.model_validate_json(saved.read_text()).resume == "Priorité au dos."
