import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from Agent_Builder.llm import make_fcc_litellm_responder, make_litellm_responder


NEMOTRON = "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"


def completion(*calls, reason="tool_calls"):
    message = SimpleNamespace(content=None, tool_calls=[
        SimpleNamespace(function=SimpleNamespace(name=name, arguments=args)) for name, args in calls
    ])
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=reason)])


class TestCodingRetry(unittest.TestCase):
    def setUp(self):
        self.llm = Mock()
        self.enterContext(patch.dict(sys.modules, {"litellm": self.llm}))
        self.enterContext(patch.dict(os.environ, {"NVIDIA_NIM_API_KEY": "offline-test"}))
        self.respond = make_fcc_litellm_responder(
            model="nvidia_nim/primary", fcc_base_url=None,
            fallback_providers=[("nvidia", "nvidia_nim/secondary")],
        )
        self.prompt = {"agent": "coding_agent", "remaining_timeout_seconds": 300}

    def test_blank_stream_recovers_both_calls_without_changing_prompt(self):
        self.llm.stream_chunk_builder.return_value = completion(reason="length")
        self.llm.completion.side_effect = [[object()], completion(
            ("read_shared_artifact", '{"artifact_key":"acceptance_test_spec"}'),
            ("read_shared_artifact", '{"artifact_key":"game_architecture_spec"}'),
        )]
        result = self.respond(self.prompt)
        requests = [c.kwargs for c in self.llm.completion.call_args_list]
        self.assertEqual([r["stream"] for r in requests], [True, False])
        self.assertEqual(requests[0]["messages"], requests[1]["messages"])
        self.assertEqual(requests[0]["model"], requests[1]["model"])
        self.assertNotIn("_retry_without_stream", self.prompt)
        self.assertEqual(len(result["tool_calls"]), 2)

    def test_no_chunks_then_no_choices_still_falls_back(self):
        self.llm.completion.side_effect = [[], SimpleNamespace(choices=[]), [object()]]
        self.llm.stream_chunk_builder.return_value = completion(("write_generated_py_file", "{}"))
        self.assertEqual(self.respond(self.prompt)["tool"], "write_generated_py_file")
        requests = [c.kwargs for c in self.llm.completion.call_args_list]
        self.assertEqual([r["stream"] for r in requests], [True, False, True])
        self.assertEqual(requests[-1]["model"], "nvidia_nim/secondary")

    def test_nearly_exhausted_budget_stops_after_empty_stream(self):
        self.llm.completion.return_value = []
        with self.assertRaisesRegex(RuntimeError, "Empty completion"):
            self.respond({**self.prompt, "remaining_timeout_seconds": 5})
        self.llm.completion.assert_called_once()

    def test_nemotron_coding_length_switches_directly_to_unmodified_fallback(self):
        respond = make_fcc_litellm_responder(
            model=NEMOTRON, fcc_base_url=None,
            fallback_providers=[("nvidia", "nvidia_nim/secondary")],
        )
        self.llm.completion.return_value = [object()]
        self.llm.stream_chunk_builder.side_effect = [
            completion(reason="length"), completion(("write_generated_py_file", "{}")),
        ]
        result = respond(self.prompt)
        self.assertEqual(result["tool"], "write_generated_py_file")
        primary, fallback = [c.kwargs for c in self.llm.completion.call_args_list]
        self.assertEqual(primary["max_tokens"], 16384)
        self.assertEqual(primary["extra_body"], {"chat_template_kwargs": {"enable_thinking": False}})
        self.assertEqual(fallback["model"], "nvidia_nim/secondary")
        self.assertNotIn("extra_body", fallback)
        self.assertEqual(fallback["max_tokens"], 8192)

    def test_nemotron_other_agents_and_custom_token_limit(self):
        self.llm.completion.return_value = [object()]
        self.llm.stream_chunk_builder.return_value = completion(("read_shared_artifact", "{}"))
        make_litellm_responder(model=NEMOTRON)({"agent": "qa_agent"})
        make_litellm_responder(model=NEMOTRON, max_tokens=2048)(self.prompt)
        qa, coding = [c.kwargs for c in self.llm.completion.call_args_list]
        self.assertEqual(qa["max_tokens"], 16384)
        self.assertEqual(qa["extra_body"], {"chat_template_kwargs": {"enable_thinking": False}})
        self.assertEqual(coding["max_tokens"], 2048)
        self.assertEqual(coding["extra_body"], {"chat_template_kwargs": {"enable_thinking": False}})

    def test_nemotron_qa_agent_length_fast_fails_to_fallback_without_looping(self):
        respond = make_fcc_litellm_responder(
            model=NEMOTRON, fcc_base_url=None,
            fallback_providers=[("nvidia", "nvidia_nim/secondary")],
        )
        self.llm.completion.return_value = [object()]
        self.llm.stream_chunk_builder.side_effect = [
            completion(reason="length"),
            completion(("publish_shared_artifact", '{"artifact_key":"acceptance_test_spec","payload":{"cases":[]}}')),
        ]
        result = respond({"agent": "qa_agent", "remaining_timeout_seconds": 300})
        self.assertEqual(result["tool"], "publish_shared_artifact")
        self.assertEqual(len(self.llm.completion.call_args_list), 2)

    def test_nemotron_does_not_repeat_exhausted_token_budget(self):
        respond = make_fcc_litellm_responder(model=NEMOTRON, fcc_base_url=None)
        self.llm.completion.return_value = [object()]
        self.llm.stream_chunk_builder.return_value = completion(reason="length")
        with patch("Agent_Builder.llm.time.sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "token limit"):
                respond(self.prompt)
            sleep.assert_not_called()
        self.llm.completion.assert_called_once()
