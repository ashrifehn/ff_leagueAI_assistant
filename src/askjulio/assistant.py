"""Answer questions with Claude, using only what the stats functions return."""

import functools
import json
from collections.abc import Callable
from dataclasses import dataclass

import anthropic
from anthropic import beta_tool

from askjulio.database import query
from askjulio.stats import STATS

MODEL = "claude-opus-5-6"
MAX_STEPS = 10

INSTRUCTIONS = """\
You answer questions about one fantasy football league.

Get every number, name and result from the tools. Do not answer from memory or
estimate. If the tools cannot answer the question, say so and say what is missing.
Work out which manager is meant from the list below, and ask if it is unclear.
Keep answers short, and name the seasons that they cover. A season whose final
ranks are empty is not finished, so say that it is still in progress.

Seasons in the database: {seasons}
Managers: {managers}
"""


@dataclass(frozen=True)
class Answer:
    text: str
    lookups: list[str]


def ask(question: str, client: anthropic.Anthropic | None = None) -> Answer:
    lookups: list[str] = []
    runner = (client or anthropic.Anthropic()).beta.messages.tool_runner(
        model=MODEL,
        max_tokens=16000,
        max_iterations=MAX_STEPS,
        system=instructions(),
        tools=[as_tool(function, lookups) for function in STATS],
        output_config={"effort": "medium"},
        # If a safety check wrongly declines a question, another model answers it.
        fallbacks="default",
        betas=["server-side-fallback-2026-07-01"],
        messages=[{"role": "user", "content": question}],
    )
    message = runner.until_done()
    text = "".join(block.text for block in message.content if block.type == "text")
    if message.stop_reason != "end_turn" or not text:
        text = f"Claude did not finish the answer ({message.stop_reason}). Try rewording it."
    return Answer(text, lookups)


def instructions() -> str:
    seasons = query("SELECT season FROM seasons ORDER BY season")
    managers = query(
        "SELECT TRIM(first_name || ' ' || last_name) AS name FROM members ORDER BY name"
    )
    return INSTRUCTIONS.format(
        seasons=", ".join(str(row["season"]) for row in seasons),
        managers=", ".join(row["name"] for row in managers),
    )


def as_tool(function: Callable, lookups: list[str]):
    """Turn a stats function into a Claude tool that notes each time it is used."""

    @functools.wraps(function)
    def tool(**arguments) -> str:
        shown = ", ".join(f"{name}={value!r}" for name, value in arguments.items())
        lookups.append(f"{function.__name__}({shown})")
        return json.dumps(function(**arguments))

    return beta_tool(tool)
