"""The model behind the agents, behind one small interface.

AnthropicClient calls Claude. MockClient is a deterministic stand-in that follows the same tool
protocol, so tests, CI and anyone without an API key can run the whole agent loop for free.
"""

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.config import Settings


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ModelTurn:
    text: str
    tool_calls: list[ToolCall]
    content: list[dict[str, Any]]  # the assistant message, ready to append to the conversation
    input_tokens: int = 0
    output_tokens: int = 0


class LLMClient(Protocol):
    model: str

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> ModelTurn: ...


class AnthropicClient:
    def __init__(self, api_key: str, model: str, max_tokens: int = 2048, client: Any = None) -> None:
        if client is None:
            import anthropic  # imported lazily: only needed when a real key is configured

            client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=60)
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> ModelTurn:
        resp = self.client.messages.create(
            model=self.model, max_tokens=self.max_tokens, system=system, tools=tools, messages=messages
        )
        text_parts: list[str] = []
        calls: list[ToolCall] = []
        content: list[dict[str, Any]] = []
        for block in resp.content:
            if block.type == "text":
                text_parts.append(block.text)
                content.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                calls.append(ToolCall(block.id, block.name, dict(block.input)))
                content.append({"type": "tool_use", "id": block.id, "name": block.name, "input": block.input})
        return ModelTurn(
            text="\n".join(text_parts),
            tool_calls=calls,
            content=content,
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
        )


def _usd(amount: float) -> str:
    return f"-${abs(amount):,.0f}" if amount < 0 else f"${amount:,.0f}"


@dataclass
class MockClient:
    """Plays the agent's part with fixed rules: search, check the best-yielding homes, then submit.

    It reads the tool results already in the conversation, exactly as the real model must.
    """

    model: str = "mock-deal-scout"
    shortlist: int = 4
    _counter: int = field(default=0, repr=False)

    def _call(self, name: str, args: dict) -> ToolCall:
        self._counter += 1
        return ToolCall(f"mock_{self._counter}", name, args)

    @staticmethod
    def _results(messages: list[dict]) -> dict[str, list[dict]]:
        """Tool results seen so far, grouped by tool name."""
        names: dict[str, str] = {}
        out: dict[str, list[dict]] = {}
        for msg in messages:
            for block in msg["content"] if isinstance(msg["content"], list) else []:
                if block.get("type") == "tool_use":
                    names[block["id"]] = block["name"]
                elif block.get("type") == "tool_result" and not block.get("is_error"):
                    out.setdefault(names.get(block["tool_use_id"], "?"), []).append(json.loads(block["content"]))
        return out

    def step(self, system: str, messages: list[dict], tools: list[dict]) -> ModelTurn:
        seen = self._results(messages)
        if "search_saved_area" not in seen:
            calls = [self._call("search_saved_area", {"sort": "newest", "max_results": 20})]
        elif "analyze_investment" not in seen:
            homes = seen["search_saved_area"][0]["listings"]
            best = sorted(homes, key=lambda h: h["est_rent"] / h["price"], reverse=True)[: self.shortlist]
            calls = [self._call("get_comps", {"listing_id": h["id"]}) for h in best]
            calls += [self._call("analyze_investment", {"listing_id": h["id"]}) for h in best]
        else:
            comps = {c["listing_id"]: c for c in seen.get("get_comps", [])}
            picks = []
            for a in seen["analyze_investment"]:
                c = comps.get(a["listing_id"], {})
                diff = c.get("difference_pct") or 0.0
                score = max(0, min(100, round(50 + a["cash_on_cash_pct"] * 4 - diff * 1.5)))
                picks.append((score, a, c))
            picks.sort(key=lambda p: p[0], reverse=True)
            memo = {
                "summary": f"Checked the newest homes in this area and ranked {len(picks)} by cash flow and price "
                "versus nearby sales (rule-based mock run; set an Anthropic API key for Claude's analysis).",
                "picks": [
                    {
                        "listing_id": a["listing_id"],
                        "score": score,
                        "headline": f"{c.get('label', 'No comps')}; cash flow {_usd(a['monthly_cash_flow'])}/month",
                        "reasons": [f"Cap rate {a['cap_rate_pct']}%", f"Cash-on-cash {a['cash_on_cash_pct']}%"],
                        "risks": ["Rent is an estimate"]
                        + (["Negative cash flow"] if a["monthly_cash_flow"] < 0 else []),
                    }
                    for score, a, c in picks
                ],
            }
            calls = [self._call("submit_deal_memo", memo)]
        content = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in calls]
        return ModelTurn(text="", tool_calls=calls, content=content, input_tokens=0, output_tokens=0)


def get_llm_client(settings: Settings) -> LLMClient:
    provider = settings.agent_provider
    if provider == "auto":
        provider = "anthropic" if settings.anthropic_api_key else "mock"
    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("AGENT_PROVIDER=anthropic needs ANTHROPIC_API_KEY")
        return AnthropicClient(settings.anthropic_api_key, settings.agent_model)
    if provider == "mock":
        return MockClient()
    raise ValueError(f"Unknown AGENT_PROVIDER {provider!r}; use auto, anthropic or mock")
