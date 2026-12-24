"""Versioned authored questions. The browser never receives keys or reason labels."""
from dataclasses import dataclass
import json
from fractions import Fraction

import networkx as nx

from ...core.config import ROOT

CATALOG = {row["id"]: row for row in json.loads((ROOT / "contracts/concept-catalog.json").read_text())}
GRAPH = nx.DiGraph()
GRAPH.add_nodes_from(CATALOG)
for concept, info in CATALOG.items():
    for prerequisite in info["prerequisites"]:
        if prerequisite not in CATALOG:
            raise ValueError(prerequisite)
        GRAPH.add_edge(prerequisite, concept)
if not nx.is_directed_acyclic_graph(GRAPH):
    raise ValueError("Cycle in prerequisite graph")

FRACTIONS, LINEAR, SLOPE = TOPICS = ("fraction_comparison", "linear_equations", "slope")
UNIT, COUNT, INVERSE, DIV, CHANGE = (
    "unit_fractions", "numerator_comparison", "inverse_operations", "division", "coordinate_change")
# Code, sound rule, misleading rule, suggested intervention.
RULES = {
    "equal_parts": ("FRACTION_000", "Each share must be the same size.",
                    "Only the number of pieces matters.", "Split a rectangle into four equal areas."),
    "subtraction": ("EQUATION_000", "Subtract the second number from the first in the given order.",
                    "Always take the smaller number from the larger.", "Trace the subtraction on a number line."),
    UNIT: ("FRACTION_001", "More equal parts make each piece smaller.",
           "A larger denominator always makes a larger fraction.", "Compare one piece from two equal wholes."),
    COUNT: ("FRACTION_002", "With equal pieces, more pieces give a larger amount.",
            "Fewer pieces always give a larger amount.", "Count shaded parts of the same size."),
    FRACTIONS: ("FRACTION_003", "I compared both amounts using equal-sized parts.",
                "The larger denominator always wins.", "Convert both fractions to a common denominator."),
    INVERSE: ("EQUATION_001", "Undo the constant first using the opposite operation.",
              "Repeat the same operation to cancel the constant.", "Apply the inverse operation to both sides."),
    LINEAR: ("EQUATION_002", "I isolated the variable and checked by substitution.",
             "Move the constant across without changing its sign.", "Check each step by keeping both sides equal."),
    DIV: ("DIVISION_001", "The result times the divisor equals the original amount.",
          "Division means subtracting the divisor once.", "Check division with multiplication."),
    CHANGE: ("SLOPE_001", "I subtracted the starting coordinate from the ending one.",
             "Changes in coordinates are always positive.", "Trace the direction from start to end."),
    SLOPE: ("SLOPE_002", "I divided the change in y by the change in x.",
            "I divided the change in x by the change in y.", "Label the rise and run before dividing."),
}
BANK = {}


def add(skill, prompt, expected, options=(), kind="number", reason_pair=None):
    index = sum(q["concept"] == skill for q in BANK.values())
    qid = f"{skill}_v1_{index + 1}"
    sound, trap = reason_pair or RULES[skill][1:3]
    reasons = {sound: "sound", trap: "trap", "I’m unsure": "unsure"}
    BANK[qid] = dict(id=qid, concept=skill, prompt=prompt, expected=str(expected),
                     options=list(options), kind=kind, reasons=reasons, weight=1)


for skill, pairs in {
    FRACTIONS: [("3/8", "2/5"), ("3/5", "4/8"), ("5/9", "4/7"), ("1/6", "2/8"),
                ("3/4", "5/7"), ("5/6", "7/9"), ("7/12", "3/5"), ("4/9", "3/7")],
    UNIT: [("1/8", "1/6"), ("1/4", "1/9"), ("1/7", "1/5")],
    COUNT: [("5/8", "3/8"), ("2/7", "4/7"), ("6/9", "5/9")],
}.items():
    for left, right in pairs:
        add(skill, "Which fraction is larger? Assume equal wholes.",
            max((left, right), key=Fraction), (left, right), "choice")

add("equal_parts", "A pizza is cut into four unequal slices. Is each slice one quarter?",
    "No", ["Yes", "No"], "concept")
add("equal_parts", "Which pair of lengths divides a 10 cm strip into halves?",
    "5 and 5 cm", ["4 and 6 cm", "5 and 5 cm"], "concept")
add("equal_parts", "Three children share a cake in thirds. Must their portions be equal?",
    "Yes", ["Yes", "No"], "concept")
for left, right in [(3, 7), (2, 5), (9, 4)]:
    add("subtraction", f"What is {left} − {right}?", left - right)

for expression, answer in [("2x + 3 = 11", 4), ("3x - 2 = 13", 5), ("4x + 5 = 17", 3),
                           ("2x - 6 = -10", -2), ("5x + 1 = 11", 2), ("4x + 2 = 4", "1/2"),
                           ("7x - 1 = 20", 3), ("6x + 8 = 5", "-1/2")]:
    add(LINEAR, f"Solve for x.  {expression}", answer)
add(INVERSE, "To isolate x in x + 3 = 8, what should you do to both sides?",
    "Subtract 3", ["Add 3", "Subtract 3"], "concept")
add(INVERSE, "A student adds 4 to both sides of x − 4 = 9. Is that step valid?",
    "Yes", ["Yes", "No"], "error")
add(INVERSE, "Which step cancels +7 in 3x + 7 = 19?", "Subtract 7", ["Subtract 7", "Add 7"], "choice")
for a, b in [(8, 2), (15, 3), (6, 4)]:
    add(DIV, f"What is {a} ÷ {b}?", Fraction(a, b))
for x, y, u, v in [(1, 2, 4, 8), (1, 5, 3, 1), (0, 1, 4, 3), (2, 7, 5, 7),
                   (3, 4, 1, 10), (1, 0, 5, -2), (2, 2, 3, 6), (-2, 2, 2, 8)]:
    add(SLOPE, f"Find the slope from ({x}, {y}) to ({u}, {v}).", Fraction(v-y, u-x))
for axis, start, end in [("y", 8, 2), ("x", 1, 4), ("y", 2, -1)]:
    add(CHANGE, f"What is the signed change in {axis} from {start} to {end}?", end-start)


@dataclass(frozen=True)
class Curriculum:
    catalog: dict
    questions: dict
    rules: dict
    graph: nx.DiGraph

    def order(self, topic):
        graph = self.graph.subgraph(nx.ancestors(self.graph, topic) | {topic})
        rank = {c: i for i, c in enumerate(self.catalog)}
        return list(nx.lexicographical_topological_sort(graph, key=rank.get))


AUTHORED = Curriculum(CATALOG, BANK, RULES, GRAPH)


def public_question(q, revision):
    return {"question_id": q["id"], "revision": revision, "kind": q["kind"],
            "prompt": q["prompt"], "options": q["options"], "reasons": sorted(q["reasons"])}
