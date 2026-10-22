from pathlib import Path

from qa_platform.gates.config import load_gates, load_projects

GATES_DIR = Path(__file__).resolve().parents[1] / "gates"


def test_shipped_projects_only_require_defined_gates():
    gates = {g.name for g in load_gates(GATES_DIR / "gates.json")}
    for project in load_projects(GATES_DIR / "projects.json"):
        assert set(project.requires) <= gates, project.name


def test_shipped_gates_have_owners_and_impact():
    for gate in load_gates(GATES_DIR / "gates.json"):
        assert gate.owner and gate.impact > 0
