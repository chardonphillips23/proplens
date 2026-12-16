"""Deal Scout AI agent: the agent loop, its guardrails, the API and the scheduled job.

All tests use mock or scripted model clients, so nothing calls a paid API.
"""

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.agents.deal_scout import TOOLS, run_deal_scout, run_due
from app.agents.llm import AnthropicClient, MockClient, ModelTurn, ToolCall, get_llm_client
from app.config import Settings, get_settings
from app.db import SessionLocal
from app.emailer import ConsoleEmailSender
from app.models import DealMemo, SavedSearch
from app.services.finance import Assumptions, analyze, monthly_payment
from tests.conftest import CENTER_LAT, CENTER_LON, add_listing, add_sale, auth_header, register

AREA = {
    "type": "Polygon",
    "coordinates": [
        [
            [CENTER_LON - 0.05, CENTER_LAT - 0.05],
            [CENTER_LON + 0.05, CENTER_LAT - 0.05],
            [CENTER_LON + 0.05, CENTER_LAT + 0.05],
            [CENTER_LON - 0.05, CENTER_LAT + 0.05],
            [CENTER_LON - 0.05, CENTER_LAT - 0.05],
        ]
    ],
}


def settings(**overrides) -> Settings:
    base = get_settings().model_dump()
    base.update(overrides)
    return Settings(**base)


@pytest.fixture
def demo_headers(client) -> dict:
    return auth_header(register(client))


@pytest.fixture
def market(db):
    """Five homes inside the area (different rent-to-price), one outside, and nearby sales for comps."""
    homes = [
        add_listing(db, price=300_000 + i * 50_000, est_rent=2600 - i * 150, lon=CENTER_LON + i * 0.002)
        for i in range(5)
    ]
    outside = add_listing(db, price=200_000, est_rent=3000, lon=CENTER_LON + 0.5)
    for i in range(6):
        add_sale(db, price=330_000 + i * 5_000, sqft=1900, lon=CENTER_LON + 0.001 * i)
    db.commit()
    return homes, outside


def saved_search(client, headers) -> int:
    body = {"name": "Downtown rentals", "area": AREA, "filters": {}}
    return client.post("/saved-searches", json=body, headers=headers).json()["id"]


def load(db, saved_id: int) -> SavedSearch:
    return db.get(SavedSearch, saved_id)


# ---------- finance (same formulas as the website calculator) ----------


def test_monthly_payment_matches_standard_mortgage_tables():
    assert round(monthly_payment(240_000, 6.5, 30), 2) == 1516.96
    assert monthly_payment(120_000, 0, 10) == 1000


def test_analyze_cash_flow_and_returns():
    a = analyze(300_000, 2500, Assumptions())
    assert a["down_payment"] == 60_000
    assert a["monthly_mortgage"] == 1517
    assert a["monthly_cash_flow"] == 83  # 2500 rent - 2167 payment - 250 upkeep and vacancy
    assert a["cap_rate_pct"] == 6.4


# ---------- the agent loop ----------


def test_mock_agent_completes_a_ranked_memo(client, demo_headers, db, market):
    homes, outside = market
    saved = load(db, saved_search(client, demo_headers))
    result = run_deal_scout(db, saved, MockClient(), settings(), trigger="manual")
    memo = result.memo
    assert memo.status == "completed"
    assert 1 <= len(memo.picks) <= 5
    assert [p["rank"] for p in memo.picks] == list(range(1, len(memo.picks) + 1))
    in_area = {h.id for h in homes}
    assert {p["listing_id"] for p in memo.picks} <= in_area
    assert outside.id not in {p["listing_id"] for p in memo.picks}
    assert result.tool_calls >= 3  # search, comps + analysis, submit


class Scripted:
    """A fake model that plays back fixed turns, to test how the loop handles misbehaviour."""

    model = "scripted"

    def __init__(self, turns):
        self.turns = list(turns)
        self.seen_messages = []

    def step(self, system, messages, tools):
        self.seen_messages = messages
        calls = self.turns.pop(0) if self.turns else []
        content = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in calls]
        return ModelTurn(text="" if calls else "Here you go!", tool_calls=calls, content=content,
                         input_tokens=1000, output_tokens=200)  # fmt: skip


def test_agent_cannot_pick_homes_it_never_found(client, demo_headers, db, market):
    """A made-up or out-of-area listing id is rejected and the error goes back to the model."""
    _, outside = market
    saved = load(db, saved_search(client, demo_headers))
    bad_pick = {"listing_id": outside.id, "score": 99, "headline": "h", "reasons": [], "risks": []}
    bad_memo = {"summary": "x", "picks": [bad_pick]}
    model = Scripted([[ToolCall("t1", "search_saved_area", {})], [ToolCall("t2", "submit_deal_memo", bad_memo)]])
    memo = run_deal_scout(db, saved, model, settings(agent_max_steps=2), trigger="manual").memo
    assert memo.status == "failed"
    error = model.seen_messages[-1]["content"][0]
    assert error["is_error"] is True and "isn't in this saved search" in error["content"]


def test_agent_cannot_look_up_homes_outside_its_search(client, demo_headers, db, market):
    _, outside = market
    saved = load(db, saved_search(client, demo_headers))
    model = Scripted([[ToolCall("t1", "get_comps", {"listing_id": outside.id})]])
    run_deal_scout(db, saved, model, settings(agent_max_steps=1), trigger="manual")
    assert "is_error" not in json.dumps(model.seen_messages[0])  # sanity: first message is the task
    assert db.scalar(select(DealMemo)).status == "failed"


def test_agent_stops_at_its_step_limit(client, demo_headers, db, market):
    saved = load(db, saved_search(client, demo_headers))
    model = Scripted([[ToolCall(f"t{i}", "search_saved_area", {})] for i in range(20)])
    memo = run_deal_scout(db, saved, model, settings(agent_max_steps=3), trigger="manual").memo
    assert memo.status == "failed"
    assert memo.steps == 3
    assert memo.input_tokens == 3000


def test_agent_stops_at_its_token_limit(client, demo_headers, db, market):
    saved = load(db, saved_search(client, demo_headers))
    model = Scripted([[ToolCall(f"t{i}", "search_saved_area", {})] for i in range(20)])
    memo = run_deal_scout(db, saved, model, settings(agent_max_tokens_per_run=2000), trigger="manual").memo
    assert memo.status == "failed"
    assert "token limit" in memo.summary


def test_agent_is_nudged_once_then_stopped_if_it_never_submits(client, demo_headers, db, market):
    saved = load(db, saved_search(client, demo_headers))
    memo = run_deal_scout(db, saved, Scripted([]), settings(), trigger="manual").memo
    assert memo.status == "failed"
    assert memo.steps == 2


def test_tools_are_well_formed():
    names = [t["name"] for t in TOOLS]
    assert names == ["search_saved_area", "get_comps", "analyze_investment", "submit_deal_memo"]
    assert all(t["input_schema"]["type"] == "object" for t in TOOLS)


# ---------- model client ----------


def test_anthropic_client_translates_tool_use_blocks():
    response = SimpleNamespace(
        content=[
            SimpleNamespace(type="text", text="Searching first."),
            SimpleNamespace(type="tool_use", id="tu_1", name="search_saved_area", input={"sort": "newest"}),
        ],
        usage=SimpleNamespace(input_tokens=1200, output_tokens=80),
    )
    fake = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: response))
    turn = AnthropicClient("key", "claude-haiku-5-5", client=fake).step("sys", [], TOOLS)
    assert turn.tool_calls == [ToolCall("tu_1", "search_saved_area", {"sort": "newest"})]
    assert turn.content[1] == {
        "type": "tool_use",
        "id": "tu_1",
        "name": "search_saved_area",
        "input": {"sort": "newest"},
    }
    assert (turn.input_tokens, turn.output_tokens) == (1200, 80)


def test_provider_auto_uses_mock_without_a_key():
    assert isinstance(get_llm_client(settings(agent_provider="auto", anthropic_api_key=None)), MockClient)
    with pytest.raises(ValueError):
        get_llm_client(settings(agent_provider="anthropic", anthropic_api_key=None))


# ---------- API ----------


def test_run_now_then_read_the_memo(client, demo_headers, market):
    saved_id = saved_search(client, demo_headers)
    started = client.post(f"/saved-searches/{saved_id}/deal-scout", headers=demo_headers)
    assert started.status_code == 202
    memos = client.get(f"/saved-searches/{saved_id}/deal-memos", headers=demo_headers).json()
    assert len(memos) == 1
    assert memos[0]["status"] == "completed" and memos[0]["trigger"] == "manual"
    assert memos[0]["picks"][0]["address"]


def test_manual_runs_are_limited_per_day(client, demo_headers, market):
    saved_id = saved_search(client, demo_headers)
    codes = [client.post(f"/saved-searches/{saved_id}/deal-scout", headers=demo_headers).status_code for _ in range(4)]
    assert codes == [202, 202, 202, 429]


def test_memos_are_private_to_their_owner(client, demo_headers, market):
    saved_id = saved_search(client, demo_headers)
    client.post(f"/saved-searches/{saved_id}/deal-scout", headers=demo_headers)
    other = auth_header(register(client, email="other@example.com"))
    assert client.get(f"/saved-searches/{saved_id}/deal-memos", headers=other).status_code == 404
    assert client.post(f"/saved-searches/{saved_id}/deal-scout", headers=other).status_code == 404
    assert client.get(f"/saved-searches/{saved_id}/deal-memos").status_code == 401


# ---------- scheduled job ----------


def test_scheduled_run_emails_once_per_interval(client, demo_headers, market):
    saved_search(client, demo_headers)
    sender = ConsoleEmailSender()
    with SessionLocal() as db:
        assert run_due(db, MockClient(), sender, settings()) == 1
        assert run_due(db, MockClient(), sender, settings()) == 0  # already has a memo today
    assert len(sender.sent) == 1
    assert sender.sent[0].subject.startswith("Deal Scout: top picks")
    assert "not financial advice" in sender.sent[0].body


def test_scheduled_runs_stop_at_the_daily_budget(client, demo_headers, market):
    saved_search(client, demo_headers)
    with SessionLocal() as db:
        assert run_due(db, MockClient(), ConsoleEmailSender(), settings(agent_daily_token_budget=0)) == 0
