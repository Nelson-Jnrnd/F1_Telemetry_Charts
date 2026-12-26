"""Lap selection and pace measures shared by every session report."""

from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from math import sqrt
from statistics import median, stdev

from f1_telemetry_charts.data.models import LapRecord, SessionDataset, TelemetrySample
from f1_telemetry_charts.session_report.models import Strength

NEUTRALISED = {"4": "SC", "5": "Red flag", "6": "VSC", "7": "VSC"}
SLOW_LAP_FACTOR = 1.05
TRAFFIC_GAP_SECONDS = 2.0
MIN_PACE_LAPS = 5
MIN_STINT_LAPS = 6
FUEL_SECONDS_PER_KG = 0.03
RACE_DISTANCE_KM = 305.0


def format_lap(seconds: float | None, digits: int = 3) -> str:
    if seconds is None:
        return "–"
    seconds = round(seconds, digits)
    minutes, rest = divmod(seconds, 60)
    width = digits + 3 if digits else 2
    return f"{int(minutes)}:{rest:0{width}.{digits}f}"


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def join_names(names: list[str]) -> str:
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def laps_by_driver(dataset: SessionDataset) -> dict[str, list[LapRecord]]:
    grouped: dict[str, list[LapRecord]] = defaultdict(list)
    for lap in dataset.laps:
        grouped[lap.driver].append(lap)
    return {
        driver: sorted(laps, key=lambda lap: lap.lap_number)
        for driver, laps in grouped.items()
    }


def neutralisation(lap: LapRecord) -> str | None:
    """Return the strongest neutralisation recorded during a lap."""

    status = lap.track_status or ""
    return next((NEUTRALISED[code] for code in "5467" if code in status), None)


def clean_laps(laps: list[LapRecord]) -> list[LapRecord]:
    """Keep laps that show car pace.

    Removed: lap 1, in and out laps, SC, VSC and red-flag laps, deleted laps,
    laps the timing source marks as unreliable, and laps more than 5% slower
    than the median of their own stint.
    """

    candidates = [
        lap
        for lap in laps
        if lap.lap_time_seconds
        and lap.lap_number > 1
        and not lap.is_pit_in_lap
        and not lap.is_pit_out_lap
        and not lap.is_deleted
        and not lap.is_generated
        and lap.is_accurate is not False
        and neutralisation(lap) is None
    ]
    kept: list[LapRecord] = []
    for stint in split_stints(candidates):
        limit = median(lap.lap_time_seconds for lap in stint) * SLOW_LAP_FACTOR
        kept.extend(lap for lap in stint if lap.lap_time_seconds <= limit)
    return kept


def split_stints(laps: Iterable[LapRecord]) -> list[list[LapRecord]]:
    """Split laps at every tyre change.

    The source stint number is used when present. A compound change or a pit
    exit also starts a stint, because the source sometimes misses one.
    """

    stints: list[list[LapRecord]] = []
    for lap in sorted(laps, key=lambda item: item.lap_number):
        previous = stints[-1][-1] if stints else None
        if (
            previous is None
            or lap.stint != previous.stint
            or lap.compound != previous.compound
        ):
            stints.append([])
        stints[-1].append(lap)
    return stints


def tyre_age(lap: LapRecord, stint: list[LapRecord]) -> float:
    if lap.tyre_age is not None:
        return lap.tyre_age
    return float(lap.lap_number - stint[0].lap_number + 1)


def lap_length_km(dataset: SessionDataset) -> float | None:
    """Circuit length, taken as the median distance covered in a sampled lap."""

    ends: dict[tuple[str, int], float] = {}
    for sample in dataset.telemetry:
        key = (sample.driver, sample.lap_number)
        ends[key] = max(ends.get(key, 0.0), sample.distance_m)
    lengths = [value / 1000 for value in ends.values() if 3000 < value < 8000]
    return median(lengths) if len(lengths) >= 3 else None


def fuel_seconds_per_lap(dataset: SessionDataset, total_laps: int) -> float:
    """Lap time gained each lap from burning fuel.

    Assumes the car burns a full race load over 305 km and that one kilogram
    costs 0.03 s per lap. Race loads are about 100 kg up to 2025 and 70 kg from
    2026.
    """

    race_fuel_kg = 70.0 if dataset.metadata.season >= 2026 else 100.0
    length = lap_length_km(dataset)
    if length is None:
        # A sprint is a third of a race, so its lap count alone would overstate
        # the fuel used on each lap.
        distance = 100.0 if "sprint" in dataset.metadata.session.lower() else RACE_DISTANCE_KM
        length = distance / max(total_laps, 1)
    return race_fuel_kg * length / RACE_DISTANCE_KM * FUEL_SECONDS_PER_KG


@dataclass(frozen=True)
class Pace:
    driver: str
    seconds: float
    laps: int
    spread: float

    @property
    def error(self) -> float:
        """Approximate standard error of the median."""

        return 1.253 * self.spread / sqrt(self.laps) if self.laps else 0.0


def measure_pace(driver: str, times: list[float]) -> Pace | None:
    if not times:
        return None
    return Pace(
        driver=driver,
        seconds=median(times),
        laps=len(times),
        spread=stdev(times) if len(times) > 1 else 0.0,
    )


def compare(
    faster: Pace,
    slower: Pace,
    *,
    minimum: int = MIN_PACE_LAPS,
    paired: list[float] | None = None,
) -> Strength:
    """Say whether a pace difference is larger than its own uncertainty.

    ``paired`` holds the time difference on each lap that both drivers ran. It is
    the better measure when most laps are shared, because tyre wear and track
    evolution then slow both drivers alike and cancel out.
    """

    shorter = min(faster.laps, slower.laps)
    if shorter < minimum:
        return "few laps"
    if paired and len(paired) >= max(minimum, 0.7 * shorter):
        error = 1.253 * stdev(paired) / sqrt(len(paired))
    else:
        error = sqrt(faster.error**2 + slower.error**2)
    return "clear" if slower.seconds - faster.seconds > 2 * error else "close"


def paired_differences(first: dict[int, float], second: dict[int, float]) -> list[float]:
    """Lap time of the second driver minus the first, on the laps both ran."""

    return [second[number] - first[number] for number in sorted(first.keys() & second.keys())]


def slope(points: list[tuple[float, float]]) -> float | None:
    """Theil-Sen slope: the median of all pairwise slopes, robust to one bad lap."""

    slopes = [
        (y2 - y1) / (x2 - x1)
        for index, (x1, y1) in enumerate(points)
        for x2, y2 in points[index + 1 :]
        if x2 != x1
    ]
    return median(slopes) if slopes else None


def traffic_laps(dataset: SessionDataset) -> set[tuple[str, int]]:
    """Laps that started within two seconds of another car crossing the line."""

    crossings = sorted(
        lap.lap_end_time_seconds
        for lap in dataset.laps
        if lap.lap_end_time_seconds is not None
    )
    result: set[tuple[str, int]] = set()
    for lap in dataset.laps:
        start = lap.lap_start_time_seconds
        if start is None or lap.lap_number == 1:
            continue
        index = bisect_left(crossings, start - 0.0005) - 1
        if index >= 0 and start - crossings[index] < TRAFFIC_GAP_SECONDS:
            result.add((lap.driver, lap.lap_number))
    return result


def best_lap(laps: list[LapRecord]) -> LapRecord | None:
    timed = [
        lap
        for lap in laps
        if lap.lap_time_seconds and not lap.is_deleted and not lap.is_generated
    ]
    return min(timed, key=lambda lap: lap.lap_time_seconds) if timed else None


def sectors(lap: LapRecord) -> tuple[float | None, float | None, float | None]:
    return (
        lap.sector_1_time_seconds,
        lap.sector_2_time_seconds,
        lap.sector_3_time_seconds,
    )


def ideal_lap(laps: list[LapRecord]) -> float | None:
    """Sum of a driver's best sectors, using valid timed laps only."""

    valid = [lap for lap in laps if lap.lap_time_seconds and not lap.is_deleted]
    best = [
        min((value for lap in valid if (value := sectors(lap)[index])), default=None)
        for index in range(3)
    ]
    return None if None in best else sum(best)


@dataclass(frozen=True)
class Trace:
    """One lap resampled every ten metres on a shared distance axis."""

    driver: str
    distance: list[float]
    speed: list[float]
    throttle: list[float]
    elapsed: list[float]
    x: list[float] | None
    y: list[float] | None
    # Where the sector 1 and sector 2 lines fall on the distance axis.
    sector_lines: list[float]
    brake: list[float] = field(default_factory=list)
    gear: list[float] = field(default_factory=list)


def lap_trace(
    dataset: SessionDataset, lap: LapRecord, reference: Trace | None = None
) -> Trace | None:
    """Rebuild a lap on a distance axis that starts and ends on the line.

    Distance comes from integrating speed, so two laps of the same circuit end
    a few metres apart. With a reference, the lap is stretched so that its
    start, sector lines and finish fall where they fall on the reference lap.
    The time between two laps is then exact at each of those points.
    """

    import numpy as np

    samples: list[TelemetrySample] = sorted(
        (
            sample
            for sample in dataset.telemetry
            if sample.driver == lap.driver
            and sample.lap_number == lap.lap_number
            and sample.speed_kph is not None
            and sample.session_time_seconds is not None
        ),
        key=lambda sample: sample.session_time_seconds,
    )
    if len(samples) < 100 or not lap.lap_time_seconds:
        return None
    lap_time = lap.lap_time_seconds
    clock = np.array([sample.session_time_seconds for sample in samples])
    start = lap.lap_start_time_seconds
    clock = clock - (clock[0] if start is None else start)
    speed = np.array([sample.speed_kph for sample in samples]) / 3.6
    # Samples start and stop up to 0.3 s away from the line, which is 25 m at
    # full speed. Integrate from line to line, not from sample to sample.
    inside = clock[(clock > 0) & (clock < lap_time)]
    times = np.concatenate([[0.0], inside, [lap_time]])
    speeds = np.interp(times, clock, speed)
    steps = np.diff(times) * (speeds[1:] + speeds[:-1]) / 2
    distance = np.concatenate([[0.0], np.cumsum(steps)])
    if distance[-1] <= 0:
        return None

    lines: list[float] = []
    if lap.sector_1_time_seconds and lap.sector_2_time_seconds:
        first = lap.sector_1_time_seconds
        lines = np.interp(
            [first, first + lap.sector_2_time_seconds], times, distance
        ).tolist()
    if reference is not None:
        measured, target = [0.0, distance[-1]], [0.0, reference.distance[-1]]
        if len(lines) == len(reference.sector_lines) == 2 and 0 < lines[0] < lines[1] < measured[1]:
            measured[1:1], target[1:1] = lines, reference.sector_lines
            lines = list(reference.sector_lines)
        distance = np.interp(distance, measured, target)
    length = float(distance[-1])
    grid = np.append(np.arange(0.0, length, 10.0), length)
    elapsed = np.interp(grid, distance, times)

    def resample(values: list[float | None]) -> list[float]:
        array = np.array([np.nan if value is None else value for value in values], float)
        valid = ~np.isnan(array)
        if valid.sum() < 2:
            return []
        return np.interp(elapsed, clock[valid], array[valid]).tolist()

    def nearest(values: list[float | None]) -> list[float]:
        """For on/off and whole values, which have nothing in between."""

        known = [index for index, value in enumerate(values) if value is not None]
        if len(known) < 2:
            return []
        at = clock[known]
        right = np.clip(np.searchsorted(at, elapsed), 1, len(known) - 1)
        left = right - 1
        picked = np.where(elapsed - at[left] <= at[right] - elapsed, left, right)
        return np.array([values[index] for index in known], float)[picked].tolist()

    x = resample([sample.x for sample in samples])
    y = resample([sample.y for sample in samples])
    return Trace(
        driver=lap.driver,
        distance=grid.tolist(),
        speed=resample([sample.speed_kph for sample in samples]),
        throttle=resample([sample.throttle_percent for sample in samples]),
        elapsed=elapsed.tolist(),
        x=x or None,
        y=y or None,
        sector_lines=lines,
        brake=nearest([sample.brake for sample in samples]),
        gear=nearest([sample.gear for sample in samples]),
    )


def rain_share(dataset: SessionDataset) -> float:
    known = [sample.rainfall for sample in dataset.weather if sample.rainfall is not None]
    return sum(known) / len(known) if known else 0.0


def weather_facts(dataset: SessionDataset) -> list[tuple[str, str]]:
    facts: list[tuple[str, str]] = []
    for label, attribute in (("Track", "track_temp_c"), ("Air", "air_temp_c")):
        values = [
            value
            for sample in dataset.weather
            if (value := getattr(sample, attribute)) is not None
        ]
        if values:
            low, high = min(values), max(values)
            text = f"{low:.0f} °C" if high - low < 1 else f"{low:.0f}–{high:.0f} °C"
            facts.append((label, text))
    if rain_share(dataset) > 0:
        facts.append(("Rain", f"{rain_share(dataset):.0%} of the session"))
    return facts
