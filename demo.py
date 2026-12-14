"""One Locus agent, two places to run it, one Lemonade server in front of both.

The same agent, tools and tasks run first on a model Lemonade serves locally and
then on a model Lemonade routes to Oracle Cloud Infrastructure Generative AI.
The only difference between the two runs is the model name.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import asdict, dataclass

from locus.agent import Agent
from locus.tools import tool

INVENTORY = {"lemons": 120, "sugar_kg": 14, "cups": 300}
PRICES = {"lemons": 0.40, "sugar_kg": 2.10, "cups": 0.05}

tool_calls: list[str] = []


@tool
def stock_level(item: str) -> str:
    """Return how many units of an item are in stock."""
    tool_calls.append(f"stock_level({item})")
    if item not in INVENTORY:
        return f"Unknown item '{item}'. Known items: {', '.join(INVENTORY)}."
    return f"{INVENTORY[item]} units of {item} in stock."


@tool
def unit_price(item: str) -> str:
    """Return the price of one unit of an item, in dollars."""
    tool_calls.append(f"unit_price({item})")
    if item not in PRICES:
        return f"Unknown item '{item}'. Known items: {', '.join(PRICES)}."
    return f"One unit of {item} costs ${PRICES[item]:.2f}."


TASKS = [
    ("one tool", "How many cups are in stock?", "300"),
    ("two tools", "What is the total value of the lemons in stock, in dollars?", "48"),
    (
        "plan",
        "A jug of lemonade needs 6 lemons and 0.5 sugar_kg. How many full jugs can "
        "be made from the stock, and which ingredient runs out first?",
        "20",
    ),
]


@dataclass
class Row:
    where: str
    model: str
    task: str
    seconds: float
    tools: int
    correct: bool
    answer: str


def run(where: str, model: str, base_url: str) -> list[Row]:
    kwargs = {"base_url": base_url, "api_key": "lemonade"}
    # One untimed call first, so a local model's load time is not charged to task one.
    Agent(model=f"openai-compatible:{model}", model_kwargs=kwargs).run_sync("Reply with: ready")
    rows = []
    for name, prompt, expected in TASKS:
        tool_calls.clear()
        agent = Agent(
            model=f"openai-compatible:{model}",
            model_kwargs=kwargs,
            tools=[stock_level, unit_price],
            system_prompt="Answer from the tools only. Give the final number plainly.",
        )
        started = time.perf_counter()
        try:
            answer = agent.run_sync(prompt).text.strip()
        except Exception as exc:  # a failed run is a result, not a crash
            answer = f"ERROR: {exc}"
        seconds = time.perf_counter() - started
        rows.append(
            Row(
                where=where,
                model=model,
                task=name,
                seconds=round(seconds, 2),
                tools=len(tool_calls),
                correct=bool(re.search(rf"(?<![\d.]){expected}(?![\d])", answer.replace(",", ""))),
                answer=" ".join(answer.split())[:160],
            )
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:13305/api/v1")
    parser.add_argument("--local-model", default="Qwen3.5-2B-GGUF")
    parser.add_argument("--cloud-model", default="oci.openai.gpt-4.1-mini")
    parser.add_argument("--json", help="also write the rows to this file")
    args = parser.parse_args()

    rows = run("local", args.local_model, args.base_url)
    rows += run("cloud", args.cloud_model, args.base_url)

    print(f"{'where':<6} {'task':<10} {'seconds':>8} {'tools':>6} {'correct':>8}  answer")
    for row in rows:
        print(
            f"{row.where:<6} {row.task:<10} {row.seconds:>8.2f} {row.tools:>6} "
            f"{'yes' if row.correct else 'no':>8}  {row.answer}"
        )
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump([asdict(row) for row in rows], handle, indent=2)


if __name__ == "__main__":
    main()
