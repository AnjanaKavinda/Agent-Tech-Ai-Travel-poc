"""The dates sent to the planner must cover the whole trip. No network or LLM needed."""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import utility_funcs  # noqa: E402
from trip_context import ComprehensiveTripContext  # noqa: E402

MAY_15, MAY_17 = date(2027, 5, 15), date(2027, 5, 17)


@pytest.mark.parametrize(
    "fields, end",
    [
        ({"duration_days": 3}, MAY_17),
        ({"duration_days": 1}, MAY_15),
        ({"end_date": MAY_17}, MAY_17),
        ({"end_date": MAY_17, "duration_days": 2}, MAY_17),
        # The end date is left over from before the user moved the start date
        ({"end_date": date(2027, 5, 1), "duration_days": 3}, MAY_17),
        ({}, None),
    ],
)
def test_planned_dates(fields, end):
    trip = ComprehensiveTripContext(destination="Kandy", start_date=MAY_15, **fields)
    assert trip.planned_dates() == (MAY_15, end)


def test_planned_dates_accepts_date_strings():
    trip = ComprehensiveTripContext(duration_days=3)
    trip.start_date = "2027-05-15"
    assert trip.planned_dates() == (MAY_15, MAY_17)


@pytest.fixture
def sent(monkeypatch):
    payloads = []

    class Response:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        def raise_for_status(self):
            pass

        async def json(self):
            return {"itinerary": [{}, {}]}

    class Session:
        def post(self, url, json):
            payloads.append(json)
            return Response()

    async def get_session():
        return Session()

    monkeypatch.setattr(utility_funcs, "get_http_session", get_session)
    return payloads


async def plan(trip):
    return await utility_funcs.call_plan_experience(
        "u1", *([None] * 10), trip_context=trip
    )


@pytest.mark.asyncio
async def test_start_date_and_duration_are_sent_as_the_full_trip(sent):
    trip = ComprehensiveTripContext(destination="Kandy", start_date=MAY_15, duration_days=3)
    result = await plan(trip)
    assert (sent[0]["depart_date"], sent[0]["return_date"]) == ("2027-05-15", "2027-05-17")
    assert "3-day" in result["summarized_experience_response"]


@pytest.mark.asyncio
async def test_unknown_trip_length_is_not_planned(sent):
    result = await plan(ComprehensiveTripContext(destination="Kandy", start_date=MAY_15))
    assert result["error"] == "missing_duration"
    assert sent == []
