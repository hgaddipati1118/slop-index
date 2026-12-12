"""Offline checks for the opt-in Super adapter. No real credential or network used."""
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch
import urllib.error


PATH = Path(__file__).resolve().parents[1] / "providers.py"
SPEC = importlib.util.spec_from_file_location("providers_super_test", PATH)
providers = importlib.util.module_from_spec(SPEC)
# Exercise the custom adapter without requiring an installed LiteLLM package.
with patch.dict(sys.modules, {"litellm": types.ModuleType("litellm")}), patch.dict(os.environ, {}, clear=True):
    SPEC.loader.exec_module(providers)


class Response:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def read(self):
        return self.body if isinstance(self.body, bytes) else json.dumps(self.body).encode()


class SuperProviderTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"STEALTHGPT_API_KEY": "unit-test-key"}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def call(self, effects, system="System scaffold", user="User brief"):
        opener = Mock()
        opener.open.side_effect = effects
        with patch("urllib.request.build_opener", return_value=opener) as build:
            result = providers.generate("stealthgpt-super", system, user)
        return result, opener, build

    def test_opt_in_and_no_fabricated_token_price(self):
        self.assertIn("stealthgpt-super", providers.OPT_IN)
        self.assertEqual(providers.MODELS["stealthgpt-super"], "stealthgpt/super")
        self.assertNotIn("stealthgpt-super", providers.PRICES)

    def test_payload_verbatim_text_and_word_pricing(self):
        text = "  Written output.\n\nSecond paragraph.\n"
        (returned, usage), opener, build = self.call([Response({
            "result": text, "wordsSpent": 30, "billingMode": "prepaid",
            "meteredChargedCredits": 0, "remainingCredits": 999999})])
        request = opener.open.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(payload, {
            "prompt": "System scaffold\n\nUser brief", "model": "super", "rephrase": False,
            "writingMode": "default", "qualityMode": "quality", "outputFormat": "text"})
        self.assertEqual(request.get_header("Api-token"), "unit-test-key")
        self.assertEqual(request.full_url, "https://www.stealthgpt.ai/api/stealthify")
        self.assertEqual(opener.open.call_args.kwargs["timeout"], providers.TIMEOUT)
        self.assertEqual(returned, text)
        self.assertEqual(usage["input_words"], 4)
        self.assertEqual(usage["output_words"], 4)
        self.assertAlmostEqual(usage["cost_usd"], .004)
        self.assertTrue(usage["cost_estimated"])
        self.assertIsNone(usage["prompt_tokens"])
        self.assertIsNone(usage["completion_tokens"])
        self.assertEqual(usage["service_words_spent"], 30)
        self.assertEqual(usage["metered_charged_credits"], 0)
        self.assertNotIn("remainingCredits", usage)
        self.assertNotIn("unit-test-key", json.dumps(usage))
        self.assertIsNone(build.call_args.args[0].redirect_request(None, None, 302, "", {}, "https://example.org"))

    def test_key_is_read_at_call_time_and_missing_key_stops_before_network(self):
        with patch.dict(os.environ, {}, clear=True), patch("urllib.request.build_opener") as build:
            with self.assertRaisesRegex(RuntimeError, "STEALTHGPT_API_KEY is not set"):
                providers.generate("stealthgpt-super", "s", "u")
        build.assert_not_called()

    def test_429_retry_after_and_500_backoff(self):
        rate = urllib.error.HTTPError("https://www.stealthgpt.ai", 429, "rate", {"Retry-After": "0.5"}, io.BytesIO())
        failure = urllib.error.HTTPError("https://www.stealthgpt.ai", 500, "error", {}, io.BytesIO())
        with patch.object(providers.time, "sleep") as sleep:
            (text, _), opener, _ = self.call([rate, failure, Response({"result": "done"})])
        self.assertEqual(text, "done")
        self.assertEqual(opener.open.call_count, 3)
        self.assertEqual([x.args[0] for x in sleep.call_args_list], [.5, 2])

    def test_nonretryable_http_error_does_not_expose_body(self):
        error = urllib.error.HTTPError("https://www.stealthgpt.ai", 401, "error", {}, io.BytesIO(b"unit-test-key"))
        with patch.object(providers.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "stealthgpt-super HTTP 401") as raised:
                self.call([error])
        self.assertNotIn("unit-test-key", str(raised.exception))
        sleep.assert_not_called()

    def test_retry_exhaustion(self):
        errors = [urllib.error.HTTPError("https://www.stealthgpt.ai", 503, "error", {}, io.BytesIO()) for _ in range(3)]
        with patch.object(providers.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "stealthgpt-super HTTP 503"):
                self.call(errors)
        self.assertEqual(sleep.call_count, 2)

    def test_timeouts_and_connection_errors_are_safe(self):
        for error in [TimeoutError("unit-test-key"), urllib.error.URLError("unit-test-key")]:
            with self.subTest(error=type(error).__name__):
                with self.assertRaisesRegex(RuntimeError, "timed out or could not connect") as raised:
                    self.call([error])
                self.assertNotIn("unit-test-key", str(raised.exception))

    def test_invalid_json_and_missing_text(self):
        for response in [Response(b"not JSON"), Response([]), Response({}), Response({"result": "  "})]:
            with self.subTest(response=response.body):
                with self.assertRaises(RuntimeError):
                    self.call([response])


if __name__ == "__main__":
    unittest.main()
