from typing import TypedDict
import networkx as nx
from langgraph.graph import END, START, StateGraph

from ...core import llm
from ..curriculum.bank import BANK, CATALOG, GRAPH, RULES, order
from ..schemas import Submission
from ..validators.math import grade

LIMIT = 8


def summaries(topic, history):
    ids = order(topic)
    weak, strong, findings, nodes, details = [], [], [], [], {}
    for skill in ids:
        rows = [a for a in history if a["concept"] == skill]
        scored = [a for a in rows if a["value"] is not None]
        traps = [a for a in scored if a["label"] == "trap"]
        count = len(scored)
        score, status = None, "unknown"
        if count >= 2:
            score = round(100 * sum(a["value"] * a["weight"] for a in scored)
                          / sum(a["weight"] for a in scored), 2)
            status = "strong" if score >= 80 else "developing" if score >= 50 else "needs_review"
        nodes.append(dict(id=skill, status=status, mastery_score=score))
        details[skill] = dict(attempts=len(rows), correct=sum(a["correct"] is True for a in rows),
                              description=CATALOG[skill]["description"])
        basic = dict(concept_id=skill, concept_name=CATALOG[skill]["name"],
                     mastery_score=score, evidence_count=count)
        if status == "strong":
            strong.append(basic)
        if status != "needs_review":
            continue
        rule = RULES[skill]
        if len(traps) >= 2:
            explanation = f'On {len(traps)} checks your explanation suggested this rule. “{rule[2]}”'
            findings.append(dict(misconception_id=rule[0], concept_id=skill, misconception=rule[2],
                                 evidence=" ".join(a["summary"] for a in traps),
                                 supporting_attempt_ids=[a["id"] for a in traps],
                                 recommended_intervention=rule[3]))
        else:
            explanation = "Your answers and method did not consistently agree. Check the calculation steps."
        weak.append(dict(**basic, explanation=explanation, priority="Medium",
                         confidence=("High" if count >= 3 else "Medium") if len(traps)==count else "Low"))
    gaps = {w["concept_id"] for w in weak}
    roots = []
    for w in weak:
        if not nx.ancestors(GRAPH, w["concept_id"]) & gaps:
            roots.append(w["concept_id"])
            w["priority"] = "High"
    graded = [a for a in history if a["correct"] is not None]
    correct = sum(a["correct"] for a in graded)
    return dict(weak_concepts=weak, strong_concepts=strong, misconceptions=findings,
                root_causes=roots, prerequisite_order=ids, recommended_focus=[i for i in ids if i in gaps],
                initial_score=round(100 * correct / max(len(graded), 1), 2),
                total_questions=len(graded), correct_answers=correct,
                knowledge_graph=dict(nodes=nodes, edges=[dict(source=a, target=b)
                                     for a,b in GRAPH.subgraph(ids).edges])), details


def choose(topic, history):
    if len(history) >= LIMIT:
        return None
    seen = {a["question"] for a in history}
    last = history[-1]
    prerequisites = CATALOG[topic]["prerequisites"]
    counts = {c: sum(a["concept"] == c and a["value"] is not None for a in history)
              for c in prerequisites + [topic]}
    probes = any(a["correct"] is False or a["label"] == "trap" for a in history)
    unchecked = [c for c in prerequisites if counts[c] < 2] if probes else []
    contradiction = last["correct"] and last["label"] == "trap"
    if len(history) >= 5 and not contradiction and not unchecked and (probes or counts[topic] >= 2):
        return None
    preferred = []
    if contradiction:
        preferred.append(last["concept"])
    elif last["confidence"] <= 2 or last["value"] is None or last["label"] == "sound" and not last["correct"]:
        preferred.append(last["concept"])
    for skill in preferred + unchecked + [topic] + prerequisites:
        for qid, q in BANK.items():
            if q["concept"] == skill and qid not in seen:
                return qid
    return None


class Turn(TypedDict, total=False):
    topic: str
    submission: Submission
    attempt_id: str
    history: list
    correct: bool | None
    label: str
    entry: dict
    next_id: str | None
    result: dict


def validate(state):
    s = state["submission"]
    return {"correct": grade(BANK[s.question_id], s)}


def analyze(state):
    s = state["submission"]
    question = BANK[s.question_id]
    label = question["reasons"].get(s.reasoning, "insufficient")
    if not s.skipped and label == "insufficient" and s.reasoning.strip() and s.consent:
        label = llm.analyze(question, s.reasoning, state["correct"], RULES[question["concept"]])
    return {"label": label if not s.skipped else "unsure"}


def classify(state):
    s, label, correct = state["submission"], state["label"], state["correct"]
    q = BANK[s.question_id]
    weights = {"sound": 1 if correct else .4, "trap": .3 if correct else 0, "incomplete": .7}
    summary = (f'Chose {s.answer} from {" and ".join(q["options"])}.' if q["kind"] == "choice"
               else f'{q["prompt"]} Answered {s.answer}.')
    return {"entry": dict(id=state["attempt_id"], question=s.question_id, concept=q["concept"],
                          correct=correct, label=label, value=weights.get(label), weight=q["weight"],
                          confidence=s.confidence, summary=summary)}


def probe(state):
    history = state["history"] + [state["entry"]]
    return {"history": history, "next_id": choose(state["topic"], history)}


def diagnose(state):
    return {"result": summaries(state["topic"], state["history"])[0]}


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
