"""Loopback-only Playwright host. Use temporary SQLite and a fixed model response."""

import os
import sys
from pathlib import Path
from unittest.mock import patch

import uvicorn

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    os.environ.update(FRONTEND_URL="http://127.0.0.1:3056", LEARNING_LLM="off",
                      QDRANT_URL="", LEARNING_EMBEDDINGS="lexical", ASSEMBLYAI_API_KEY="")
    import test_api
    from app.core import config, provider

    if not config.LOCAL:
        raise RuntimeError("Browser tests require a temporary local database.")
    os.environ.update(LLM_PROVIDER="openai", LLM_MODEL="fixture", LLM_API_KEY="test")
    def sample(instructions, data, schema, **kwargs):
        if data.get("topic") != "Comparing fractions":
            return test_api.generated_plan()
        return schema.model_validate({"assessment": {
            "subject": "Mathematics",
            "target": {
                "name": "Compare fractions", "description": "Compare two fractions.",
                "principle": "For equal positive numerators, a smaller denominator means a larger fraction.",
                "misconception": "The larger denominator gives the larger fraction.",
                "practice": "Compare the shaded parts of equal bars.",
                "questions": [
                    dict(prompt="Is one fourth greater than one eighth?", answer="Yes", distractors=["No"]),
                    dict(prompt="1/8 is greater than 1/4.", answer="False", distractors=["True"]),
                    dict(prompt="Is one third larger than one sixth?", answer="Yes", distractors=["No"]),
                ],
            },
            "prerequisites": [{
                "name": "Equal parts", "description": "Recognize equal parts.",
                "principle": "Check that the pieces are equal.",
                "misconception": "Ignore the sizes of the pieces.",
                "practice": "Check the widths.",
                "questions": [
                    dict(prompt="Do halves split a whole equally?", answer="Yes", distractors=["No"]),
                    dict(prompt="Does a quarter mean one of four equal parts?", answer="Yes", distractors=["No"]),
                ],
            }],
        }})

    with patch.object(provider, "review", side_effect=sample):
        uvicorn.run(test_api.app, host="127.0.0.1", port=8056, access_log=False)
