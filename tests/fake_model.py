"""A scripted AI model for tests: no network, no real model."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from klarflux.ai import Completion, ModelError


def answer_all(
    fit: str = "fits", new_for_you: bool = False, priority: object = 50
) -> Callable[[str], str]:
    """Reply with the same verdict for every numbered posting in the prompt."""

    def reply(prompt: str) -> str:
        listed = prompt.split("Postings:\n", 1)[1]
        count = len(re.findall(r'^<posting id="\d+">$', listed, re.MULTILINE))
        items = [
            {
                "id": i,
                "fit": fit,
                "priority": priority,
                "new_for_you": new_for_you,
                "reason": "Synthetic reason.",
            }
            for i in range(1, count + 1)
        ]
        return json.dumps(items)

    return reply


@dataclass
class FakeModel:
    reply: Callable[[str], str] = field(default_factory=answer_all)
    fail: bool = False
    fail_status: int | None = None
    input_tokens: int = 1000
    output_tokens: int = 200
    prompts: list[str] = field(default_factory=list)
    systems: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return "fake-model"

    def complete(self, system: str, prompt: str, max_tokens: int) -> Completion:
        self.prompts.append(prompt)
        self.systems.append(system)
        if self.fail:
            raise ModelError("scripted failure", status=self.fail_status)
        return Completion(self.reply(prompt), self.input_tokens, self.output_tokens)
