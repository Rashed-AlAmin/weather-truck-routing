from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.test import SimpleTestCase

from .checkpoints import make_checkpoints
from .errors import ServiceError, TripError
from .geocoding import find_place
from .recommend import explain, rank_routes, summarize_risk
from .risk import (
    HIGH,
    LOW,
    MODERATE,
    NO_TRAVEL,
    RAIN_LIMITS,
    SEVERE,
    SNOW_LIMITS,
    heat_value,
    rain_or_snow_level,
    rate_weather,
    wind_level,
)
from .routing import (
    cut_out_and_back,
    find_routes,
    get_routes,
    read_route,
)
from .time_zone import get_time_zone
from .views import read_departure
from .weather import (
    WEATHER_FIELDS,
    check_forecast_reaches,
    make_weather_request,
    read_hours,
)

LIGHT_LOAD = 10_000


def straight_route(miles, miles_per_hour=50, longitude=-100):
    """A straight road going north, with one point per mile."""
    return [
        (35 + mile / 69, longitude, mile, mile / miles_per_hour)
        for mile in range(miles + 1)
    ]


class RiskTableTests(SimpleTestCase):
    """The table from the assessment, with the values on both sides of each limit."""

    def test_wind(self):
        expected = [
            (24.9, LOW),
            (25, MODERATE),
            (34.5, MODERATE),
            (35, HIGH),
            (44.9, HIGH),
            (45, SEVERE),
            (54.9, SEVERE),
            (55, NO_TRAVEL),
        ]
        for wind, level in expected:
            with self.subTest(wind=wind):
                self.assertEqual(wind_level(wind, LIGHT_LOAD), level)

    def test_rain(self):
        expected = [
            (0.09, LOW),
            (0.10, MODERATE),
            (0.24, MODERATE),
            (0.25, HIGH),
            (0.49, HIGH),
            (0.50, SEVERE),
            (1.00, SEVERE),
            (1.01, NO_TRAVEL),
        ]
        for rain, level in expected:
            with self.subTest(rain=rain):
                self.assertEqual(rain_or_snow_level(rain, RAIN_LIMITS), level)

    def test_snow(self):
        expected = [
            (0.4, LOW),
            (0.5, MODERATE),
            (0.9, MODERATE),
            (1.0, HIGH),
            (1.9, HIGH),
            (2.0, SEVERE),
            (3.0, SEVERE),
            (3.1, NO_TRAVEL),
        ]
        for snow, level in expected:
            with self.subTest(snow=snow):
                self.assertEqual(rain_or_snow_level(snow, SNOW_LIMITS), level)

    def test_overall_risk_is_the_worst_condition(self):
        levels = rate_weather({"wind": 30, "rain": 0.3, "snow": 0}, LIGHT_LOAD)

        self.assertEqual(levels["overall"], HIGH)

    def test_snow_can_be_the_worst_condition(self):
        levels = rate_weather({"wind": 30, "rain": 0.3, "snow": 2.5}, LIGHT_LOAD)

        self.assertEqual(levels["overall"], SEVERE)


class LoadRuleTests(SimpleTestCase):
    def test_load_can_raise_the_wind_risk(self):
        expected = [
            (55, 0, NO_TRAVEL),
            (45, 30_000, SEVERE),
            (45, 30_001, NO_TRAVEL),
            (54.9, 30_001, NO_TRAVEL),
            (35, 40_000, HIGH),
            (35, 40_001, SEVERE),
            (44.9, 40_001, SEVERE),
            (34.9, 80_000, MODERATE),
        ]
        for wind, load, level in expected:
            with self.subTest(wind=wind, load=load):
                self.assertEqual(wind_level(wind, load), level)


class HeatTests(SimpleTestCase):
    def test_heat_always_stays_inside_its_risk_level(self):
        for wind in range(0, 70):
            for rain in [0, 0.1, 0.4, 1.0, 1.2]:
                for load in [10_000, 35_000, 45_000]:
                    weather = {"wind": wind, "rain": rain, "snow": 0}
                    level = rate_weather(weather, load)["overall"]
                    with self.subTest(weather=weather, load=load):
                        self.assertEqual(int(heat_value(weather, load)), level)

    def test_heat_rises_between_two_limits(self):
        weather = {"wind": 30, "rain": 0, "snow": 0}

        self.assertEqual(heat_value(weather, LIGHT_LOAD), 1.5)


class CheckpointTests(SimpleTestCase):
    departure = datetime(2030, 1, 10, 15, 0, tzinfo=UTC)

    def test_spacing_and_finish(self):
        checkpoints = make_checkpoints(straight_route(60), 25, self.departure)

        self.assertEqual([point["mile"] for point in checkpoints], [0, 25, 50, 60])

    def test_finish_is_not_added_twice(self):
        checkpoints = make_checkpoints(straight_route(50), 25, self.departure)

        self.assertEqual([point["mile"] for point in checkpoints], [0, 25, 50])

    def test_arrival_times(self):
        checkpoints = make_checkpoints(straight_route(100), 50, self.departure)

        hours = [(point["eta"] - self.departure).seconds / 3600 for point in checkpoints]
        self.assertEqual(hours, [0, 1, 2])

    def test_covered_miles_add_up_to_the_trip(self):
        checkpoints = make_checkpoints(straight_route(60), 25, self.departure)

        covered = [point["miles_covered"] for point in checkpoints]
        self.assertEqual(covered, [12.5, 25, 17.5, 5])


class PlaceTests(SimpleTestCase):
    def find(self, country_code):
        result = {
            "display_name": "Somewhere",
            "lat": "40",
            "lon": "-100",
            "address": {"country_code": country_code},
        }
        cache.clear()
        with patch("planner.geocoding.get_json", return_value=[result]):
            return find_place("Somewhere")

    def test_place_in_the_usa(self):
        place = self.find("us")

        self.assertEqual(place["latitude"], 40)
        self.assertEqual(place["longitude"], -100)

    def test_place_in_another_country_is_an_error(self):
        with self.assertRaises(TripError):
            self.find("ca")

    def test_town_is_found_without_the_internet(self):
        with patch("planner.geocoding.get_json") as get_json:
            place = find_place("saint louis,mo")

        get_json.assert_not_called()
        self.assertEqual(place["name"], "St. Louis, MO")
        self.assertAlmostEqual(place["latitude"], 38.6, delta=0.1)
        self.assertAlmostEqual(place["longitude"], -90.2, delta=0.1)

    def test_message_when_the_place_search_is_down(self):
        cache.clear()
        with patch("planner.geocoding.get_json", side_effect=ServiceError("Down")):
            with self.assertRaisesMessage(ServiceError, "use a town and state"):
                find_place("1 Main Street, Denver")


    def test_time_zone(self):
        denver = {"latitude": 39.74, "longitude": -104.98}
        phoenix = {"latitude": 33.45, "longitude": -112.07}

        self.assertEqual(str(get_time_zone(denver)), "America/Denver")
        self.assertEqual(str(get_time_zone(phoenix)), "America/Phoenix")


class TownSuggestionTests(SimpleTestCase):
    def suggest(self, text):
        return self.client.get("/api/towns/", {"q": text}).json()["towns"]

    def test_bigger_cities_come_first(self):
        self.assertEqual(self.suggest("san f")[0], "San Francisco, CA")
        self.assertEqual(self.suggest("chi")[0], "Chicago, IL")

    def test_spelling_does_not_have_to_match(self):
        self.assertEqual(self.suggest("Saint Lou")[0], "St. Louis, MO")

    def test_state_makes_the_list_shorter(self):
        self.assertEqual(self.suggest("denver, c"), ["Denver, CO"])

    def test_one_letter_or_an_unknown_town_gives_nothing(self):
        self.assertEqual(self.suggest("s"), [])
        self.assertEqual(self.suggest("xyzxyz"), [])


class WeatherTests(SimpleTestCase):
    def test_rain_and_snow_are_read_from_the_end_of_the_hour(self):
        hours = read_hours(
            {
                "wind_speed_10m": [10, 99],
                "rain": [9, 0.1],
                "showers": [9, 0.2],
                "snowfall": [9, 0.5],
            }
        )

        self.assertEqual(hours, [{"wind": 10, "rain": 0.3, "snow": 0.5}])

    def test_request_has_the_places_units_and_hours(self):
        places = [
            {"latitude": 40, "longitude": -100},
            {"latitude": 41, "longitude": -101},
        ]
        first_hour = datetime(2030, 1, 10, 15, tzinfo=UTC)

        self.assertEqual(
            make_weather_request(places, first_hour, hours=2),
            {
                "latitude": "40.0000,41.0000",
                "longitude": "-100.0000,-101.0000",
                "hourly": "wind_speed_10m,rain,showers,snowfall",
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "GMT",
                "start_hour": "2030-01-10T15:00",
                "end_hour": "2030-01-10T17:00",
            },
        )

    def test_trip_after_the_end_of_the_forecast_is_an_error(self):
        now = datetime.now(UTC)
        check_forecast_reaches(now + timedelta(days=14))

        with self.assertRaises(TripError):
            check_forecast_reaches(now + timedelta(days=17))


class RoutingTests(SimpleTestCase):
    start = {"latitude": 35, "longitude": -100}
    finish = {"latitude": 36, "longitude": -100}

    def find(self, *answers):
        with patch("planner.routing.fetch_routes", side_effect=answers):
            return find_routes(self.start, self.finish)

    def test_copies_and_far_too_slow_routes_are_not_used(self):
        fast = straight_route(69)
        copy = straight_route(69, miles_per_hour=45)
        too_slow = straight_route(69, miles_per_hour=20, longitude=-101)
        second = straight_route(69, miles_per_hour=45, longitude=-102)
        third = straight_route(69, miles_per_hour=45, longitude=-103)

        routes = self.find([fast, copy], [too_slow], [second], [third])

        self.assertEqual(routes, [fast, second, third])

    def test_copy_limit_is_80_percent_shared_road(self):
        fast = straight_route(100)
        # The last miles of each route are on another road.
        shared_80 = fast[:81] + straight_route(100, longitude=-101)[81:]
        shared_81 = fast[:82] + straight_route(100, longitude=-102)[82:]
        no_road = [TripError("no road")] * 6

        self.assertEqual(self.find([fast, shared_80], *no_road), [fast, shared_80])
        self.assertEqual(self.find([fast, shared_81], *no_road), [fast])

    def test_two_routes_when_there_is_no_third(self):
        fast = straight_route(69)
        second = straight_route(69, longitude=-101)
        no_road = [TripError("no road")] * 6

        self.assertEqual(self.find([fast, second], *no_road), [fast, second])

    def test_two_routes_are_remembered_too(self):
        cache.clear()
        two_routes = [straight_route(69), straight_route(69, longitude=-101)]
        with patch("planner.routing.find_routes", return_value=two_routes) as find:
            get_routes(self.start, self.finish)
            get_routes(self.start, self.finish)

        self.assertEqual(find.call_count, 1)

    def test_out_and_back_to_the_side_point_is_cut(self):
        road = [(35, -100, 0, 0), (35.1, -100, 7, 0.1)]
        detour = [(35.1, -100.1, 5, 0.1), (35.1, -100, 5, 0.1)]
        rest = [(35.2, -100, 7, 0.1)]

        steps = cut_out_and_back(road + detour + rest, side_point_index=2)

        self.assertEqual(steps, road + rest)

    def test_reads_an_osrm_route_without_its_detour(self):
        mile = 1609.344
        # One mile to the junction, two to the side point, two back, three on.
        osrm_route = {
            "geometry": {
                "coordinates": [
                    [-100, 35.0],
                    [-100, 35.1],
                    [-101, 35.1],
                    [-100, 35.1],
                    [-100, 35.2],
                ]
            },
            "legs": [
                {"annotation": {"distance": [mile, 2 * mile], "duration": [3600, 60]}},
                {"annotation": {"distance": [2 * mile, 3 * mile], "duration": [60, 7200]}},
            ],
        }

        # Latitude first, then longitude, miles and hours since the start.
        self.assertEqual(
            read_route(osrm_route),
            [(35.0, -100, 0, 0), (35.1, -100, 1, 1), (35.2, -100, 4, 3)],
        )


def make_result(name, no_travel=0, severe=0, high=0, average=0, hours=1):
    return {
        "name": name,
        "no_travel_miles": no_travel,
        "severe_miles": severe,
        "high_miles": high,
        "average_risk": average,
        "hours": hours,
    }


class RecommendationTests(SimpleTestCase):
    def best_of(self, *routes):
        return rank_routes(routes)[0]["name"]

    def test_each_rule_beats_the_rules_after_it(self):
        blocked = make_result("blocked", no_travel=1)
        severe = make_result("severe", severe=1)
        high = make_result("high", high=1)
        average = make_result("average", average=0.1)
        slow = make_result("slow", hours=2)
        best = make_result("best")

        ranked = rank_routes([blocked, severe, high, average, slow, best])

        names = [route["name"] for route in ranked]
        self.assertEqual(names, ["best", "slow", "average", "high", "severe", "blocked"])

    def test_no_travel_loses_against_a_long_severe_route(self):
        blocked = make_result("blocked", no_travel=5)
        severe = make_result("severe", severe=200, average=3, hours=9)

        self.assertEqual(self.best_of(blocked, severe), "severe")

    def test_says_not_to_drive_when_every_route_is_blocked(self):
        ranked = [make_result("a", no_travel=5), make_result("b", no_travel=9)]

        self.assertIn("Do not drive", explain(ranked))

    def test_explains_why_each_other_route_lost(self):
        ranked = [
            make_result("a", hours=5),
            make_result("b", hours=6),
            make_result("c", severe=10, hours=4),
        ]

        self.assertEqual(
            explain(ranked),
            "Route 1 is recommended. Route 2 has a longer driving time. "
            "Route 3 has more Severe miles.",
        )

    def test_miles_and_average_risk(self):
        checkpoints = [
            {"levels": {"overall": LOW}, "miles_covered": 30},
            {"levels": {"overall": SEVERE}, "miles_covered": 10},
        ]
        summary = summarize_risk(checkpoints)

        self.assertEqual(summary["severe_miles"], 10)
        self.assertEqual(summary["average_risk"], 0.8)  # (30 * 0 + 10 * 3) / 40


def make_hourly(wind=5):
    """Hours 0 to 49 of one place, as Open-Meteo sends them."""
    hourly = {field: [0] * 50 for field in WEATHER_FIELDS}
    hourly["wind_speed_10m"] = [wind] * 50
    return hourly


class PlanApiTests(SimpleTestCase):
    """Both steps of the API, with the places and the routes replaced by fakes."""

    zone = ZoneInfo("America/Denver")
    place = {"name": "Denver", "latitude": 39.74, "longitude": -104.98}

    def setUp(self):
        cache.clear()
        self.routes = [
            straight_route(100, longitude=-100),
            straight_route(100, longitude=-101),
            straight_route(100, longitude=-102),
        ]
        self.fake("planner.trip.find_place", return_value=self.place)
        self.get_routes = self.fake("planner.trip.get_routes", return_value=self.routes)

        departure = datetime.now(self.zone) + timedelta(days=2)
        self.departure = departure.replace(hour=8, minute=0)
        self.form = {
            "start": "Southville",
            "finish": "Northville",
            "departure": f"{self.departure:%Y-%m-%dT%H:%M}",
            "load": "42000",
            "spacing": "50",
        }
        # 3 routes with 3 checkpoints each. Calm weather, except 40 mph wind at
        # the end of the first route in hour 2.
        self.weather = [make_hourly() for _ in range(9)]
        self.weather[2]["wind_speed_10m"][2] = 40

    def fake(self, name, **options):
        patcher = patch(name, **options)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def get_weather_request(self, **changes):
        """Step 1."""
        response = self.client.get("/api/routes/", {**self.form, **changes})
        return response.json()["weather_request"]

    def post(self, body):
        """Step 2."""
        query = urlencode(self.form)
        return self.client.post(f"/api/plan/?{query}", body, "application/json")

    def plan(self, weather):
        """Both steps, one after the other."""
        weather_request = self.get_weather_request()
        return self.post({"weather_request": weather_request, "weather": weather})

    def test_step_1_asks_for_every_checkpoint_and_hour(self):
        weather_request = self.get_weather_request()
        first_hour = self.departure.astimezone(UTC)
        last_hour = first_hour + timedelta(hours=49)

        self.assertEqual(len(weather_request["latitude"].split(",")), 9)
        self.assertEqual(weather_request["start_hour"], f"{first_hour:%Y-%m-%dT%H}:00")
        self.assertEqual(weather_request["end_hour"], f"{last_hour:%Y-%m-%dT%H}:00")

    def test_neighbours_share_a_forecast_on_a_very_long_trip(self):
        with patch("planner.trip.MOST_WEATHER_PLACES", 5):
            weather_request = self.get_weather_request()
            # Places 0 to 4 stand for checkpoints 0-1, 2-3, 4-5, 6-7 and 8.
            weather = [make_hourly() for _ in range(5)]
            weather[1] = make_hourly(wind=30)
            body = {"weather_request": weather_request, "weather": weather}
            trip = self.post(body).json()

        self.assertEqual(len(weather_request["latitude"].split(",")), 5)
        self.assertIn("share one forecast", trip["notes"][0])
        moderate = [route["level_miles"]["Moderate"] for route in trip["routes"]]
        self.assertEqual(moderate, [0, 25, 25])

    def test_changed_routes_are_an_error(self):
        weather_request = self.get_weather_request()
        moved = straight_route(100, longitude=-103)
        self.get_routes.return_value = [*self.routes[:2], moved]

        body = {"weather_request": weather_request, "weather": self.weather}
        response = self.post(body)

        self.assertEqual(response.status_code, 400)
        self.assertIn("routes have changed", response.json()["error"])

    def test_wrong_weather_is_a_clear_error(self):
        bad_values = [None, "5", True, -1, 5000, float("nan"), float("inf"), [5]]
        bad_places = [None, [], {}, {**make_hourly(), "rain": [0] * 49}]
        for value in bad_values:
            hourly = make_hourly()
            hourly["snowfall"][7] = value
            bad_places.append(hourly)
        bad_weather = [[*self.weather[:8], place] for place in bad_places]
        bad_weather += [None, "calm", self.weather[:8], [*self.weather, make_hourly()]]

        for weather in bad_weather:
            with self.subTest(weather=str(weather)[-60:]):
                response = self.plan(weather)
                self.assertIn(response.status_code, [400, 502])
                self.assertIn("weather", response.json()["error"])

    def test_gap_in_the_forecast_has_its_own_message(self):
        self.weather[4]["rain"][7] = None

        response = self.plan(self.weather)

        self.assertIn("has a gap", response.json()["error"])

    def test_wrong_body_is_a_clear_error(self):
        too_large = " " * 2_500_001
        for body in ["", "not json", "[]", "[" * 200_000, b"\xff", too_large]:
            with self.subTest(body=body[:10]):
                response = self.post(body)
                self.assertEqual(response.status_code, 400)
                self.assertTrue(response.json()["error"])

    def test_only_the_weather_at_the_arrival_hour_counts(self):
        # At 50 mph the truck is at mile 0, 50 and 100 in hour 0, 1 and 2.
        trip = self.plan(self.weather).json()
        stormy = trip["routes"][2]

        risks = [point["risk"]["overall"] for point in stormy["checkpoints"]]
        self.assertEqual(risks, ["Low", "Low", "Severe"])
        self.assertTrue(stormy["checkpoints"][2]["raised_by_load"])
        self.assertEqual(stormy["severe_miles"], 25)
        self.assertEqual(trip["routes"][0]["severe_miles"], 0)

    def test_departure_is_local_time_at_the_start(self):
        trip = self.plan(self.weather).json()

        self.assertIn("8:00 AM M", trip["departure"])  # MST or MDT

    def test_slider_has_hours_0_to_48(self):
        trip = self.plan(self.weather).json()

        self.assertEqual(len(trip["slider_times"]), 49)
        self.assertIn("8:00 AM M", trip["slider_times"][0])  # MST or MDT
        self.assertIn("9:00 AM M", trip["slider_times"][1])
        self.assertEqual(len(trip["routes"][0]["checkpoints"][0]["heat"]), 49)

    def test_no_recommendation_when_every_route_is_blocked(self):
        weather = [make_hourly(wind=60) for _ in range(9)]
        trip = self.plan(weather).json()

        self.assertFalse(trip["can_travel"])
        self.assertIn("Do not drive", trip["recommendation"])

    def test_bad_input_is_a_clear_error(self):
        bad_inputs = [
            {"start": ""},
            {"finish": "southville"},
            {"departure": "soon"},
            {"departure": "2020-01-01T08:00"},
            {"departure": "9999-12-31T23:00"},
            {"departure": f"{self.departure - timedelta(days=4):%Y-%m-%dT%H:%M}"},
            {"departure": f"{self.departure + timedelta(days=30):%Y-%m-%dT%H:%M}"},
            {"load": "heavy"},
            {"load": "nan"},
            {"load": "-1"},
            {"load": "80001"},
            {"spacing": "5"},
        ]
        for change in bad_inputs:
            with self.subTest(change=change):
                response = self.client.get("/api/routes/", {**self.form, **change})
                self.assertEqual(response.status_code, 400)
                self.assertTrue(response.json()["error"])


class NewYearTests(SimpleTestCase):
    def test_last_evening_of_the_year_is_accepted_when_the_server_is_in_the_next_year(self):
        with patch("planner.views.datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2027, 1, 1, 5)
            departure = read_departure("2026-12-31T22:00")

        self.assertEqual(departure, datetime(2026, 12, 31, 22))
