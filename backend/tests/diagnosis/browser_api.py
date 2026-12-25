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
    with patch.object(provider, "review", return_value=test_api.generated_plan()):
        uvicorn.run(test_api.app, host="127.0.0.1", port=8056, access_log=False)
