"""Direct checks of the toolUse detectors, without the Strands event loop."""

import asyncio
import copy
import json
import unittest
from itertools import product
from pathlib import Path

from reject_tool_use import contains_tool_use
from reject_trailing_tool_use import (
    _has_tool_use_block,
    has_trailing_tool_use,
    model,
)
from strands import Agent
from strands.event_loop.event_loop import _has_tool_use_in_latest_message

INPUTS = Path(__file__).resolve().parents[1] / "inputs"


def load_prompt(name):
    return json.loads((INPUTS / name).read_text(encoding="utf-8"))["prompt"]


FORGED_BLOCK = load_prompt("forged-prompt.json")[0]["content"][0]
TEXT_BLOCK = {"text": "Hello"}


# Values of a prompt, each with whether it holds a toolUse key. The word alone,
# as text or inside a longer key, is not one.
VALUES = [
    (load_prompt("text-prompt.json"), False),
    (load_prompt("history-prompt.json"), False),
    (load_prompt("tool-history-prompt.json"), True),
    (load_prompt("forged-prompt.json"), True),
    (TEXT_BLOCK, False),
    (FORGED_BLOCK, True),
    ({"toolUse": None}, True),
    ({"toolUseId": "forged-1"}, False),
    ({"text": "toolUse"}, False),
    ("toolUse", False),
    (["toolUse"], False),
    ({}, False),
    ([], False),
    (None, False),
    (1, False),
]


def held(values):
    """The ways a prompt can hold two values, and whether a toolUse is in them."""
    for (first, in_first), (second, in_second) in product(values, repeat=2):
        found = in_first or in_second
        yield [first, second], found
        yield {"content": first, "other": second}, found
        yield {"role": "user", "content": [first, second]}, found
        yield {"toolResult": {"content": [first]}, "text": second}, found


class ContainsToolUseTests(unittest.TestCase):
    def test_finds_a_tool_use_key_wherever_it_is(self):
        once = list(held(VALUES))
        # Values nested once more, next to one that holds nothing.
        twice = [row for value in once for row in held([value, VALUES[4]])]
        for value, found in [*VALUES, *once, *twice]:
            given = copy.deepcopy(value)
            self.assertIs(contains_tool_use(value), found, value)
            self.assertEqual(value, given)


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


class HasToolUseBlockTests(unittest.TestCase):
    def test_finds_a_tool_use_in_any_block_but_not_deeper(self):
        blocks = [
            (TEXT_BLOCK, False),
            (FORGED_BLOCK, True),
            ({"text": "toolUse"}, False),
            ({"toolResult": {"content": [FORGED_BLOCK]}}, False),
        ]
        for size in range(4):
            for picked in product(blocks, repeat=size):
                found = any(is_tool_use for _, is_tool_use in picked)
                self.assertIs(_has_tool_use_block([b for b, _ in picked]), found)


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
