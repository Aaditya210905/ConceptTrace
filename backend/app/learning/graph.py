import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from . import llm
from .curriculum import Note, note_for
from .rag import retrieve


class State(TypedDict, total=False):
    note: Note
    concept: str
    objective: str
    message: str
    history: list
    weakness: str
    mode: str
    use_ai: bool
    documents: list
    reply: str
    provider: str
    next_action: str


def planner(state):
    return {"objective": state["note"].goal}


def strategy(state):
    if state["mode"] != "auto":
        return {}
    message = state["message"].lower()
    if re.search("visual|draw|picture|see it", message):
        mode = "visual"
    elif re.search("confus|again|don't get|don't understand", message):
        mode = "analogy" if state["history"] else "simple"
    elif re.search("example|calculate|calculation", message):
        mode = "example"
    elif "hint" in message:
        mode = "hint"
    elif state["weakness"] == "extension":
        mode = "question"
    elif state["weakness"] and state["weakness"] != "foundation":
        mode = "check"
    else:
        mode = "simple"
    return {"mode": mode}


def retriever(state):
    note = state["note"]
    if note.simulation == "concept":
        return {"documents": [{"source": "Your diagnosis", "text": text} for text in
                              (note.name, note.goal, note.rule, note.example, note.hint,
                               "Common misconception: " + note.trap)]}
    return {"documents": retrieve(state["concept"], state["message"], state["mode"])}


def tutor(state):
    note = state["note"]
    mode = state["mode"]
    fallback = {
        "simple": note.rule,
        "example": note.example,
        "analogy": note.analogy,
        "question": note.question,
        "hint": note.hint,
        "visual": "Try the interactive model. " + note.hint,
        "steps": "1. " + note.rule + "\n2. " + note.example + "\n3. " + note.question,
        "check": "Is this claim true? " + note.trap + "\n\n" + note.question,
    }
    if state["use_ai"]:
        answer = llm.generate(
            "You are a patient tutor. Answer only about the current concept, using only the retrieved notes. "
            "Respond to the latest student message using the chosen teaching mode. Keep it under 100 words. "
            "For a hint do not reveal the answer. For check, test the possible misconception with a counterexample. "
            "For question, ask one transfer question. For visual, guide use of the interactive model. "
            "Do not invent citations or claim the student has mastered a topic. Use $...$ for math.",
            {k: v for k, v in state.items() if k != 'note'},
            llm.TutorResponse,
        )
        if answer:
            return {"reply": answer.reply, "provider": llm.provider()}
    return {"reply": fallback[mode], "provider": "notes"}


def checker(state):
    return {
        "next_action": "visual"
        if state["mode"] in ("visual", "analogy", "check")
        else "question"
    }


def build():
    graph = StateGraph(State)
    previous = START
    for node in (planner, strategy, retriever, tutor, checker):
        graph.add_node(node.__name__, node)
        graph.add_edge(previous, node.__name__)
        previous = node.__name__
    graph.add_edge(previous, END)
    return graph.compile()


workflow = build()


def respond(plan, lesson, chat, history):
    report = plan.report
    weakness = next(
        (
            item["misconception"]
            for item in report["misconceptions"]
            if item["concept_id"] == lesson.concept
        ),
        None,
    )
    if not weakness:
        weakness = (
            "extension"
            if report["initial_score"] >= 80 and not report["weak_concepts"]
            else "foundation"
        )
    with tracing_context(enabled=False):
        result = workflow.invoke(
            {
                "note": note_for(plan, lesson.concept),
                "concept": lesson.concept,
                "message": chat.message,
                "mode": chat.mode,
                "history": history,
                "weakness": weakness,
                "use_ai": chat.use_ai,
            }
        )
    reply = {key: result[key] for key in ("mode", "reply", "provider", "next_action")}
    reply["sources"] = list(
        dict.fromkeys(f"{d['source']} · p. {d['page']}" if "page" in d else d["source"]
                      for d in result["documents"])
    )
    return reply
