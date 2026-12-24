from typing import TypedDict
import networkx as nx
from langgraph.graph import END, START, StateGraph

from ...core import llm
from ...contracts.diagnosis_report import MIN_EVIDENCE
from ..curriculum.bank import Curriculum
from ..schemas import Submission
from ..validators.math import grade


def evidence_value(entry):
    # Preserve the original interpretation of evidence in saved reports.
    return entry["value"] if entry["value"] is not None else entry.get("answer_value")


def summaries(topic, history, curriculum):
    ids = curriculum.order(topic)
    weak, strong, findings, nodes, details = [], [], [], [], {}
    for skill in ids:
        rows = [a for a in history if a["concept"] == skill]
        scored = [a for a in rows if evidence_value(a) is not None]
        traps = [a for a in scored if a["label"] == "trap"]
        count = len(scored)
        score, status = None, "unknown"
        if count >= MIN_EVIDENCE:
            score = round(100 * sum(evidence_value(a) * a["weight"] for a in scored)
                          / sum(a["weight"] for a in scored), 2)
            status = "strong" if score >= 80 else "developing" if score >= 50 else "needs_review"
        nodes.append(dict(id=skill, status=status, mastery_score=score))
        details[skill] = dict(name=curriculum.catalog[skill]["name"], attempts=len(rows), correct=sum(a["correct"] is True for a in rows),
                              description=curriculum.catalog[skill]["description"],
                              scored=count, skipped=sum(a["correct"] is None for a in rows),
                              answer_only=sum(a["value"] is None for a in scored))
        basic = dict(concept_id=skill, concept_name=curriculum.catalog[skill]["name"],
                     mastery_score=score, evidence_count=count)
        if status == "strong":
            strong.append(basic)
        if status != "needs_review":
            continue
        rule = curriculum.rules[skill]
        if len(traps) >= 2:
            explanation = f'On {len(traps)} checks your explanation suggested this rule. “{rule[2]}”'
            findings.append(dict(misconception_id=rule[0], concept_id=skill, misconception=rule[2],
                                 evidence=" ".join(a["summary"] for a in traps),
                                 supporting_attempt_ids=[a["id"] for a in traps],
                                 recommended_intervention=rule[3]))
        elif details[skill]["answer_only"]:
            explanation = "Some answers were graded without a reviewed explanation. Try another example and explain each step."
        else:
            explanation = "Your answers and method did not consistently agree. Review your approach on another example."
        weak.append(dict(**basic, explanation=explanation, priority="Medium",
                         confidence=("High" if count >= 3 else "Medium") if len(traps)==count else "Low"))
    gaps = {w["concept_id"] for w in weak}
    roots = []
    for w in weak:
        if not nx.ancestors(curriculum.graph, w["concept_id"]) & gaps:
            roots.append(w["concept_id"])
            w["priority"] = "High"
    graded = [a for a in history if a["correct"] is not None]
    correct = sum(a["correct"] for a in graded)
    return dict(weak_concepts=weak, strong_concepts=strong, misconceptions=findings,
                root_causes=roots, prerequisite_order=ids, recommended_focus=[i for i in ids if i in gaps],
                initial_score=round(100 * correct / max(len(graded), 1), 2),
                total_questions=len(graded), correct_answers=correct,
                knowledge_graph=dict(nodes=nodes, edges=[dict(source=a, target=b)
                                     for a,b in curriculum.graph.subgraph(ids).edges])), details


def coverage(topic, history, curriculum):
    direct = curriculum.catalog[topic]["prerequisites"]
    deeper = [c for c in curriculum.order(topic) if c != topic and c not in direct]
    for skill in [*direct, *deeper, topic]:
        rows = [a for a in history if a["concept"] == skill]
        count = sum(evidence_value(a) is not None for a in rows)
        # Previous sessions used three checks on the target, two on prerequisites.
        goal = curriculum.goals.get(skill, 3 if skill == topic else MIN_EVIDENCE)
        if curriculum.goals and count >= MIN_EVIDENCE and all(
            a["correct"] and a["label"] == "sound" and a["confidence"] >= 3 for a in rows
        ):
            goal = MIN_EVIDENCE
        yield skill, len(rows) < goal, max(0, goal - count)


def choose(topic, history, curriculum):
    if len(history) >= curriculum.budget:
        return None
    seen = {a["question"] for a in history}
    last = history[-1]
    pending, replacements = [], []
    for skill, first_pass, missing in coverage(topic, history, curriculum):
        if missing:
            # Cover every skill before spending the remaining budget on skips.
            (pending if first_pass else replacements).append(skill)

    # Prioritize a clarification only within the current skill's first-pass budget.
    clarify = (last["confidence"] <= 2 or last["correct"] and last["label"] == "trap"
               or last["correct"] is False and last["label"] == "sound")
    if clarify and last["concept"] in pending:
        pending.remove(last["concept"])
        pending.insert(0, last["concept"])
    for skill in pending + replacements:
        for qid, q in curriculum.questions.items():
            if q["concept"] == skill and qid not in seen:
                return qid
    return None


class Turn(TypedDict, total=False):
    curriculum: Curriculum
    topic: str
    submission: Submission
    attempt_id: str
    history: list
    correct: bool | None
    label: str
    entry: dict
    next_id: str | None
    result: dict


def question_for(state):
    return state["curriculum"].questions[state["submission"].question_id]


def validate(state):
    s = state["submission"]
    return {"correct": grade(question_for(state), s)}


def analyze(state):
    s = state["submission"]
    question = question_for(state)
    label = question["reasons"].get(s.reasoning, "insufficient")
    if not s.skipped and label == "insufficient" and s.reasoning.strip() and s.consent:
        label = llm.analyze(question, s.reasoning, state["correct"], state["curriculum"].rules[question["concept"]])
    return {"label": label if not s.skipped else "unsure"}


def classify(state):
    s, label, correct = state["submission"], state["label"], state["correct"]
    q = question_for(state)
    weights = {"sound": 1 if correct else .4, "trap": .3 if correct else 0, "incomplete": .7}
    summary = f'{q["prompt"]} Answered {s.answer}.'
    if q["kind"] == "choice" and len(q["options"]) == 2:
        summary = f'Chose {s.answer} from {" and ".join(q["options"])}.'
    return {"entry": dict(id=state["attempt_id"], question=s.question_id, concept=q["concept"],
                          correct=correct, label=label, value=weights.get(label), weight=q["weight"],
                          answer_value=None if correct is None else (.7 if correct else 0),
                          confidence=s.confidence, summary=summary)}


def probe(state):
    history = state["history"] + [state["entry"]]
    return {"history": history, "next_id": choose(state["topic"], history, state["curriculum"])}


def diagnose(state):
    return {"result": summaries(state["topic"], state["history"], state["curriculum"])[0]}


graph = StateGraph(Turn)
for fn in (validate, analyze, classify, probe, diagnose):
    graph.add_node(fn.__name__, fn)
graph.add_edge(START, "validate")
graph.add_edge("validate", "analyze")
graph.add_edge("analyze", "classify")
graph.add_edge("classify", "probe")
graph.add_conditional_edges("probe", lambda state: END if state["next_id"] else "diagnose")
graph.add_edge("diagnose", END)
workflow = graph.compile()
