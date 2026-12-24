from sqlalchemy import select
from .bank import BANK, CATALOG, GRAPH, RULES
from .. import models as m
from ...core.database import engine


def seed():
    with engine.begin() as db:
        def insert_missing(table, rows):
            keys = list(table.primary_key.columns)
            # Limit the lookup to the authored catalog as private generated banks grow.
            ids = {r[keys[0].name] for r in rows}
            existing = set(db.execute(select(*keys).where(keys[0].in_(ids))))
            missing = [r for r in rows if tuple(r[k.name] for k in keys) not in existing]
            if missing:
                db.execute(table.insert(), missing)

        insert_missing(m.catalog, [dict(id=k, name=v["name"]) for k,v in CATALOG.items()])
        insert_missing(m.concepts, [dict(id=k, payload=v) for k,v in CATALOG.items()])
        insert_missing(m.edges, [dict(source=a, target=b) for a,b in GRAPH.edges])
        insert_missing(m.misconceptions, [dict(id=r[0], concept_id=k, payload={"rule":r[2], "focus":r[3]})
                                           for k,r in RULES.items()])
        insert_missing(m.questions, [dict(id=k, concept_id=q["concept"], payload=q) for k,q in BANK.items()])


if __name__ == "__main__":
    seed()
