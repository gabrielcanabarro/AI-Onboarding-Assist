"""Offline tests: no provider credentials or network calls."""
import unittest
from unittest.mock import patch

import assistant


def openai_result():
    return {"status": "completed", "output": [{"type": "message", "content": [
        {"type": "output_text", "text": "Example", "annotations": [
            {"type": "url_citation", "url": "https://company.example"}]}]}]}


def claude_result():
    return {"stop_reason": "end_turn", "content": [
        {"type": "text", "text": "Example", "citations": [
            {"type": "web_search_result_location", "url": "https://company.example"}]}]}


class ProviderTests(unittest.TestCase):
    def test_openai_legacy_config(self):
        with patch.dict(assistant.os.environ, {"OPENAI_API_KEY": "test", "OPENAI_MODEL": "test-model"}, clear=True):
            self.assertIsInstance(assistant.Intelligence().backend, assistant.OpenAIProvider)

    def test_openai_model_override(self):
        with patch.dict(assistant.os.environ, {"LLM_PROVIDER": "openai", "LLM_MODEL": "chosen", "OPENAI_API_KEY": "test"}, clear=True):
            self.assertEqual(assistant.Intelligence().backend.model, "chosen")

    def test_claude_needs_no_openai_key(self):
        with patch.dict(assistant.os.environ, {"LLM_PROVIDER": "anthropic", "LLM_MODEL": "chosen", "ANTHROPIC_API_KEY": "test"}, clear=True):
            self.assertIsInstance(assistant.Intelligence().backend, assistant.ClaudeProvider)

    def test_unknown_provider_rejected(self):
        with patch.dict(assistant.os.environ, {"LLM_PROVIDER": "unknown"}, clear=True):
            with self.assertRaises(ValueError):
                assistant.Intelligence()

    def test_missing_claude_credentials_rejected(self):
        with patch.dict(assistant.os.environ, {"LLM_PROVIDER": "anthropic", "LLM_MODEL": "chosen", "OPENAI_API_KEY": "test"}, clear=True):
            with self.assertRaisesRegex(ValueError, "ANTHROPIC_API_KEY"):
                assistant.Intelligence()

    def test_openai_only_public_call_has_web_search(self):
        provider = assistant.OpenAIProvider("test-model", "test")
        with patch("assistant.request_json", return_value=openai_result()) as req:
            provider.ask("instructions", "public", web=True)
            self.assertEqual(req.call_args.kwargs["payload"]["tools"], [{"type": "web_search"}])
            provider.ask("instructions", "private")
            self.assertNotIn("tools", req.call_args.kwargs["payload"])
            self.assertFalse(req.call_args.kwargs["payload"]["store"])

    def test_claude_public_research_uses_native_search_and_citations(self):
        provider = assistant.ClaudeProvider("test-model", "test")
        with patch("assistant.request_json", return_value=claude_result()) as req:
            self.assertEqual(provider.ask("instructions", "public", web=True), ("Example", ["https://company.example"]))
            self.assertEqual(req.call_args.args[1], "https://api.anthropic.com/v1/messages")
            self.assertEqual(req.call_args.kwargs["extra_headers"]["x-api-key"], "test")
            self.assertEqual(req.call_args.kwargs["payload"]["tools"][0]["name"], "web_search")

    def test_claude_private_summary_has_no_tools(self):
        provider = assistant.ClaudeProvider("test-model", "test")
        with patch("assistant.request_json", return_value={"stop_reason": "end_turn", "content": [{"type": "text", "text": "Summary"}]}) as req:
            self.assertEqual(provider.ask("instructions", "private transcript"), ("Summary", []))
            self.assertNotIn("tools", req.call_args.kwargs["payload"])

    def test_claude_continues_paused_public_search(self):
        paused = {"stop_reason": "pause_turn", "content": [{"type": "server_tool_use", "id": "test-call", "name": "web_search", "input": {"query": "example"}}]}
        with patch("assistant.request_json", side_effect=[paused, claude_result()]) as req:
            result = assistant.ClaudeProvider("test-model", "test").ask("instructions", "public", web=True)
            self.assertEqual(req.call_count, 2)
            self.assertEqual(req.call_args.kwargs["payload"]["messages"][-1]["content"], paused["content"])
            self.assertEqual(result[1], ["https://company.example"])

    def test_claude_incomplete_output_rejected(self):
        with self.assertRaises(assistant.ApiError):
            assistant.claude_response_text([{"stop_reason": "max_tokens", "content": [{"type": "text", "text": "Partial"}]}])

    def test_claude_paused_private_output_rejected(self):
        with patch("assistant.request_json", return_value={"stop_reason": "pause_turn", "content": [{"type": "text", "text": "Partial"}]}) as req:
            with self.assertRaises(assistant.ApiError):
                assistant.ClaudeProvider("test-model", "test").ask("instructions", "private")
            self.assertEqual(req.call_count, 1)

    def test_uncited_research_is_not_passed_as_factual_context(self):
        ai = object.__new__(assistant.Intelligence)
        with patch.object(ai, "ask", return_value=("Unverified claimed fact", [])):
            result, sources = ai.research("company.example", "Example")
            self.assertNotIn("Unverified claimed fact", result)
            self.assertEqual(sources, [])


if __name__ == "__main__":
    unittest.main()
