import json
import tempfile
import unittest
from pathlib import Path

if __package__:
    from . import routing_usage
else:
    import routing_usage


def write_session(directory: Path, filename: str, session_id: str, usage: dict | None, *, parent: str | None = None, role: str | None = None) -> None:
    events = [{"type": "session_meta", "payload": {"id": session_id}}]
    if parent is not None:
        events[0]["payload"]["source"] = {"subagent": {"thread_spawn": {
            "parent_thread_id": parent,
            "agent_role": role,
        }}}
    if usage is not None:
        events.append({"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": usage}}})
    (directory / filename).write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")


def usage(input_tokens: int, output_tokens: int) -> dict[str, int]:
    return {
        "input_tokens": input_tokens,
        "cached_input_tokens": 0,
        "output_tokens": output_tokens,
        "reasoning_output_tokens": 0,
        "total_tokens": input_tokens + output_tokens,
    }


class ReadUsageTests(unittest.TestCase):
    def test_distinguishes_parallel_workers_from_sequential_waves(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_session(directory, "root.jsonl", "root-id", usage(10, 2))
            for second_start, expected in ((2, 2), (3, 1)):
                for child, start, end in (("a", 1, 3), ("b", second_start, 4)):
                    path = directory / f"{child}.jsonl"
                    write_session(directory, path.name, child, usage(2, 1), parent="root-id", role="ultra-scout")
                    with path.open("a") as stream:
                        for moment, kind in ((start, "task_started"), (end, "task_complete")):
                            stream.write(json.dumps({"type": "event_msg", "timestamp": f"2026-11-19T00:00:0{moment}Z",
                                                     "payload": {"type": kind}}) + "\n")
                self.assertEqual(routing_usage.read_usage(directory, "root-id")["max_parallel_workers"], expected)

    def test_sums_root_and_child_usage_and_publishes_safe_role(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_session(directory, "root.jsonl", "root-id", usage(10, 2))
            write_session(directory, "child.jsonl", "child-id", usage(4, 3), parent="root-id", role="ultra-scout")
            result = routing_usage.read_usage(directory, "root-id", {"child-id"})
        self.assertTrue(result["worker_observation"])
        self.assertTrue(result["complete"])
        self.assertEqual(result["workers"], [{"role": "ultra-scout", "usage": usage(4, 3)}])
        self.assertEqual(result["total_usage"], usage(14, 5))

    def test_worker_is_observed_even_when_usage_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_session(directory, "root.jsonl", "root-id", usage(1, 0))
            write_session(directory, "child.jsonl", "child-id", None, parent="root-id", role="ultra-reviewer")
            result = routing_usage.read_usage(directory, "root-id", {"child-id"})
        self.assertEqual(result["workers"], [{"role": "ultra-reviewer", "usage": None}])
        self.assertTrue(result["worker_observation"])
        self.assertFalse(result["complete"])
        self.assertIsNone(result["total_usage"])

    def test_unlinked_session_prevents_cheap_direct_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_session(directory, "root.jsonl", "root", usage(2, 1))
            write_session(directory, "orphan.jsonl", "child", usage(2, 1), parent="absent", role="ultra-scout")
            result = routing_usage.read_usage(directory, "root", set())
        self.assertFalse(result["worker_observation"])
        self.assertIsNone(result["total_usage"])

    def test_impossible_token_counts_are_incomplete(self):
        for key in ("cached_input_tokens", "reasoning_output_tokens", "total_tokens"):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as temp:
                directory = Path(temp)
                write_session(directory, "root.jsonl", "root", usage(2, 1) | {key: 999})
                self.assertFalse(routing_usage.read_usage(directory, "root")["complete"])

    def test_duplicate_session_identity_makes_counts_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_session(directory, "root-a.jsonl", "root-id", usage(1, 0))
            write_session(directory, "root-b.jsonl", "root-id", usage(1, 0))
            result = routing_usage.read_usage(directory, "root-id", set())
        self.assertFalse(result["worker_observation"])
        self.assertFalse(result["complete"])
        self.assertIsNone(result["root_usage"])
        self.assertIsNone(result["total_usage"])

    def test_corrupt_file_invalidates_aggregate_without_leaking_path(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_session(directory, "root.jsonl", "root-id", usage(1, 0))
            (directory / "broken.jsonl").write_text("not json\n", encoding="utf-8")
            result = routing_usage.read_usage(directory, "root-id", set())
        self.assertFalse(result["worker_observation"])
        self.assertFalse(result["complete"])
        self.assertIsNone(result["total_usage"])
        self.assertNotIn("broken.jsonl", repr(result))

    def test_unrecognized_role_is_generic_and_incomplete(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_session(directory, "root.jsonl", "root-id", usage(1, 0))
            write_session(directory, "child.jsonl", "child-id", usage(0, 2), parent="root-id", role="private-role-name")
            result = routing_usage.read_usage(directory, "root-id", {"child-id"})
        self.assertEqual(result["workers"][0]["role"], "worker")
        self.assertFalse(result["complete"])

    def test_last_only_usage_is_unavailable_due_to_duplicate_event_ambiguity(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            events = [
                {"type": "session_meta", "payload": {"id": "root-id"}},
                {"type": "event_msg", "payload": {"type": "token_count", "info": {"last_token_usage": usage(2, 0)}}},
            ]
            (directory / "root.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
            result = routing_usage.read_usage(directory, "root-id", set())
        self.assertFalse(result["complete"])
        self.assertIsNone(result["root_usage"])

    def test_non_monotonic_cumulative_usage_is_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            events = [
                {"type": "session_meta", "payload": {"id": "root-id"}},
                {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": usage(5, 0)}}},
                {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": usage(3, 0)}}},
            ]
            (directory / "root.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
            result = routing_usage.read_usage(directory, "root-id", set())
        self.assertFalse(result["complete"])
        self.assertIsNone(result["root_usage"])


if __name__ == "__main__":
    unittest.main()
