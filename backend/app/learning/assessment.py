"""The server owns every answer, hint and transition. No model is used for grading."""

import random
from fractions import Fraction

from .curriculum import NOTES, note_for
from .models import Assessment, Result
from .repository import event, records

TOTAL = 5
rng = random.SystemRandom()


def question(concept, prompt, right, wrong, hint=None):
    options = [str(right), *map(str, wrong)]
    assert len(set(options)) == len(options)
    rng.shuffle(options)
    return dict(
        concept=concept,
        prompt=prompt,
        options=options,
        key=options.index(str(right)),
        hint=hint or NOTES[concept].hint,
    )


def compare(concept, left, right, prompt):
    a, b = Fraction(*left), Fraction(*right)
    values = [f"{n}/{d}" for n, d in (left, right)]
    i = int(b > a)
    assert a != b
    return question(
        concept,
        prompt + " " + " or ".join(values) + "?",
        values[i],
        [values[1 - i], "They are equal"],
    )


def practice(plan, position):
    # Review the focus and target first. Each generated course has at least
    # two skills with two distinct questions and one rule check per skill.
    ids = list(dict.fromkeys([plan.focus, plan.report["topic_id"],
                              *plan.report["prerequisite_order"]]))
    bank = []
    for cid in ids:
        note = note_for(plan, cid)
        items = plan.materials[cid]["items"]
        checks = [question(cid, f"Which statement best explains {note.name}?",
                           note.rule, [note.trap], note.hint)]
        for item in items[1:] + items[:1]:
            right = item["expected"]
            wrong = [o for o in item["options"] if o != right]
            if not wrong:
                value = Fraction(right)
                wrong = [value + 1, value - 1]
            checks.append(question(cid, item["prompt"], right, wrong, note.hint))
        bank.append(checks)
    return [q for group in zip(*bank) for q in group][position]


def problems(plan, previous):
    if plan.materials:
        return practice(plan, len(previous))
    family = NOTES[plan.focus].simulation
    # An early error brings the reasoning probe forward. Every first attempt
    # still covers the same five objectives so scores stay comparable.
    i = len(previous)
    if i in (1, 2) and previous[0].correct is False:
        i = 3 - i
    if family == "fractions":
        base = (
            "unit_fractions" if plan.focus != "fraction_comparison" else "fraction_comparison"
        )
        bank = [
            compare(base, (1, 11), (1, 7), "Which is greater,")
            if base == "unit_fractions"
            else compare(base, (4, 7), (5, 11), "Which is greater,"),
            compare(
                "fraction_comparison",
                (5, 12),
                (3, 7),
                "Two equally sized cakes are shared. Which share is larger,",
            ),
            question(
                "denominator",
                "Why is 1/9 smaller than 1/5 of the same whole?",
                "Nine equal pieces are each smaller than five equal pieces.",
                [
                    "Nine is a larger number, so the fraction is larger.",
                    "All pieces with numerator one are equal.",
                ],
            ),
            question(
                "equivalent_fractions",
                "Which fraction covers exactly as much as 3/7?",
                "9/21",
                ["6/10", "3/21"],
            ),
            question(
                "fraction_comparison",
                "Which example disproves the claim that a larger numerator always gives a larger fraction?",
                "5/12 is less than 4/6",
                ["5/6 is greater than 4/6", "6/8 is greater than 2/8"],
            ),
        ]
        if len(plan.report["weak_concepts"]) == 1 and plan.focus == "unit_fractions":
            bank[1] = compare(
                base, (1, 3), (1, 13), "Which share of an equal-sized pie is larger,"
            )
            bank[3] = compare(base, (1, 15), (1, 12), "Which share is greater,")
            bank[4] = question(
                base,
                "Which example disproves ‘a larger denominator always means a larger amount’?",
                "1/4 is greater than 1/11",
                ["1/5 is greater than 1/3", "1/8 equals 1/6"],
            )
    elif family == "algebra":

        def equation(a, b, c):
            x = Fraction(c - b, a)
            return question(
                "linear_equations",
                f"Solve {a}x + {b} = {c}. What is x?",
                x,
                [x + 1, x - 2, c - b],
            )

        bank = [
            equation(3, 5, 26),
            equation(4, 7, 27),
            question(
                "inverse_operations",
                "Which change preserves the solution of 5x + 3 = 23?",
                "Subtract 3 on both sides",
                ["Subtract 3 from the left only", "Divide only 5x by 5"],
            ),
            question(
                "linear_equations",
                "Two equal tickets plus a ₹9 fee cost ₹31. How much is one ticket?",
                (31 - 9) // 2,
                [20, 22, 10],
            ),
            question(
                "inverse_operations",
                "A student writes 4x + 8 = 20, then x + 8 = 5. What went wrong?",
                "They did not divide the 8 by 4.",
                [
                    "They should multiply the 8 by 4.",
                    "Nothing, the equations are equivalent.",
                ],
            ),
        ]
    else:

        def slope(x, y, u, v):
            m = Fraction(v - y, u - x)
            return question(
                "slope",
                f"Find the slope from ({x}, {y}) to ({u}, {v}).",
                m,
                [-m, 1 / m, 0],
            )

        bank = [
            slope(-1, 2, 2, 11),
            slope(1, 5, 5, 3),
            question(
                "slope",
                "Why is the slope through (4, 1) and (4, 9) undefined?",
                "The horizontal change is zero.",
                ["The rise is zero.", "Both coordinates change."],
            ),
            question(
                "slope",
                "A ramp rises 3 m over 12 horizontal meters. What is its slope?",
                Fraction(3, 12),
                [4, 9, 15],
            ),
            question(
                "slope",
                "Which line is a counterexample to ‘all lines have nonzero slope’?",
                "A horizontal line",
                ["A vertical line", "A line rising from left to right"],
            ),
        ]
    return bank[i]


def current(session, plan):
    return next((q for q in records(session, Assessment, plan) if q.choice is None), None)


def public_question(row):
    if not row:
        return None
    return {
        "id": row.id,
        "number": row.position + 1,
        "total": TOTAL,
        "retry": row.retry,
        "prompt": row.problem["prompt"],
        "options": row.problem["options"],
        "hint": row.problem["hint"] if row.retry else None,
    }


def advance(session, plan):
    rows = records(session, Assessment, plan)
    original = sorted((r for r in rows if not r.retry), key=lambda r: r.position)
    retries = [r for r in rows if r.retry]
    if len(original) < TOTAL:
        session.add(
            Assessment(
                plan_id=plan.id,
                position=len(original),
                retry=False,
                problem=problems(plan, original),
            )
        )
    else:
        missed = [r for r in original if not r.correct]
        if len(retries) < len(missed):
            q = missed[len(retries)]
            session.add(
                Assessment(
                    plan_id=plan.id, position=q.position, retry=True, problem=q.problem
                )
            )
        else:
            right = TOTAL - len(missed)
            restored = sum(r.correct for r in retries)
            remaining = [note_for(plan, r.problem["concept"]).name for r in retries if not r.correct]
            if len(remaining) > 1:
                action = (
                    "Return to the foundations in "
                    + note_for(plan, plan.focus).name
                    + ". Try explaining each step with the simulator."
                )
            elif remaining:
                action = "Revisit " + remaining[0] + " with a worked example."
            elif right >= 4:
                action = "Try a new challenge. Teach a friend using a new example."
            else:
                action = (
                    "Practice without hints next, starting with "
                    + note_for(plan, missed[0].problem["concept"]).name
                    + "."
                )
            session.add(
                Result(
                    plan_id=plan.id,
                    score=right * 100 // TOTAL,
                    assisted_score=(right + restored) * 100 // TOTAL,
                    recommendation=action,
                )
            )
            event(session, plan, "Reassessment completed")
    session.flush()
    return public_question(current(session, plan))
