from datetime import UTC

from fastapi import HTTPException
from sqlalchemy import select

from . import assessment
from .curriculum import NOTES, note_for
from .models import Assessment, Event, Lesson, Plan, Result, Teachback
from .repository import event, lessons, one, records
from .schemas import DiagnosisReport
from .teachback import prompt_for


def start_plan(session, owner, diagnosis_id, reader):
    plan = session.scalar(
        select(Plan).where(Plan.owner == owner, Plan.diagnosis_id == diagnosis_id)
    )
    if plan:
        return plan
    report = DiagnosisReport.model_validate(reader(owner, diagnosis_id), from_attributes=True)
    if report.diagnosis_id != diagnosis_id:
        raise HTTPException(404, "Diagnosis report not found")
    weak = [item.concept_id for item in report.weak_concepts]
    priority = [m.concept_id for m in report.misconceptions] + report.recommended_focus
    library = report.materials or NOTES
    available = [k for k in [*weak, *priority, report.topic_id] if k in library]
    if not available:
        raise HTTPException(422, "No learning materials are available for this topic yet.")
    focus = next((k for k in priority if k in library), available[0])
    targets = set(weak or [report.topic_id]) | {focus}
    if report.materials:
        targets.add(report.topic_id)
        targets.update(n["id"] for n in report.knowledge_graph["nodes"] if n["status"] == "unknown")
    if report.total_questions == 0:
        targets.update(report.prerequisite_order)
    order = list(
        dict.fromkeys(
            k for k in [*report.prerequisite_order, *available] if k in targets and k in library
        )
    )
    plan = Plan(
        owner=owner,
        diagnosis_id=diagnosis_id,
        report=report.model_dump(mode="json"),
        focus=focus,
        materials=report.materials,
    )
    session.add(plan)
    session.flush()
    for i, concept in enumerate(order):
        session.add(Lesson(plan_id=plan.id, position=i, concept=concept))
    event(session, plan, "Roadmap created")
    session.commit()
    return plan


def teach_state(session, plan):
    record = one(session, Teachback, plan)
    note = note_for(plan, plan.focus)
    prompt, challenge, criteria = prompt_for(plan.focus, note)
    evaluation = record.evaluation if record else None
    if evaluation and evaluation["provider"] == "checklist":
        # Hide obsolete keyword scores on earlier plans too. Only return the owner's responses.
        evaluation = dict(evaluation, score=None, explained=[], missing=[], misconception=None,
                          criteria=criteria, reference=note.rule,
                          responses=[record.explanation, record.challenge])
    return {
        "prompt": prompt,
        "challenge": challenge if record and record.explanation else None,
        "evaluation": evaluation,
    }


def view(session, plan):
    items = lessons(session, plan)
    report = plan.report
    unlocked = True
    roadmap = []
    for item in items:
        note = note_for(plan, item.concept)
        roadmap.append(
            {
                "id": item.id,
                "concept": item.concept,
                "name": note.name,
                "goal": note.goal,
                "minutes": note.minutes,
                "done": item.done,
                "locked": not unlocked,
            }
        )
        unlocked = unlocked and item.done
    teach = teach_state(session, plan)
    result = one(session, Result, plan)
    questions = records(session, Assessment, plan)
    answered = [q for q in questions if q.choice is not None and not q.retry]
    stage = (
        "progress"
        if result
        else "reassessment"
        if teach["evaluation"]
        else "teach-back"
        if unlocked
        else "tutor"
    )
    baseline = report["initial_score"] if report["total_questions"] else None
    missed = list(
        dict.fromkeys(note_for(plan, q.problem["concept"]).name for q in answered if not q.correct)
    )
    review = []
    if result:
        retries = {q.position: q for q in questions if q.retry}
        for q in sorted(answered, key=lambda a: a.position):
            problem = q.problem
            retry = retries.get(q.position)
            review.append(
                {
                    "prompt": problem["prompt"],
                    "concept": problem["concept"],
                    "name": note_for(plan, problem["concept"]).name,
                    "answer": problem["options"][q.choice],
                    "correct_answer": problem["options"][problem["key"]],
                    "correct": q.correct,
                    "corrected": bool(retry and retry.correct),
                    "explanation": note_for(plan, problem["concept"]).rule,
                }
            )
    return {
        "practice": bool(plan.materials),
        "review": review,
        "id": plan.id,
        "report": report,
        "focus": plan.focus,
        "lessons": roadmap,
        "stage": stage,
        "teach": teach,
        "question": assessment.public_question(assessment.current(session, plan)),
        "completed": sum(item.done for item in items),
        "answered": len(answered),
        "correct": sum(q.correct for q in answered),
        "remaining": missed,
        "result": {
            "final": result.score,
            "assisted": result.assisted_score,
            "recommendation": result.recommendation,
            "improvement": result.score - baseline if baseline is not None and not plan.materials else None,
        }
        if result
        else None,
        "timeline": [
            {"title": row.title, "time": row.created_at.replace(tzinfo=UTC)}
            for row in records(session, Event, plan)
        ],
    }
