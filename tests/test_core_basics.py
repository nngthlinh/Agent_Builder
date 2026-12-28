"""Unit tests for core GAME building blocks: Memory and StaticAgentRegistry.

Applies Module 2 concepts:
- Anatomy of a Test Case (unittest.TestCase, setUp, tearDown)
- Writing Test Assertions (assertEqual, assertTrue, assertFalse, assertIsNone, assertRaises)
- Independent/atomic tests & avoiding false positives (multiple items, position checks)
"""

import unittest

from Agent_Builder.core import (
    ActionRegistry,
    Agent,
    Goal,
    Memory,
    Persona,
    PythonEnvironment,
    StaticAgentRegistry,
)


def _make_dummy_agent(name: str) -> Agent:
    """Create a minimal Agent instance for registry tests."""
    return Agent(
        name=name,
        persona=Persona(
            role=f"Role for {name}",
            expertise="Testing",
            communication_style="Concise",
        ),
        goals=[Goal(priority=1, name="Test", description="Run test goal")],
        action_registry=ActionRegistry(),
        environment=PythonEnvironment(name=f"{name}_env"),
    )


class TestMemory(unittest.TestCase):
    """Test cases for the Memory class (comparable to the Stack lab)."""

    def setUp(self):
        """Create a fresh Memory instance before each test."""
        self.memory = Memory()

    def tearDown(self):
        """Clear the Memory reference after each test."""
        self.memory = None

    def test_starts_empty(self):
        """A newly created Memory should start empty."""
        self.assertEqual(self.memory.get_memories(), [])

    def test_add_and_get_memories_preserves_order(self):
        """Adding multiple items should preserve insertion order."""
        item1 = {"type": "user", "content": "first"}
        item2 = {"type": "assistant", "content": "second"}

        self.memory.add_memory(item1)
        self.memory.add_memory(item2)

        self.assertEqual(self.memory.get_memories(), [item1, item2])

    def test_get_memories_with_positive_limit_returns_latest_items(self):
        """get_memories(limit=N) should return the N most recent items, not the oldest."""
        self.memory.add_memory({"id": 1})
        self.memory.add_memory({"id": 2})
        self.memory.add_memory({"id": 3})

        latest_two = self.memory.get_memories(limit=2)

        self.assertEqual(latest_two, [{"id": 2}, {"id": 3}])

    def test_get_memories_returns_shallow_copy(self):
        """Mutating the returned list should not mutate internal Memory state."""
        self.memory.add_memory({"id": 1})
        snapshot = self.memory.get_memories()
        snapshot.append({"id": 999})

        self.assertEqual(len(self.memory.get_memories()), 1)

    def test_get_memories_with_zero_or_negative_limit_returns_empty_list(self):
        """Corner case (RED): limit <= 0 should return an empty list, not all items."""
        self.memory.add_memory({"id": 1})
        self.memory.add_memory({"id": 2})

        self.assertEqual(self.memory.get_memories(limit=0), [])
        self.assertEqual(self.memory.get_memories(limit=-1), [])


class TestStaticAgentRegistry(unittest.TestCase):
    """Test cases for StaticAgentRegistry (Happy Paths + Sad Paths)."""

    def setUp(self):
        """Create a fresh unsealed StaticAgentRegistry before each test."""
        self.registry = StaticAgentRegistry()

    def tearDown(self):
        """Clear registry reference after each test."""
        self.registry = None

    def test_starts_unsealed_and_empty(self):
        """A new registry should be unsealed and contain no agents."""
        self.assertFalse(self.registry.is_sealed)
        self.assertEqual(self.registry.list_agents(), [])

    def test_register_and_get_agent(self):
        """Registered agents should be retrievable by name."""
        researcher = _make_dummy_agent("research_major")
        self.registry.register_agent("research_major", researcher)

        self.assertIs(self.registry.get_agent("research_major"), researcher)

    def test_get_unknown_agent_returns_none(self):
        """Looking up an unregistered agent name should return None."""
        self.assertIsNone(self.registry.get_agent("non_existent_agent"))

    def test_list_agents_returns_sorted_names(self):
        """list_agents() should return agent names in alphabetical order."""
        self.registry.register_agent("qa_agent", _make_dummy_agent("qa_agent"))
        self.registry.register_agent("coding_agent", _make_dummy_agent("coding_agent"))
        self.registry.register_agent("ai_engineer", _make_dummy_agent("ai_engineer"))

        self.assertEqual(
            self.registry.list_agents(),
            ["ai_engineer", "coding_agent", "qa_agent"],
        )

    def test_seal_prevents_runtime_agent_registration(self):
        """Sad path: registering an agent after seal() must raise RuntimeError."""
        self.registry.register_agent("research_major", _make_dummy_agent("research_major"))
        self.registry.seal()

        self.assertTrue(self.registry.is_sealed)
        with self.assertRaises(RuntimeError):
            self.registry.register_agent("rogue_agent", _make_dummy_agent("rogue_agent"))


if __name__ == "__main__":
    unittest.main()
