import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import main
from curriculum import TOPICS, grade

class Practice(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(main, "DB", Path(temp.name)/"test.db"))
        self.client = self.enterContext(TestClient(main.app))

    def start(self, key="unit"):
        response = self.client.post("/api/start/"+key)
        self.assertEqual(response.status_code, 201)
        self.headers = {"X-Session":response.json()["token"]}

    def send(self, version, **data):
        return self.client.post("/api/submit", headers=self.headers, json=dict(version=version, **data))

    def test_curriculum(self):
        for key, expected in {"unit":"BAB", "count":"ABA", "mixed":"BAB"}.items():
            for pair, answer in zip(TOPICS[key]["pairs"], expected, strict=True):
                self.assertTrue(grade(pair,answer))
            self.start(key)
            self.assertEqual(self.send(0, choice=expected[0], reason=TOPICS[key]["rule"]).json()["stage"],"teach")
            self.send(1, explanation=TOPICS[key]["rule"])
            self.assertEqual(self.send(2, choice=expected[1]).json()["stage"], "report")

    def test_retry(self):
        self.start()
        s = self.send(0,choice="A",reason=TOPICS["unit"]["trap"]).json()
        self.assertEqual(s["results"]["reason"],"trap")
        self.send(1,explanation="Equal wholes are split into more pieces.")
        self.assertEqual(self.send(2,choice="B").json()["stage"], "retry")
        r = self.send(3,choice="B").json()["results"]
        self.assertFalse(r["transfer"])
        self.assertTrue(r["retry"])
        self.assertEqual(self.send(4,choice="B").status_code,409)

    def test_invalid_and_stale(self):
        self.start()
        self.assertEqual(self.send(0, choice="Z").status_code,422)
        self.assertEqual(self.send(0, choice="A").status_code,422)
        self.send(0, choice="B",reason="I'm unsure")
        self.assertEqual(self.send(0,choice="A").status_code,409)
        self.assertEqual(self.send(1,explanation="  ").status_code,422)
        self.assertEqual(self.client.get("/api/session",headers=self.headers).json()["stage"],"teach")
        self.assertEqual(self.client.get("/api/session",headers={"X-Session":"unknown"}).status_code,404)

    @patch.dict(os.environ, LLM_PROVIDER="openai", LLM_API_KEY="test", LLM_MODEL="test-model")
    @patch("backend.app.core.provider.OpenAI")
    def test_ai(self, sdk):
        from coach import Verdict
        args = TOPICS["unit"], "More parts make smaller slices."
        self.assertEqual(main.classify(*args,False),"unreviewed")
        sdk.assert_not_called()
        parse = sdk.return_value.__enter__.return_value.chat.completions.parse
        message = parse.return_value.choices[0].message
        message.refusal = None
        message.parsed = Verdict(label="MATCH")
        self.assertEqual(main.classify(*args,True),"consistent")
        parse.side_effect=TimeoutError("offline")
        self.assertEqual(main.classify(*args,True),"unreviewed")

    def test_prerequisites(self):
        self.start("mixed")
        s = self.send(0, choice="A", reason=TOPICS["mixed"]["trap"]).json()
        self.assertEqual(s["stage"], "probe_unit")
        self.assertNotIn("rule",s)
        self.assertEqual(self.send(5,choice="A").json()["stage"], "probe_count")
        t = self.send(6,choice="A").json()
        self.assertEqual(t["results"]["focus"], TOPICS["unit"]["rule"])
        self.assertEqual(t["stage"], "teach")
