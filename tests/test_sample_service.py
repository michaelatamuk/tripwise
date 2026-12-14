import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_service as ss


def test_sample_itinerary_is_two_days_and_breakdown_sums():
    it = ss._ITINERARY
    assert len(it["days"]) == 2
    assert "2 Days" in it["title"]
    breakdown = it["budgetBreakdown"]
    assert set(breakdown) == {
        "flights", "hotels", "carRental", "attractions",
        "food", "localTransport", "extraActivities",
    }
    assert sum(breakdown.values()) == 910
    assert it["totalEstimatedCost"] == sum(breakdown.values())


def test_sample_copy_is_traveler_neutral():
    blob = str(ss._ITINERARY) + str(ss._ATTRACTIONS)
    for phrase in ("adult-child", "adult + child", "Great for kids"):
        assert phrase not in blob


def test_sample_status_events_are_not_duplicated():
    async def collect():
        return [evt async for evt in ss.stream_sample("", "", "destinations")]

    events = asyncio.run(collect())
    kinds = [e.get("event") or e.get("_type") for e in events]
    assert "chat.delta" not in kinds, "sample must not emit both chat.delta and agent.status"
    assert kinds.count("agent.status") == 2
    assert kinds[-1] == "done"
    done = events[-1]["data"]
    assert "Barcelona" in done and "Lisbon" in done


def test_sample_unknown_task_returns_error():
    async def collect():
        return [evt async for evt in ss.stream_sample("", "", "unknown_task")]

    events = asyncio.run(collect())
    assert events[-1].get("_type") == "error"
