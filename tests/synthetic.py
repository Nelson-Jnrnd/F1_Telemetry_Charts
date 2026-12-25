"""Full-size synthetic sessions with known answers, for report tests.

The numbers are invented. They exist so that tests can check that a report finds
what was put into the data: true pace, tyre wear, stops and neutralisations.
"""

from __future__ import annotations

import math
import random

from f1_telemetry_charts.data.models import (
    CircuitCorner,
    CircuitInfo,
    DriverMetadata,
    LapRecord,
    QualifyingClassificationEntry,
    QualifyingSegmentClassification,
    SessionDataset,
    SessionMetadata,
    SourceProvenance,
    TelemetrySample,
    WeatherSample,
)

TEAMS = [
    ("Red Bull Racing", "3671C6", ("VER", "TSU")),
    ("McLaren", "FF8000", ("NOR", "PIA")),
    ("Ferrari", "E80020", ("LEC", "HAM")),
    ("Mercedes", "27F4D2", ("RUS", "ANT")),
    ("Aston Martin", "229971", ("ALO", "STR")),
    ("Alpine", "0093CC", ("GAS", "COL")),
    ("Williams", "64C4FF", ("ALB", "SAI")),
    ("Racing Bulls", "6692FF", ("HAD", "LAW")),
    ("Kick Sauber", "52E252", ("HUL", "BOR")),
    ("Haas F1 Team", "B6BABD", ("OCO", "BEA")),
]
LENGTH_M = 5400.0
WEAR = {"SOFT": 0.10, "MEDIUM": 0.06, "HARD": 0.03}
OFFSET = {"SOFT": 0.0, "MEDIUM": 0.5, "HARD": 0.9}
FUEL = 100.0 * 5.4 / 305.0 * 0.03


def drivers() -> list[str]:
    return [team[2][index] for index in (0, 1) for team in TEAMS]


def skill(driver: str) -> float:
    """True pace deficit in seconds per lap. NOR is the quickest car."""

    order = ["NOR", "VER", "PIA", "LEC", "RUS", "HAM", "ANT", "ALB", "SAI", "HAD"]
    order += [code for code in drivers() if code not in order]
    return order.index(driver) * 0.12


def _metadata(session: str) -> SessionMetadata:
    return SessionMetadata(season=2025, event="Test Grand Prix", session=session, round_number=1)


def _dataset(session: str, laps: list[LapRecord], **extra) -> SessionDataset:
    details = extra.pop("details", {})
    return SessionDataset(
        metadata=_metadata(session),
        drivers=[
            DriverMetadata(
                abbreviation=code,
                full_name=f"Driver {code}",
                team_name=team,
                team_color=color,
                **details.get(code, {}),
            )
            for team, color, pair in TEAMS
            for code in pair
        ],
        laps=laps,
        weather=[
            WeatherSample(time_seconds=0, air_temp_c=24, track_temp_c=38, rainfall=False),
            WeatherSample(time_seconds=5000, air_temp_c=23, track_temp_c=33, rainfall=False),
        ],
        provenance=SourceProvenance(provider="synthetic", cache_status="fixture"),
        **extra,
    )


def race(session: str = "Race", total: int = 57) -> SessionDataset:
    """NOR has the best pace and wins from tenth; VER starts from pole.

    A safety car covers laps 30 to 33. BEA retires on lap 20.
    """

    rng = random.Random(7)
    grid = ["VER", "PIA", "LEC", "RUS", "HAM", "ANT", "ALB", "SAI", "HAD", "NOR"]
    grid += [code for code in drivers() if code not in grid]
    plans = {
        code: [("MEDIUM", 16 + index % 5), ("HARD", 99)]
        if index % 4
        else [("SOFT", 12 + index % 3), ("HARD", 34), ("MEDIUM", 99)]
        for index, code in enumerate(grid)
    }
    clock = {code: 3600.0 + 0.35 * index for index, code in enumerate(grid)}
    laps: list[LapRecord] = []
    state = {code: [0, 1] for code in grid}  # stint index, tyre age
    pit_exit: dict[str, float] = {}
    for number in range(1, total + 1):
        safety = 30 <= number <= 33
        finished = []
        for code in grid:
            if code == "BEA" and number > 20:
                continue
            index, age = state[code]
            compound, until = plans[code][index]
            time = (
                91.0
                + skill(code)
                + OFFSET[compound]
                + WEAR[compound] * age
                + FUEL * (total - number)
                + rng.gauss(0, 0.18)
            )
            if number == 1:
                time += 5 + 0.3 * grid.index(code)
            if safety:
                time = 130 + rng.gauss(0, 0.5)
            start = clock[code]
            out = pit_exit.pop(code, None)
            stopping = number == until and number < total
            if stopping:
                time += 4
            if out is not None:
                time += 18
            end = start + time
            finished.append((end, code))
            laps.append(
                LapRecord(
                    driver=code,
                    lap_number=number,
                    lap_start_time_seconds=start,
                    lap_end_time_seconds=end,
                    lap_time_seconds=round(time, 3),
                    compound=compound,
                    tyre_age=age,
                    stint=index + 1,
                    is_pit_in_lap=stopping,
                    is_pit_out_lap=out is not None,
                    pit_in_time_seconds=end - 3 if stopping else None,
                    pit_out_time_seconds=start + 19.5 if out is not None else None,
                    is_accurate=not (stopping or out is not None or safety),
                    track_status="4" if safety else "1",
                )
            )
            clock[code] = end
            state[code] = [index + 1, 1] if stopping else [index, age + 1]
            if stopping:
                pit_exit[code] = end
        if safety:
            # The field closes up behind the safety car.
            for rank, (end, code) in enumerate(sorted(finished)):
                clock[code] = min(clock[code], min(finished)[0] + 0.8 * rank)
                laps[-len(finished) + [c for _, c in finished].index(code)] = laps[
                    -len(finished) + [c for _, c in finished].index(code)
                ].model_copy(update={"lap_end_time_seconds": clock[code]})
        ranking = [
            lap.driver
            for lap in sorted(laps[-len(finished):], key=lambda lap: lap.lap_end_time_seconds)
        ]
        laps[-len(finished):] = [
            lap.model_copy(update={"position": ranking.index(lap.driver) + 1})
            for lap in laps[-len(finished):]
        ]
    order = [lap.driver for lap in sorted(laps[-19:], key=lambda lap: lap.position)] + ["BEA"]
    first = min(clock[code] for code in order[:-1])
    details = {
        code: {
            "classification_position": index,
            "classified_position": "R" if code == "BEA" else str(index),
            "grid_position": grid.index(code) + 1,
            "result_status": "Retired" if code == "BEA" else "Finished",
            "gap_to_winner_seconds": None if code == "BEA" else round(clock[code] - first, 3),
        }
        for index, code in enumerate(order, start=1)
    }
    return _dataset(session, laps, details=details)


def _corner_speed(position: float) -> float:
    return 210 + 100 * math.sin(position * math.tau * 5) * (0.7 + 0.3 * math.cos(position * math.tau))


def _trace(driver: str, number: int, start: float, seconds: float, bias: float) -> list[TelemetrySample]:
    """A lap whose speed integrates to the circuit length over the lap time."""

    count = 380
    speeds = []
    for index in range(count):
        position = index / (count - 1)
        speeds.append(_corner_speed(position) + (bias if 0.4 < position < 0.6 else 0))
    step = seconds / (count - 1)
    distance, points = 0.0, [0.0]
    for index in range(1, count):
        distance += (speeds[index] + speeds[index - 1]) / 2 / 3.6 * step
        points.append(distance)
    scale = LENGTH_M / distance
    return [
        TelemetrySample(
            driver=driver,
            lap_number=number,
            distance_m=points[index] * scale,
            session_time_seconds=start + index * step,
            x=4000 * math.cos(points[index] / distance * math.tau) + 900 * math.cos(3 * points[index] / distance * math.tau),
            y=2500 * math.sin(points[index] / distance * math.tau) + 500 * math.sin(2 * points[index] / distance * math.tau),
            speed_kph=speeds[index] * scale,
            throttle_percent=100 if speeds[index] > 200 else 40,
            brake=speeds[index] < 150,
            gear=6,
        )
        for index in range(count)
    ]


def _circuit() -> CircuitInfo:
    return CircuitInfo(
        source="synthetic",
        reason="test",
        corners=[
            CircuitCorner(number=index, label=str(index), x=0, y=0, distance_m=LENGTH_M * index / 11)
            for index in range(1, 11)
        ],
    )


def qualifying(session: str = "Qualifying") -> SessionDataset:
    """NOR takes pole; its middle sector is where the time comes from."""

    rng = random.Random(3)
    laps: list[LapRecord] = []
    remaining = sorted(drivers(), key=skill)
    segments = []
    results: list[str] = []
    for index, (segment, through) in enumerate((("Q1", 15), ("Q2", 10), ("Q3", 0))):
        entries = []
        for code in remaining:
            for attempt in (1, 2):
                number = index * 6 + attempt * 3 - 1
                base = 88.0 - 0.4 * index - 0.15 * attempt + skill(code) + rng.gauss(0, 0.03)
                parts = [base * 0.31, base * 0.40 - (0.15 if code == "NOR" else 0), base * 0.29]
                seconds = round(sum(parts), 3)
                start = 1000.0 + index * 1500 + attempt * 400 + remaining.index(code) * 5
                laps.append(
                    LapRecord(
                        driver=code, lap_number=number, lap_start_time_seconds=start,
                        lap_end_time_seconds=start + seconds, lap_time_seconds=seconds,
                        compound="SOFT", stint=index * 2 + attempt, tyre_age=2,
                        qualifying_segment=segment, track_status="1", is_accurate=True,
                        sector_1_time_seconds=round(parts[0], 3),
                        sector_2_time_seconds=round(parts[1], 3),
                        sector_3_time_seconds=round(parts[2], 3),
                        speed_trap_kph=320 + rng.random() * 8,
                    )
                )
            best = min(
                lap.lap_time_seconds
                for lap in laps
                if lap.driver == code and lap.qualifying_segment == segment
            )
            entries.append((best, code))
        entries.sort()
        segments.append(
            QualifyingSegmentClassification(
                segment=segment,
                entries=[
                    QualifyingClassificationEntry(
                        driver=code, position=place, time_seconds=best,
                        advanced=place <= through if through else None,
                    )
                    for place, (best, code) in enumerate(entries, start=1)
                ],
            )
        )
        ranking = [code for _, code in entries]
        results = ranking[through:] + results
        remaining = ranking[:through]
    details = {
        code: {"classification_position": place} for place, code in enumerate(results, start=1)
    }
    telemetry = []
    for code in results[:2]:
        lap = min(
            (lap for lap in laps if lap.driver == code and lap.qualifying_segment == "Q3"),
            key=lambda lap: lap.lap_time_seconds,
        )
        telemetry += _trace(
            code, lap.lap_number, lap.lap_start_time_seconds, lap.lap_time_seconds,
            25 if code == "NOR" else 0,
        )
    return _dataset(
        session, laps, details=details, qualifying_segments=segments,
        telemetry=telemetry, circuit_info=_circuit(),
    )


def practice(session: str = "Practice 2") -> SessionDataset:
    """One quick soft lap and one eight-lap medium run for every driver."""

    rng = random.Random(5)
    laps = []
    for code in drivers():
        plan = [("SOFT", 1, 95.0), ("SOFT", 2, 88.0), ("SOFT", 3, 96.0)]
        plan += [("MEDIUM", 1, 97.0)]
        plan += [("MEDIUM", age, 92.0 + WEAR["MEDIUM"] * age - FUEL * age) for age in range(2, 10)]
        clock = 1000.0
        for number, (compound, age, base) in enumerate(plan, start=1):
            seconds = round(base + skill(code) + rng.gauss(0, 0.05), 3)
            laps.append(
                LapRecord(
                    driver=code, lap_number=number, lap_start_time_seconds=clock,
                    lap_end_time_seconds=clock + seconds, lap_time_seconds=seconds,
                    compound=compound, tyre_age=age, stint=1 if compound == "SOFT" else 2,
                    is_pit_out_lap=age == 1, is_pit_in_lap=number == 3,
                    track_status="1", is_accurate=age != 1,
                    sector_1_time_seconds=seconds * 0.3,
                    sector_2_time_seconds=seconds * 0.4,
                    sector_3_time_seconds=seconds * 0.3,
                )
            )
            clock += seconds
    telemetry = []
    for code in ("NOR", "VER"):
        lap = next(lap for lap in laps if lap.driver == code and lap.lap_number == 2)
        telemetry += _trace(code, 2, lap.lap_start_time_seconds, lap.lap_time_seconds, 10 if code == "NOR" else 0)
    return _dataset(session, laps, telemetry=telemetry, circuit_info=_circuit())
