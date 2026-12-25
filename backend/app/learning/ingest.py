"""Import a reviewed, single-concept PDF into the learning resource store."""

import argparse
import re

from sqlalchemy import delete
from sqlalchemy.orm import Session

from .curriculum import NOTES
from .models import Resource
from ..core.deployment import is_production
from .repository import demo_engine


def chunks(path, concept, source):
    import pymupdf

    with pymupdf.open(path) as document:
        pages = [page.get_text(sort=True).strip().splitlines() for page in document]
    for i, lines in enumerate(pages):
        for end in (0, -1):
            if (
                lines
                and len(pages) > 1
                and all(p and p[end] == lines[end] for p in pages if p is not lines)
            ):
                lines = lines[1:] if end == 0 else lines[:-1]
        content = "\n".join(
            line for line in lines if not re.fullmatch(r"Page \d+( of \d+)?", line.strip())
        )
        for j in range(0, len(content), 900):
            text = content[j : j + 900].strip()
            if text:
                yield Resource(
                    concept=concept,
                    content=text,
                    metadata_json={
                        "concept_id": concept,
                        "subject": "Mathematics",
                        "language": "English",
                        "difficulty": "Beginner",
                        "source": source,
                        "page": i + 1,
                        "content_type": f"reading-{j // 900 + 1}",
                        "misconception_id": None,
                    },
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("concept", choices=list(NOTES))
    parser.add_argument("path")
    parser.add_argument("source")
    args = parser.parse_args()
    if is_production():
        # Production tables and their access rules are managed by Alembic.
        from ..core.database import engine
    else:
        engine = demo_engine()
        Resource.__table__.create(engine, checkfirst=True)
    rows = list(chunks(args.path, args.concept, args.source))
    if not rows:
        parser.error("The PDF did not contain extractable text.")
    with Session(engine) as session, session.begin():
        session.execute(
            delete(Resource).where(
                Resource.concept == args.concept,
                Resource.metadata_json["source"].as_string() == args.source,
            )
        )
        session.add_all(rows)
    print(f"Imported {len(rows)} chunks. Restart the learning API to index them.")
