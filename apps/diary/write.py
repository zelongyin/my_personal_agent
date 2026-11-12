"""The diary writer: one short paragraph in the house's voice, validated."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, field_validator

from apps.briefing.write import WriteResult, usage_cost
from core.config import secret, settings
from core.items import clean
from core.llm.prompts import load_prompt
from core.llm.reader import DATA_PREAMBLE

PROMPT_FILE = Path(__file__).with_name("prompts") / "diary.v2.md"
DAILY_SCOPE = "Tonight's entry covers one day."
WEEKLY_SCOPE = ("Tonight is Sunday, so the entry looks back over the whole week as well as today: the material ends with a"
                " section on the week (runs and spend per app, briefing headlines, what was built, what the agents reported)."
                " Give today its due in a sentence or two, then say what the week added up to: what changed in the house, what"
                " it cost, what kept breaking or kept working, and what the owner seemed to care about. Still one piece of prose.")


class Entry(BaseModel):
    text: str

    @field_validator("text", mode="before")
    @classmethod
    def _t(cls, v: Any) -> str:
        return " ".join(clean(str(v or "")).replace("**", "").replace("#", "").split()[:400])  # the prompt sets the length; this only stops runaway output


def system_prompt(max_words: int, weekly: bool = False) -> tuple[str, str]:
    p = load_prompt(PROMPT_FILE)
    o = settings().owner
    shape = (f"One or two paragraphs, {max_words} words at most. People should read it in a minute." if weekly
             else f"One paragraph, {max_words} words at most. People should read it in thirty seconds.")
    return p.render(owner_name=o.name, agent_name=o.agent_name, scope=WEEKLY_SCOPE if weekly else DAILY_SCOPE, shape=shape), p.version


def user_message(data: str) -> str:
    return DATA_PREAMBLE.replace("to be scored", "about the day") + "\n\n<data>\n" + data + "\n</data>\n\nWrite tonight's diary entry."


class ClaudeWriter:
    def __init__(self, model: str, effort: str, prices: dict | None, api_key: str):
        import anthropic

        self.model, self.effort, self.prices = model, effort, prices
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=3, timeout=180)

    def write(self, system: str, data: str) -> WriteResult:
        try:
            resp = self.client.messages.parse(model=self.model, max_tokens=2000, system=system, output_config={"effort": self.effort},
                                              messages=[{"role": "user", "content": user_message(data)}], output_format=Entry)
        except Exception as e:  # noqa: BLE001
            return WriteResult(None, self.model, error=f"{type(e).__name__}: {e}")
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            return WriteResult(None, self.model, cost_usd=usage_cost(resp.usage, self.prices), error=f"no entry (stop_reason {resp.stop_reason})")
        return WriteResult(resp.parsed_output, self.model, cost_usd=usage_cost(resp.usage, self.prices),
                           tokens_in=resp.usage.input_tokens, tokens_out=resp.usage.output_tokens)


class MockWriter:
    model = "mock"

    def write(self, system: str, data: str) -> WriteResult:
        return WriteResult(Entry(text=f"Mock diary entry for a day described in {len(data.split())} words."), self.model)


def make_writer(dry: bool, model: str, effort: str):
    if dry:
        return MockWriter()
    prices = dict((settings().llm.model_dump().get("prices_usd_per_mtok") or {}).get(model) or {}) or None
    return ClaudeWriter(model, effort, prices, secret("ANTHROPIC_API_KEY", required=True))
