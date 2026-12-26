from dataclasses import asdict, replace
from types import SimpleNamespace

import pytest

from backend.app.learning import graph, llm, teachback
from backend.app.learning.curriculum import NOTES, note_for, visual_for


@pytest.mark.parametrize("name,model", [
    ("Compare fractions with the same numerator", "fractions"),
    ("Linear equations", "algebra"),
    ("Slope of a line", "slope"),
    ("Recursive countdown", None),
])
def test_generated_visual(name, model):
    note = replace(NOTES["slope"], name=name, goal="Explain the concept", simulation="concept")
    visual = visual_for(note)
    assert (visual.simulation if visual else None) == model


def test_generated_false_prompt_never_becomes_a_teaching_step():
    assertion = "1/8 is greater than 1/4."
    note = replace(NOTES["denominator"], question=assertion, simulation="concept")
    items = [
        {"prompt": "Which is bigger?", "expected": "1/4", "options": ["1/4", "1/8"]},
        {"prompt": assertion, "expected": "False", "options": ["True", "False"]},
    ]
    plan = SimpleNamespace(materials={"skill": {"note": asdict(note), "items": items}})
    state = {"note": note_for(plan, "skill"), "use_ai": False}
    steps = graph.tutor({**state, "mode": "steps"})["reply"]
    assert assertion not in steps and "**Answer** 1/4" in steps
    question = graph.tutor({**state, "mode": "question"})["reply"]
    assert "Practice question" in question and assertion in question and "- False" in question


@pytest.mark.parametrize("use_ai", [True, False])
def test_incorrect_keyword_rich_answer_cannot_receive_checklist_credit(monkeypatch, use_ai):
    note = replace(NOTES["slope"], name="Recursive countdown", rule="A base case ends recursion.",
                   trap="Recursion ends automatically", simulation="concept")
    monkeypatch.setattr(llm, "generate", lambda *args: None)
    result = teachback.evaluate("skill", "A recursive countdown stops automatically. For example, countdown(3).",
                                "I agree because Python knows when to stop. No condition is needed.", use_ai, note)
    assert result["provider"] == "checklist" and result["score"] is None
    assert result["explained"] == [] and result["reference"] == note.rule
    assert result["ai_unavailable"] is use_ai


def test_reviewed_answer_uses_ai_rubric(monkeypatch):
    review = llm.Review(correct=True, complete=True, corrected=False, applied=False,
                        improvement="Explain why a larger denominator makes each slice smaller.")
    monkeypatch.setattr(llm, "generate", lambda *args: review)
    monkeypatch.setattr(llm, "provider", lambda: "Test AI")
    result = teachback.evaluate("unit_fractions", "One sixth is larger.", "I agree.", True)
    assert result["provider"] == "Test AI" and result["score"] == 65
    assert len(result["missing"]) == 2
