from __future__ import annotations

from datetime import datetime, timezone
import sys
import tempfile
import types
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

from f1_telemetry_charts.data import DataGatewayError, SessionQuery, TelemetrySample
from f1_telemetry_charts.data.gateways import FastF1SessionGateway
from f1_telemetry_charts.data.gateways.fastf1 import (
    _duration_seconds_or_none,
    _lap_records_from_laps,
    _merge_position_columns,
    _percentage_or_none,
    _session_to_dataset,
    _practice_classification_from_results,
    _qualifying_segments_from_results,
    _reference_lap_numbers,
    _telemetry_samples_from_lap_methods,
    _telemetry_samples_from_laps,
    _timing_app_records_from_session,
    _timing_lap_delta,
    _timing_stream_records_from_session,
)


class FastF1GatewayTests(unittest.TestCase):
    def test_fastf1_missing_duration_does_not_persist_nan(self) -> None:
        self.assertIsNone(_duration_seconds_or_none(_Duration(float("nan"))))

    def test_fastf1_timing_lap_delta_preserves_official_lap_relationship(self) -> None:
        self.assertEqual(_timing_lap_delta("1 LAP"), 1)
        self.assertEqual(_timing_lap_delta("+2 LAPS"), 2)
        self.assertIsNone(_timing_lap_delta("+12.345"))

    def test_cache_only_requires_existing_cache_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_cache = Path(temp_dir) / "missing"
            gateway = FastF1SessionGateway(missing_cache, cache_only=True)

            with self.assertRaises(DataGatewayError) as raised:
                gateway.load_session(_query())

        self.assertIn("cache-only mode", str(raised.exception))

    def test_fastf1_gateway_normalizes_fastf1_shaped_session(self) -> None:
        fake_fastf1 = _fake_fastf1_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(sys.modules, {"fastf1": fake_fastf1}):
                dataset = FastF1SessionGateway(temp_dir).load_session(_query())

        self.assertEqual(dataset.metadata.season, 2023)
        self.assertEqual(dataset.metadata.event, "Bahrain Grand Prix")
        self.assertEqual(
            dataset.metadata.starts_at, datetime(2023, 3, 5, 15, 0, tzinfo=timezone.utc)
        )
        self.assertEqual(dataset.provenance.provider, "FastF1")
        self.assertEqual(dataset.drivers[0].abbreviation, "VER")
        self.assertEqual(dataset.drivers[0].classification_position, 1)
        self.assertEqual(dataset.drivers[0].grid_position, 1)
        self.assertEqual(dataset.drivers[0].result_status, "Finished")
        self.assertEqual(dataset.drivers[0].country_code, "NED")
        self.assertEqual(dataset.drivers[0].headshot_url, "https://example.test/ver.png")
        self.assertEqual(dataset.style.driver_colors["VER"].color, "#112233")
        self.assertEqual(
            dataset.style.driver_colors["VER"].source,
            "fastf1_driver_color",
        )
        self.assertEqual(dataset.style.compound_colors["SOFT"].color, "#DA291C")
        self.assertEqual(
            dataset.style.compound_colors["SOFT"].source,
            "fastf1_compound_mapping",
        )
        self.assertEqual(dataset.laps[0].lap_time_seconds, 96.0)
        self.assertEqual(dataset.weather[0].air_temp_c, 26.0)
        self.assertIsNotNone(dataset.circuit_info)
        assert dataset.circuit_info is not None
        self.assertEqual(dataset.circuit_info.source, "fastf1_circuit_info")
        self.assertEqual(dataset.circuit_info.rotation_degrees, 42.0)
        self.assertEqual([corner.label for corner in dataset.circuit_info.corners], ["1", "2A"])
        self.assertEqual(dataset.circuit_info.corners[1].distance_m, 125.0)
        self.assertEqual(dataset.missing_data[0].field, "telemetry")

    def test_missing_lap_data_is_a_clear_error(self) -> None:
        class DataNotLoadedError(Exception):
            pass

        class EmptySession:
            def load(self, **_: object) -> None:
                return None

            @property
            def laps(self) -> object:
                raise DataNotLoadedError("not loaded")

        fake = _fake_fastf1_module()
        fake.get_session = lambda *_: EmptySession()
        query = SessionQuery(season=2024, event="Bahrain", session="R", drivers=["*"])
        with tempfile.TemporaryDirectory() as folder, patch.dict("sys.modules", {"fastf1": fake}):
            with self.assertRaisesRegex(DataGatewayError, "no lap data for 2024 Bahrain R"):
                FastF1SessionGateway(folder).load_session(query)
            with self.assertRaisesRegex(DataGatewayError, "not in the FastF1 cache"):
                FastF1SessionGateway(folder, cache_only=True).load_session(query)

    def test_fastf1_gateway_always_loads_race_control_messages(self) -> None:
        # FastF1 cannot classify practice or flag deleted laps without them.
        fake_fastf1 = _fake_fastf1_module()
        requested: dict[str, object] = {}
        session = _FakeSession()
        session.load = lambda **values: requested.update(values)
        fake_fastf1.get_session = lambda *_: session
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(sys.modules, {"fastf1": fake_fastf1}):
                FastF1SessionGateway(temp_dir).load_session(_query())

        self.assertTrue(requested["messages"])

    def test_qualifying_cut_offs_follow_the_size_of_the_field(self) -> None:
        for entrants, second_segment in ((20, 15), (22, 16)):
            rows = _FakeRows(
                [
                    {
                        "Abbreviation": f"D{position:02d}",
                        "Position": position,
                        "Q1": _Duration(90 + position / 10),
                        "Q2": _Duration(89 + position / 10) if position <= second_segment else None,
                        "Q3": _Duration(88 + position / 10) if position <= 10 else None,
                    }
                    for position in range(1, entrants + 1)
                ]
            )
            for name in ("Qualifying", "Sprint Qualifying"):
                segments = _qualifying_segments_from_results(rows, name)
                self.assertEqual(
                    [len(segment.entries) for segment in segments], [entrants, second_segment, 10]
                )
                self.assertEqual(
                    sum(entry.advanced for entry in segments[0].entries), second_segment
                )

    def test_reference_laps_are_the_fastest_valid_lap_of_each_segment(self) -> None:
        def row(number: int, end: float, seconds: float, deleted: bool = False) -> dict:
            return {
                "LapNumber": number,
                "Time": _Duration(end),
                "LapTime": _Duration(seconds),
                "Deleted": deleted,
            }

        laps = _FakeLaps(
            [row(2, 100, 90), row(3, 200, 89), row(5, 1100, 87, True), row(6, 1200, 88), row(8, 2100, 88.5)]
        )
        self.assertEqual(_reference_lap_numbers(laps, [1000, 2000]), {3, 6, 8})
        self.assertEqual(_reference_lap_numbers(laps, None), {6})

    def test_fastf1_gateway_records_cache_only_provenance(self) -> None:
        fake_fastf1 = _fake_fastf1_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(sys.modules, {"fastf1": fake_fastf1}):
                dataset = FastF1SessionGateway(temp_dir, cache_only=True).load_session(
                    _query()
                )

        self.assertEqual(dataset.provenance.cache_status, "cache-only")
        self.assertFalse(dataset.provenance.fetched_from_network)
        self.assertEqual(fake_fastf1._offline_modes, [True, False])

    def test_fastf1_gateway_keeps_all_laps_when_all_drivers_requested(self) -> None:
        fake_fastf1 = _fake_fastf1_module()
        query = SessionQuery(
            season=2023,
            event="Bahrain Grand Prix",
            session="Race",
            drivers=["*"],
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(sys.modules, {"fastf1": fake_fastf1}):
                dataset = FastF1SessionGateway(temp_dir).load_session(query)

        self.assertEqual([driver.abbreviation for driver in dataset.drivers], ["VER", "PER"])
        self.assertEqual({lap.driver for lap in dataset.laps}, {"VER", "PER"})

    def test_fastf1_gateway_normalizes_timing_stream_records(self) -> None:
        fake_fastf1 = _fake_fastf1_module()
        fake_fastf1.get_session = lambda *_: _FakeTimingSession()
        fake_fastf1.api = types.SimpleNamespace(
            timing_data=lambda path: (
                None,
                _FakeRows(
                    [
                        {
                            "Time": _Duration(97.254),
                            "Driver": "1",
                            "Position": 1,
                            "GapToLeader": None,
                            "IntervalToPositionAhead": None,
                        },
                        {
                            "Time": _Duration(97.254),
                            "Driver": "11",
                            "Position": 2,
                            "GapToLeader": _Duration(1.234),
                            "IntervalToPositionAhead": "+1.234",
                        },
                    ]
                ),
            )
        )
        query = SessionQuery(
            season=2023,
            event="Bahrain Grand Prix",
            session="Race",
            drivers=["VER", "PER"],
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(sys.modules, {"fastf1": fake_fastf1}):
                dataset = FastF1SessionGateway(temp_dir).load_session(query)

        self.assertEqual([record.driver for record in dataset.timing], ["VER", "PER"])
        self.assertEqual(dataset.timing[0].position, 1)
        self.assertEqual(dataset.timing[0].gap_to_leader_seconds, 0.0)
        self.assertEqual(dataset.timing[0].gap_parse_status, "leader")
        self.assertEqual(dataset.timing[1].gap_to_leader_seconds, 1.234)
        self.assertEqual(dataset.timing[1].interval_to_ahead_seconds, 1.234)

    def test_fastf1_timing_stream_records_fail_softly_without_private_api(self) -> None:
        session = _FakeTimingSession()

        records = _timing_stream_records_from_session(
            session,
            [
                session_driver("1", "VER"),
                session_driver("11", "PER"),
            ],
            fastf1_module=types.SimpleNamespace(),
        )

        self.assertEqual(records, [])

    def test_fastf1_gateway_normalizes_sparse_timing_app_records(self) -> None:
        session = _FakeTimingSession()
        records = _timing_app_records_from_session(
            session,
            [
                session_driver("1", "VER"),
                session_driver("11", "PER"),
            ],
            fastf1_module=types.SimpleNamespace(
                api=types.SimpleNamespace(
                    timing_app_data=lambda path: _FakeRows(
                        [
                            {
                                "Time": _Duration(97.254),
                                "Driver": "1",
                                "LapNumber": 2,
                                "LapTime": _Duration(97.254),
                                "Stint": 1,
                                "TotalLaps": 2,
                                "Compound": "SOFT",
                                "StartLaps": 1,
                            },
                            {
                                "Time": _Duration(145.31),
                                "Driver": "1",
                                "LapNumber": 2,
                                "LapTime": None,
                                "Stint": 1,
                                "TotalLaps": 3,
                                "Compound": None,
                                "StartLaps": None,
                            },
                        ]
                    )
                )
            ),
        )

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].driver, "VER")
        self.assertEqual(records[0].lap_time_seconds, 97.254)
        self.assertEqual(records[0].compound, "SOFT")
        self.assertEqual(records[1].total_laps, 3)
        self.assertEqual(records[1].source, "fastf1_timing_app_data")

    def test_fastf1_canonical_geometry_uses_unfiltered_loaded_session(self) -> None:
        session = _FakeSession()
        query = SessionQuery(
            season=2023,
            event="Bahrain Grand Prix",
            session="Race",
            drivers=["PER"],
        )

        def telemetry_for_laps(laps, *, session):
            drivers = {row["Driver"] for row in laps._rows}
            if drivers == {"PER"}:
                return [
                    TelemetrySample(
                        driver="PER",
                        lap_number=1,
                        distance_m=0,
                        speed_kph=200,
                    )
                ]
            return [
                TelemetrySample(driver="VER", lap_number=1, distance_m=0, x=0, y=0),
                TelemetrySample(driver="VER", lap_number=1, distance_m=100, x=10, y=5),
                TelemetrySample(driver="VER", lap_number=1, distance_m=200, x=20, y=0),
                TelemetrySample(driver="PER", lap_number=1, distance_m=0, speed_kph=200),
            ]

        with patch(
            "f1_telemetry_charts.data.gateways.fastf1._telemetry_samples_from_laps",
            side_effect=telemetry_for_laps,
        ):
            dataset = _session_to_dataset(
                session=session,
                query=query,
                cache_only=False,
                fastf1_module=_fake_fastf1_module(),
            )

        self.assertEqual([driver.abbreviation for driver in dataset.drivers], ["PER"])
        self.assertEqual({sample.driver for sample in dataset.telemetry}, {"PER"})
        self.assertIsNotNone(dataset.track_geometry)
        assert dataset.track_geometry is not None
        self.assertEqual(dataset.track_geometry.source_driver, "VER")
        self.assertEqual(dataset.track_geometry.source_lap, 1)

    def test_fastf1_percentage_channels_are_clamped_to_model_range(self) -> None:
        self.assertEqual(_percentage_or_none(104.0), 100.0)
        self.assertEqual(_percentage_or_none(-2.0), 0.0)
        self.assertIsNone(_percentage_or_none(None))

    def test_fastf1_missing_lap_values_do_not_become_pit_or_valid_flags(self) -> None:
        laps = _FakeRows(
            [
                {
                    "Driver": "VER",
                    "LapNumber": 1,
                    "LapTime": _Duration(96.0),
                    "Compound": "SOFT",
                    "TyreLife": 7.0,
                    "Stint": 1,
                    "Position": 1,
                    "PitInTime": "NaT",
                    "PitOutTime": float("nan"),
                    "Deleted": float("nan"),
                    "IsGenerated": "NaT",
                    "IsAccurate": float("nan"),
                    "Sector1Time": float("nan"),
                    "Sector2Time": _Duration(42.0),
                    "Sector3Time": _Duration(24.0),
                    "TrackStatus": "1",
                }
            ]
        )

        records = _lap_records_from_laps(laps)

        self.assertFalse(records[0].is_pit_in_lap)
        self.assertFalse(records[0].is_pit_out_lap)
        self.assertIsNone(records[0].pit_in_time_seconds)
        self.assertIsNone(records[0].pit_out_time_seconds)
        self.assertFalse(records[0].is_deleted)
        self.assertFalse(records[0].is_generated)
        self.assertIsNone(records[0].is_accurate)
        self.assertIsNone(records[0].sector_1_time_seconds)
        self.assertEqual(records[0].tyre_age, 7.0)

    def test_fastf1_practice_classification_uses_only_official_result_rows(self) -> None:
        rows = _FakeRows([
            {"Abbreviation": "AAA", "Position": 1, "FastestLapTime": _Duration(90.1), "Laps": 24, "Status": ""},
            {"Abbreviation": "BBB", "Position": 2, "FastestLapTime": _Duration(90.3), "Laps": 25, "Status": ""},
        ])
        entries = _practice_classification_from_results(rows, "FP2")
        self.assertEqual([item.driver for item in entries], ["AAA", "BBB"])
        self.assertAlmostEqual(entries[1].gap_seconds or 0.0, 0.2)
        self.assertEqual(_practice_classification_from_results(rows, "Race"), [])

    def test_fastf1_position_columns_merge_into_telemetry(self) -> None:
        try:
            import pandas as pd
        except ImportError:
            self.skipTest("pandas is not installed")

        telemetry = pd.DataFrame(
            {
                "SessionTime": [
                    pd.Timedelta(seconds=0),
                    pd.Timedelta(seconds=1),
                ],
                "Speed": [200, 210],
                "Throttle": [80, 90],
                "Brake": [False, False],
                "nGear": [6, 7],
            }
        )
        position = pd.DataFrame(
            {
                "SessionTime": [
                    pd.Timedelta(seconds=0),
                    pd.Timedelta(seconds=1),
                ],
                "X": [10.0, 20.0],
                "Y": [30.0, 40.0],
                "Z": [1.0, 2.0],
                "Status": ["OnTrack", "OnTrack"],
            }
        )

        merged = _merge_position_columns(telemetry, position, pd_module=pd)

        self.assertEqual(merged["X"].tolist(), [10.0, 20.0])
        self.assertEqual(merged["Y"].tolist(), [30.0, 40.0])
        self.assertEqual(merged["PositionStatus"].tolist(), ["OnTrack", "OnTrack"])

    def test_grouped_telemetry_matches_fastf1_lap_methods_for_cached_smoke(self) -> None:
        cache_dir = Path(".cache/fastf1-smoke")
        if not cache_dir.exists():
            self.skipTest("FastF1 smoke cache is not available")

        try:
            import fastf1
        except ImportError:
            self.skipTest("FastF1 is not installed")

        fastf1.Cache.enable_cache(str(cache_dir))
        fastf1.Cache.offline_mode(True)
        try:
            session = fastf1.get_session(2023, "Bahrain Grand Prix", "Race")
            session.load(laps=True, telemetry=True, weather=True, messages=False)
        finally:
            fastf1.Cache.offline_mode(False)

        laps = session.laps.pick_drivers(["VER", "PER"])
        optimized = _telemetry_samples_from_laps(laps, session=session)
        reference = _telemetry_samples_from_lap_methods(laps)

        optimized_by_lap = _samples_by_lap(optimized)
        reference_by_lap = _samples_by_lap(reference)
        self.assertEqual(set(optimized_by_lap), set(reference_by_lap))

        for key, reference_samples in reference_by_lap.items():
            optimized_samples = optimized_by_lap[key]
            self.assertEqual(len(optimized_samples), len(reference_samples), key)
            for optimized_sample, reference_sample in zip(
                optimized_samples, reference_samples, strict=True
            ):
                self.assertAlmostEqual(
                    optimized_sample.distance_m,
                    reference_sample.distance_m,
                    places=9,
                    msg=str(key),
                )
                self.assertEqual(optimized_sample.speed_kph, reference_sample.speed_kph)
                self.assertEqual(
                    optimized_sample.throttle_percent,
                    reference_sample.throttle_percent,
                )
                self.assertEqual(optimized_sample.brake, reference_sample.brake)
                self.assertEqual(optimized_sample.gear, reference_sample.gear)


def _query() -> SessionQuery:
    return SessionQuery(
        season=2023,
        event="Bahrain Grand Prix",
        session="Race",
        drivers=["VER"],
    )


def _fake_fastf1_module():
    module = types.SimpleNamespace()
    module._offline_modes = []
    module.Cache = types.SimpleNamespace(
        enable_cache=lambda _: None,
        offline_mode=lambda enabled: module._offline_modes.append(enabled),
    )
    module.plotting = types.SimpleNamespace(
        get_driver_color=_fake_driver_color,
        get_team_color=lambda *_args, **_kwargs: "#445566",
        get_compound_mapping=lambda **_kwargs: {"SOFT": "#DA291C"},
    )
    module.get_session = lambda *_: _FakeSession()
    return module


def session_driver(number: str, abbreviation: str):
    from f1_telemetry_charts.data import DriverMetadata

    return DriverMetadata(driver_number=number, abbreviation=abbreviation)


def _fake_driver_color(identifier: str, **_: object) -> str:
    if identifier == "VER":
        return "112233"
    raise KeyError(identifier)


def _samples_by_lap(samples):
    grouped = defaultdict(list)
    for sample in samples:
        grouped[(sample.driver, sample.lap_number)].append(sample)
    return grouped


class _FakeSession:
    name = "Race"
    date = datetime(2023, 3, 5, 15, 0)
    event = types.SimpleNamespace(RoundNumber=1)

    def __init__(self) -> None:
        self.laps = _FakeLaps(
            [
                {
                    "Driver": "VER",
                    "LapNumber": 1,
                    "LapTime": _Duration(96.0),
                    "Compound": "SOFT",
                    "Stint": 1,
                    "Position": 1,
                    "PitInTime": None,
                    "PitOutTime": None,
                },
                {
                    "Driver": "PER",
                    "LapNumber": 1,
                    "LapTime": _Duration(97.0),
                    "Compound": "SOFT",
                    "Stint": 1,
                    "Position": 2,
                    "PitInTime": None,
                    "PitOutTime": None,
                }
            ]
        )
        self.results = _FakeRows(
            [
                {
                    "DriverNumber": "1",
                    "Abbreviation": "VER",
                    "FullName": "Max Verstappen",
                    "TeamName": "Red Bull Racing",
                    "TeamColor": "#3671C6",
                    "CountryCode": "NED",
                    "HeadshotUrl": "https://example.test/ver.png",
                    "Position": 1,
                    "GridPosition": 1,
                    "Status": "Finished",
                },
                {
                    "DriverNumber": "11",
                    "Abbreviation": "PER",
                    "FullName": "Sergio Perez",
                    "TeamName": "Red Bull Racing",
                    "TeamColor": "#3671C6",
                    "CountryCode": "MEX",
                    "HeadshotUrl": "https://example.test/per.png",
                    "Position": 2,
                    "GridPosition": 2,
                    "Status": "Finished",
                }
            ]
        )
        self.weather_data = _FakeRows(
            [
                {
                    "Time": _Duration(0.0),
                    "AirTemp": 26.0,
                    "TrackTemp": 31.0,
                    "Humidity": 40.0,
                    "Rainfall": False,
                }
            ]
        )

    def load(self, **_: object) -> None:
        return None

    def get_circuit_info(self):
        return _FakeCircuitInfo()


class _FakeTimingSession(_FakeSession):
    api_path = "/static/2023-bahrain-race"


class _FakeCircuitInfo:
    rotation = 42.0

    def __init__(self) -> None:
        self.corners = _FakeRows(
            [
                {
                    "X": 0.0,
                    "Y": 0.0,
                    "Number": 1,
                    "Letter": "",
                    "Angle": 10.0,
                    "Distance": 0.0,
                },
                {
                    "X": 80.0,
                    "Y": 45.0,
                    "Number": 2,
                    "Letter": "A",
                    "Angle": 20.0,
                    "Distance": 125.0,
                },
            ]
        )


class _FakeRows:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self._rows = rows

    def iterrows(self):
        for index, row in enumerate(self._rows):
            yield index, row

    @property
    def columns(self):
        if not self._rows:
            return []
        keys = []
        for row in self._rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        return keys

    @property
    def empty(self):
        return not self._rows


class _FakeLaps(_FakeRows):
    def pick_drivers(self, drivers: list[str]):
        return _FakeLaps([row for row in self._rows if row["Driver"] in drivers])


class _Duration:
    def __init__(self, seconds: float) -> None:
        self._seconds = seconds

    def total_seconds(self) -> float:
        return self._seconds


if __name__ == "__main__":
    unittest.main()
