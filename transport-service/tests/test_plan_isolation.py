"""Each planning request must produce its own itinerary. No network or LLM needed."""
import asyncio
import os
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("GOOGLE_AI_API_KEY", "test")
os.environ["DINING_SERVICE_URL"] = ""

import main  # noqa: E402


@pytest.fixture(autouse=True)
def stand_ins(monkeypatch):
    async def initial(request, location_hierarchy, cities_data, *rest):
        await asyncio.sleep(0)
        city = request.starting_location[0]
        return {"segments": [city]}, {city: {}}, {}, {}

    async def update(*args):
        raise AssertionError("a new plan ran as an update of an earlier one")

    async def days(*args):
        return {}

    async def batch(data_list, update_data_list=None, location_hierarchy=None):
        return {data_list[0]: {"day 1": data_list[0]}}

    monkeypatch.setattr(main, "run_all_initial_funcs", initial)
    monkeypatch.setattr(main, "run_all_update_funcs", update)
    monkeypatch.setattr(main, "sanitize_route_data", lambda data: data)
    monkeypatch.setattr(main, "merge_city_ids", lambda segments: segments)
    monkeypatch.setattr(main, "get_ideal_num_of_days", days)
    monkeypatch.setattr(main, "get_cities_data", lambda route, *rest: list(route))
    monkeypatch.setattr(main, "batch_process", batch)
    monkeypatch.setattr(
        main, "restructure_itinerary_by_day", lambda cities: {"day 1": {"cities": list(cities)}}
    )


def request_for(city):
    return main.CandidatePlanRequest(
        user_id="u1",
        city=city,
        candidates={"sightseeing": [{"id": f"{city}-1", "title": f"{city} sight", "city": city}]},
    )


async def planned(city):
    return str((await main.plan_from_candidates(request_for(city))).raw_day_wise)


@pytest.mark.asyncio
async def test_second_trip_is_not_the_first_trip():
    kandy, galle = await planned("Kandy"), await planned("Galle")
    assert kandy != galle
    assert "Kandy" in kandy and "Kandy" not in galle


@pytest.mark.asyncio
async def test_plans_made_at_the_same_time_stay_apart():
    kandy, galle = await asyncio.gather(planned("Kandy"), planned("Galle"))
    assert "Kandy" in kandy and "Kandy" not in galle


@pytest.mark.asyncio
async def test_finished_and_failed_plans_leave_no_state(monkeypatch):
    await planned("Kandy")

    async def fail(*args):
        return None, None, None, None

    monkeypatch.setattr(main, "run_all_initial_funcs", fail)
    with pytest.raises(HTTPException):
        await planned("Galle")
    assert main._global_user_states == {}
    assert main._user_locks == {}
