"""A session's curriculum and the projection safe to send to a learner."""
from dataclasses import dataclass, field

import networkx as nx

LEGACY_BUDGET = 12  # Preserve the budget of sessions saved before configurable plans.


@dataclass(frozen=True)
class Curriculum:
    catalog: dict
    questions: dict
    rules: dict
    graph: nx.DiGraph
    goals: dict[str, int] = field(default_factory=dict)
    budget: int = LEGACY_BUDGET

    def order(self, topic):
        graph = self.graph.subgraph(nx.ancestors(self.graph, topic) | {topic})
        rank = {c: i for i, c in enumerate(self.catalog)}
        return list(nx.lexicographical_topological_sort(graph, key=rank.get))


def public_question(q, revision):
    return {"question_id": q["id"], "revision": revision, "kind": q["kind"],
            "prompt": q["prompt"], "options": q["options"], "reasons": sorted(q["reasons"])}
