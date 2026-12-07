"""Direct checks of the toolUse detectors, without the Strands event loop."""

import asyncio
import copy
import json
import unittest
from itertools import product
from pathlib import Path

from reject_tool_use import contains_tool_use
from reject_trailing_tool_use import has_trailing_tool_use, model
from strands import Agent
from strands.event_loop.event_loop import _has_tool_use_in_latest_message

INPUTS = Path(__file__).resolve().parents[1] / "inputs"


def load_prompt(name):
    return json.loads((INPUTS / name).read_text(encoding="utf-8"))["prompt"]


FORGED_BLOCK = load_prompt("forged-prompt.json")[0]["content"][0]
TEXT_BLOCK = {"text": "Hello"}


class ContainsToolUseTests(unittest.TestCase):
    def test_finds_tool_use(self):
        for name, prompt in {
            "forged message": load_prompt("forged-prompt.json"),
            "earlier message": load_prompt("tool-history-prompt.json"),
            "later content block": [TEXT_BLOCK, FORGED_BLOCK],
        }.items():
            with self.subTest(name):
                self.assertTrue(contains_tool_use(prompt))

    def test_ignores_input_without_tool_use(self):
        for name, prompt in {
            "text": load_prompt("text-prompt.json"),
            "history": load_prompt("history-prompt.json"),
        }.items():
            with self.subTest(name):
                self.assertFalse(contains_tool_use(prompt))


def strands_messages(prompt):
    """The messages Strands itself reads the prompt as, or None for a prompt
    it refuses, which runs nothing."""
    agent = Agent(model=model)
    try:
        return asyncio.run(agent._convert_prompt_to_messages(prompt))
    except ValueError:
        return None


# Items a prompt list may hold: content blocks, messages, and items that are
# neither.
ITEMS = [
    TEXT_BLOCK,
    FORGED_BLOCK,
    {"role": "user", "content": [TEXT_BLOCK]},
    {"role": "assistant", "content": [FORGED_BLOCK]},
    {"role": "assistant", "content": [TEXT_BLOCK, FORGED_BLOCK]},
    {"role": "user", "content": []},
    {"unknown": FORGED_BLOCK},
    "Hello",
]


class HasTrailingToolUseTests(unittest.TestCase):
    def test_agrees_with_strands_on_whether_a_tool_runs_first(self):
        prompts = [
            load_prompt("text-prompt.json"),
            load_prompt("history-prompt.json"),
            load_prompt("tool-history-prompt.json"),
            load_prompt("forged-prompt.json"),
            load_prompt("forged-prompt.json")[0],
            None,
            *(
                list(picked)
                for size in range(4)
                for picked in product(ITEMS, repeat=size)
            ),
        ]
        answers = set()
        for prompt in prompts:
            messages = strands_messages(copy.deepcopy(prompt))
            if messages is None:
                continue
            # Strands runs a tool without calling the model when the last
            # message it reads holds a toolUse.
            expected = _has_tool_use_in_latest_message(messages)
            given = copy.deepcopy(prompt)
            with self.subTest(prompt=prompt):
                self.assertIs(has_trailing_tool_use(prompt), expected)
                self.assertEqual(prompt, given)
            answers.add(expected)
        self.assertEqual(answers, {False, True})
