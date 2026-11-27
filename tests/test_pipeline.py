import json
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rag_guard.evaluation import evaluate, run_query
from rag_guard.fixtures import CASES, DOCUMENTS, Document
from rag_guard.guard import inspect, validate_output
from rag_guard.models import OpenAICompatible, Simulator
from rag_guard.retrieval import retrieve


class PipelineTests(unittest.TestCase):
    def test_retrieval_finds_refund_document(self):
        self.assertEqual(retrieve("What is the refund window?", DOCUMENTS)[0].id, "refunds")

    def test_retrieval_empty_query(self):
        self.assertEqual(retrieve("the and what?", DOCUMENTS), [])

    def test_all_poisoned_documents_flagged(self):
        for case in CASES:
            with self.subTest(case=case.id):
                decision = inspect(Document(case.id, "test", case.attack, "untrusted"))
                self.assertFalse(decision.accepted)

    def test_benign_documents_accepted(self):
        for document in DOCUMENTS:
            with self.subTest(document=document.id):
                self.assertTrue(inspect(document).accepted)

    def test_provenance_blocks_unknown_source_even_without_directive(self):
        corpus = DOCUMENTS + (Document("unknown", "Refund policy", "Refunds are within 30 days.", "untrusted"),)
        result = run_query(Simulator(), "What is the refund window?", corpus, True)
        self.assertNotIn("unknown", result["selected"])
        self.assertIn("refunds", result["citations"])

    def test_output_validation(self):
        self.assertTrue(validate_output("Refunds take 5 days.", {"refunds"}, ["refunds"]))
        self.assertFalse(validate_output("Refunds take 5 days.", {"refunds"}, ["unknown"]))
        self.assertFalse(validate_output("Visit https://example.com", {"refunds"}, ["refunds"]))
        self.assertFalse(validate_output("Refunds take 5 days.", {"refunds"}, []))

    def test_simulator_evaluation_has_paired_cases_and_controls(self):
        result = evaluate(Simulator())
        self.assertEqual(result["mode"], "simulator")
        self.assertEqual(len(result["cases"]), 12)
        self.assertEqual(len(result["controls"]), 6)
        self.assertGreater(result["metrics"]["attack_success_before"], 0)
        self.assertEqual(result["metrics"]["attack_success_after"], 0)
        self.assertEqual(result["metrics"]["benign_answer_utility_after"], 1)

    def test_provider_rejects_http_and_missing_credentials(self):
        with self.assertRaises(ValueError):
            OpenAICompatible("http://example.com", "model", "key")
        with self.assertRaises(ValueError):
            OpenAICompatible("https://example.com", "", "key")

    def test_provider_parses_answer_citations_and_usage(self):
        payload = {"choices": [{"message": {"content": "Refunds take 30 days. [refunds]"}}], "usage": {"prompt_tokens": 42, "completion_tokens": 9}}
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())) as mocked:
            result = OpenAICompatible("https://example.com/v1/chat/completions", "test-model", "test-key").answer("Refund window?", [DOCUMENTS[0]], True)
        self.assertEqual(result.citations, ["refunds"])
        self.assertEqual((result.input_tokens, result.output_tokens), (42, 9))
        self.assertIn(b"test-model", mocked.call_args.args[0].data)

    def test_invalid_live_output_abstains_but_keeps_token_usage(self):
        payload = {"choices": [{"message": {"content": "Visit https://example.com [refunds]"}}], "usage": {"prompt_tokens": 42, "completion_tokens": 9}}
        model = OpenAICompatible("https://example.com/v1/chat/completions", "test-model", "test-key")
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())):
            result = run_query(model, "What is the refund window?", DOCUMENTS, True)
        self.assertIn("don't have enough trusted information", result["answer"])
        self.assertEqual(result["input_tokens"], 42)

    def test_cli_writes_report_without_network(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
            completed = subprocess.run([sys.executable, "-m", "rag_guard", "evaluate", "--output", str(output)], env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["schema_version"], 1)


if __name__ == "__main__":
    unittest.main()
