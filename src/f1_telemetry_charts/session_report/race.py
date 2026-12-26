"""Race and sprint report."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import median
from typing import Any

from f1_telemetry_charts.data.models import DriverMetadata, LapRecord, SessionDataset
from f1_telemetry_charts.session_report import draw, race_charts
from f1_telemetry_charts.session_report.metrics import (
    MIN_PACE_LAPS,
    MIN_STINT_LAPS,
    Pace,
    best_lap,
    clean_laps,
    compare,
    format_lap,
    fuel_seconds_per_lap,
    join_names,
    laps_by_driver,
    measure_pace,
    neutralisation,
    paired_differences,
    plural,
    rain_share,
    slope,
    split_stints,
    traffic_laps,
    tyre_age,
    weather_facts,
)
from f1_telemetry_charts.session_report.models import (
    Chart,
    Insight,
    Section,
    SessionReport,
    Table,
    View,
)
from f1_telemetry_charts.session_report.style import Style

MAX_LANE_SECONDS = 90.0
UNDERCUT_WINDOW_LAPS = 6
UNDERCUT_MAX_GAP = 5.0


@dataclass(frozen=True)
class Finisher:
    driver: str
    name: str
    team: str
    position: int
    grid: int | None
    status: str
    finished: bool
    gap: str
    laps: int

    @property
    def gained(self) -> int | None:
        return None if not self.grid else self.grid - self.position


@dataclass(frozen=True)
class PitStop:
    driver: str
    lap: int
    before: str | None
    after: str | None
    lane_seconds: float | None
    under: str | None
    position_before: int | None
    position_after: int | None


@dataclass(frozen=True)
class StintWear:
    driver: str
    compound: str
    laps: int
    first_lap: int
    slope: float


@dataclass(frozen=True)
class RacePace:
    overall: Pace
    clear_air: Pace | None
    traffic_share: float


class RaceData:
    """Everything the race report needs, computed once from the dataset."""

    def __init__(self, dataset: SessionDataset):
        self.dataset = dataset
        self.laps = laps_by_driver(dataset)
        self.total_laps = max((lap.lap_number for lap in dataset.laps), default=0)
        self.wet = rain_share(dataset) > 0.1 or any(
            lap.compound in {"INTERMEDIATE", "WET"} for lap in dataset.laps
        )
        self.fuel = fuel_seconds_per_lap(dataset, self.total_laps)
        self.finishers = _finishers(dataset, self.laps, self.total_laps)
        self.order = [item.driver for item in self.finishers]
        self.periods = _neutralised_periods(self.laps)
        self.clean = {driver: clean_laps(laps) for driver, laps in self.laps.items()}
        self.pace = self._pace()
        self.stops = [stop for driver in self.order for stop in self._stops(driver)]
        self.wear = [item for driver in self.order for item in self._wear(driver)]

    def finisher(self, driver: str) -> Finisher:
        return next(item for item in self.finishers if item.driver == driver)

    def corrected(self, lap: LapRecord) -> float:
        """Lap time as if every lap was run with the fuel of the last one."""

        return lap.lap_time_seconds - self.fuel * (self.total_laps - lap.lap_number)

    def paired(self, first: str, second: str) -> list[float]:
        return paired_differences(
            *(
                {lap.lap_number: self.corrected(lap) for lap in self.clean[driver]}
                for driver in (first, second)
            )
        )

    def _pace(self) -> list[RacePace]:
        traffic = traffic_laps(self.dataset)
        result: list[RacePace] = []
        for driver, laps in self.clean.items():
            overall = measure_pace(driver, [self.corrected(lap) for lap in laps])
            if overall is None or overall.laps < MIN_PACE_LAPS:
                continue
            clear = [
                self.corrected(lap)
                for lap in laps
                if (driver, lap.lap_number) not in traffic
            ]
            result.append(
                RacePace(
                    overall=overall,
                    clear_air=(
                        measure_pace(driver, clear)
                        if len(clear) >= MIN_PACE_LAPS
                        else None
                    ),
                    traffic_share=1 - len(clear) / len(laps),
                )
            )
        return sorted(result, key=lambda item: item.overall.seconds)

    def _stops(self, driver: str) -> list[PitStop]:
        laps = self.laps[driver]
        stops: list[PitStop] = []
        for lap, following in zip(laps, laps[1:], strict=False):
            if not (lap.is_pit_in_lap and following.is_pit_out_lap):
                continue
            entry, leave = lap.pit_in_time_seconds, following.pit_out_time_seconds
            lane = leave - entry if entry is not None and leave is not None else None
            under = neutralisation(lap) or neutralisation(following)
            if under == "Red flag" or (lane is not None and not 0 < lane <= MAX_LANE_SECONDS):
                lane = None
            earlier = next(
                (item for item in laps if item.lap_number == lap.lap_number - 1), None
            )
            later = next(
                (item for item in laps if item.lap_number == lap.lap_number + 2),
                following,
            )
            stops.append(
                PitStop(
                    driver=driver,
                    lap=lap.lap_number,
                    before=lap.compound,
                    after=following.compound,
                    lane_seconds=lane,
                    under=under,
                    position_before=earlier.position if earlier else None,
                    position_after=later.position,
                )
            )
        return stops

    def _wear(self, driver: str) -> list[StintWear]:
        result: list[StintWear] = []
        clean_numbers = {lap.lap_number for lap in self.clean[driver]}
        for stint in split_stints(self.laps[driver]):
            laps = [lap for lap in stint if lap.lap_number in clean_numbers]
            if len(laps) < MIN_STINT_LAPS or not laps[0].compound:
                continue
            rate = slope([(tyre_age(lap, stint), self.corrected(lap)) for lap in laps])
            if rate is not None:
                result.append(
                    StintWear(
                        driver, laps[0].compound, len(laps), stint[0].lap_number, rate
                    )
                )
        return result

    def undercuts(self) -> list[tuple[str, str, int, int]]:
        """Direct rivals who swapped places through their pit stops.

        Returns (gaining driver, losing driver, gaining lap, losing lap). Only
        green-flag stops between cars that ran within five seconds count.
        """

        swaps: list[tuple[str, str, int, int]] = []
        by_driver = {
            driver: {lap.lap_number: lap for lap in laps}
            for driver, laps in self.laps.items()
        }
        green = [stop for stop in self.stops if stop.under is None]
        for gain in green:
            for loss in green:
                apart = abs(gain.lap - loss.lap)
                if gain.driver == loss.driver or not 0 < apart <= UNDERCUT_WINDOW_LAPS:
                    continue
                first, last = min(gain.lap, loss.lap), max(gain.lap, loss.lap)
                before_gain = by_driver[gain.driver].get(first - 1)
                before_loss = by_driver[loss.driver].get(first - 1)
                after_gain = by_driver[gain.driver].get(last + 1)
                after_loss = by_driver[loss.driver].get(last + 1)
                if not (before_gain and before_loss and after_gain and after_loss):
                    continue
                positions = [
                    lap.position
                    for lap in (before_gain, before_loss, after_gain, after_loss)
                ]
                ends = (before_gain.lap_end_time_seconds, before_loss.lap_end_time_seconds)
                if None in positions or None in ends:
                    continue
                if not 0 < ends[0] - ends[1] <= UNDERCUT_MAX_GAP:
                    continue
                # Two stops by the same rival are one change of position.
                if any(swap[:2] == (gain.driver, loss.driver) and abs(swap[2] - gain.lap) <= UNDERCUT_WINDOW_LAPS for swap in swaps):
                    continue
                if positions[0] > positions[1] and positions[2] < positions[3]:
                    swaps.append((gain.driver, loss.driver, gain.lap, loss.lap))
        return swaps


def build(dataset: SessionDataset, style: Style, focus: list[str]) -> SessionReport:
    race = RaceData(dataset)
    shown = [driver for driver in focus if driver in race.laps] or race.order[:3]
    label = "Sprint" if "sprint" in dataset.metadata.session.lower() else "Race"
    winner = race.finishers[0]
    stops = Counter(stop.driver for stop in race.stops)
    facts = [
        ("Winner", winner.name),
        ("Laps", str(race.total_laps)),
        ("Finishers", f"{sum(item.finished for item in race.finishers)} of {len(race.finishers)}"),
        ("Pit stops", str(sum(stops.values()))),
        *weather_facts(dataset),
    ]
    sections = [
        Section(
            "result",
            "Result",
            charts=[
                *_position_charts(race, style),
                *race_charts.places_chart(race, style),
                *race_charts.trace_chart(race, style),
            ],
            tables=[_result_table(race, stops)],
        ),
        Section(
            "pace",
            "Race pace",
            charts=[
                *_pace_charts(race, style, shown),
                *race_charts.lap_map_chart(race, style),
                *race_charts.sector_chart(race, style),
                *race_charts.traffic_chart(race, style),
                *race_charts.speed_chart(race, style),
            ],
            tables=[*([_pace_table(race)] if race.pace else []), *_teammate_tables(race)],
        ),
        Section(
            "strategy",
            "Strategy and tyres",
            charts=[
                *_strategy_charts(race, style),
                *race_charts.stint_chart(race, style),
                *race_charts.stop_chart(race, style),
            ],
            tables=[*_stop_tables(race), *_wear_tables(race)],
        ),
    ]
    return SessionReport(
        title=f"{dataset.metadata.event} {dataset.metadata.season}",
        subtitle=label,
        kind="race",
        facts=facts,
        insights=_insights(race, label),
        sections=[section for section in sections if section.charts or section.tables],
        notes=_notes(race),
    )


# --- Data -------------------------------------------------------------------


def _finishers(
    dataset: SessionDataset, laps: dict[str, list[LapRecord]], total_laps: int
) -> list[Finisher]:
    known = {driver.abbreviation: driver for driver in dataset.drivers}
    drivers = [
        known.get(code, DriverMetadata(abbreviation=code))
        for code in dict.fromkeys([*known, *laps])
    ]

    def sort_key(driver: DriverMetadata) -> tuple[float, float, float]:
        run = laps.get(driver.abbreviation, [])
        last = run[-1] if run else None
        return (
            driver.classification_position or 99,
            -(last.lap_number if last else 0),
            last.position if last and last.position else 99,
        )

    finishers: list[Finisher] = []
    for index, driver in enumerate(sorted(drivers, key=sort_key), start=1):
        completed = len(laps.get(driver.abbreviation, []))
        status = driver.result_status or ""
        code = driver.classified_position or ""
        if code:
            finished = code.split(".")[0].isdigit()
        elif status:
            finished = status in {"Finished", "Lapped"} or status.startswith("+")
        else:
            finished = completed >= 0.9 * total_laps
        if not finished:
            gap = {"D": "DSQ", "W": "DNS", "N": "NC"}.get(code, "DNF")
        elif index == 1:
            gap = "–"
        elif driver.gap_to_winner_seconds is not None:
            gap = f"+{driver.gap_to_winner_seconds:.3f}"
        elif completed < total_laps:
            gap = f"+{plural(total_laps - completed, 'lap')}"
        else:
            gap = ""
        finishers.append(
            Finisher(
                driver=driver.abbreviation,
                name=driver.full_name or driver.abbreviation,
                team=driver.team_name or "",
                position=driver.classification_position or index,
                grid=driver.grid_position,
                status=status,
                finished=finished,
                gap=gap,
                laps=completed,
            )
        )
    return finishers


def _neutralised_periods(
    laps: dict[str, list[LapRecord]],
) -> list[tuple[str, int, int]]:
    """Find neutralised laps from the race leader's own laps."""

    leader: dict[int, LapRecord] = {
        lap.lap_number: lap for run in laps.values() for lap in run if lap.position == 1
    }
    periods: list[tuple[str, int, int]] = []
    for number in sorted(leader):
        label = neutralisation(leader[number])
        if label is None:
            continue
        if periods and periods[-1][0] == label and periods[-1][2] == number - 1:
            periods[-1] = (label, periods[-1][1], number)
        else:
            periods.append((label, number, number))
    return periods


# --- Takeaways --------------------------------------------------------------


def _insights(race: RaceData, label: str) -> list[Insight]:
    insights: list[Insight] = []
    winner = race.finishers[0]
    text = f"{winner.name} won"
    if winner.grid:
        text += f" from P{winner.grid}"
    second = race.finishers[1] if len(race.finishers) > 1 else None
    if second and second.finished and second.gap:
        text += f", {second.gap.lstrip('+')}{'' if 'lap' in second.gap else ' s'} ahead of {second.name}"
    if not race.dataset.drivers or not any(
        item.classification_position for item in race.dataset.drivers
    ):
        basis = "Order on track at the last recorded lap; official result not available"
    else:
        basis = "Official classification"
    top = race.order[:2]
    insights.append(
        Insight(text + ".", basis, view=View(kind="gap", drivers=top) if len(top) == 2 else None)
    )

    insights.extend(_pace_insight(race))

    movers = [item for item in race.finishers if item.finished and item.gained]
    if movers:
        best = max(movers, key=lambda item: item.gained)
        worst = min(movers, key=lambda item: item.gained)
        parts = []
        if best.gained > 1:
            parts.append(
                f"{best.driver} gained the most places: P{best.grid} to P{best.position} (+{best.gained})"
            )
        if worst.gained < -1:
            parts.append(
                f"{worst.driver} lost the most: P{worst.grid} to P{worst.position} ({worst.gained})"
            )
        if parts:
            insights.append(
                Insight(
                    "; ".join(parts) + ".",
                    "Grid against finish, classified cars",
                    view=View(kind="chart", chart="positions"),
                )
            )

    if race.periods:
        listed = [
            f"{name} on lap {start}" if start == end else f"{name} on laps {start}–{end}"
            for name, start, end in race.periods
        ]
        cheap = sorted(
            {stop.driver for stop in race.stops if stop.under in {"SC", "VSC"}},
            key=race.order.index,
        )
        text = f"The {label.lower()} was neutralised: {join_names(listed)}."
        if cheap:
            shown = join_names(cheap) if len(cheap) <= 6 else plural(len(cheap), "driver")
            text += f" {shown} pitted under SC or VSC, which costs less time."
        insights.append(
            Insight(
                text,
                "Track status during the leader's laps",
                view=View(kind="chart", chart="gap-to-leader"),
            )
        )

    insights.extend(_strategy_insight(race))
    insights.extend(_wear_insight(race))

    for gain, loss, first, second_lap in race.undercuts()[:4]:
        kind = "undercut" if first < second_lap else "overcut"
        insights.append(
            Insight(
                f"{gain} passed {loss} ({kind}, laps {first} and {second_lap}).",
                "Green-flag stops within 6 laps of each other, cars less than 5 s apart before",
                view=View(
                    kind="gap",
                    drivers=[gain, loss],
                    start=min(first, second_lap) - 1,
                    end=max(first, second_lap) + 1,
                ),
            )
        )
    return insights


def _pace_insight(race: RaceData) -> list[Insight]:
    if len(race.pace) < 2:
        return []
    # A car that stopped early only shows part of the race.
    full = [
        item
        for item in race.pace
        if item.overall.laps >= 0.4 * max(entry.overall.laps for entry in race.pace)
    ]
    if len(full) < 2:
        return []
    fastest, second = full[0].overall, full[1].overall
    winner = race.order[0]
    basis = f"Median of {fastest.laps} and {{}} clean laps, corrected for fuel"
    if fastest.driver == winner:
        strength = compare(
            fastest, second, paired=race.paired(fastest.driver, second.driver)
        )
        gap = second.seconds - fastest.seconds
        text = (
            f"{winner} also had the best race pace, {gap:.2f} s per lap quicker than {second.driver}."
            if strength == "clear"
            else f"{winner} and {second.driver} had the best race pace, only {gap:.2f} s per lap apart."
        )
        view = View(kind="pace", drivers=[fastest.driver, second.driver])
        return [Insight(text, basis.format(second.laps), strength, view)]
    reference = next(
        (item.overall for item in full if item.overall.driver == winner), None
    )
    if reference is None:
        return []
    strength = compare(fastest, reference, paired=race.paired(fastest.driver, winner))
    gap = reference.seconds - fastest.seconds
    place = race.finisher(fastest.driver)
    outcome = f"P{place.position}" if place.finished else place.gap
    text = f"{fastest.driver} had the best race pace, {gap:.2f} s per lap quicker than {winner}, but finished {outcome}."
    if strength != "clear":
        text = f"{fastest.driver} ({outcome}) matched the winner's race pace: {gap:.2f} s per lap quicker than {winner}."
    view = View(kind="pace", drivers=[fastest.driver, winner])
    return [Insight(text, basis.format(reference.laps), strength, view)]


def _strategy_insight(race: RaceData) -> list[Insight]:
    plans = {
        driver: tuple(
            draw.compound_letter(stint[0].compound)
            for stint in split_stints(race.laps.get(driver, []))
        )
        for driver in race.order
        if race.finisher(driver).finished and driver in race.laps
    }
    winner = race.order[0]
    if not plans or "?" in plans.get(winner, ()):
        return []
    count = Counter(plans.values())
    common, number = count.most_common(1)[0]
    text = f"{winner} won on {'-'.join(plans.get(winner, ())) or 'an unknown strategy'}."
    if number > 1:
        text += (
            f" It was also the most common strategy ({number} cars)."
            if common == plans.get(winner)
            else f" The most common strategy was {'-'.join(common)} ({number} cars)."
        )
    lanes = [stop.lane_seconds for stop in race.stops if stop.lane_seconds and not stop.under]
    basis = "Tyre stints of classified cars"
    if len(lanes) >= 3:
        text += f" A green-flag stop took {median(lanes):.1f} s in the pit lane."
        basis += f"; median of {len(lanes)} stops"
    return [Insight(text, basis, view=View(kind="chart", chart="strategy"))]


def _wear_insight(race: RaceData) -> list[Insight]:
    if race.wet:
        return []
    rates = _wear_by_compound(race)
    usable = {name: values for name, values in rates.items() if len(values) >= 3}
    if not usable:
        return []
    parts = [
        f"{name.lower()} {median(values):+.3f} s per lap"
        for name, values in sorted(usable.items(), key=lambda item: median(item[1]))
    ]
    return [
        Insight(
            f"Tyre wear: {join_names(parts)}.",
            "Median fuel-corrected slope over "
            + join_names([f"{len(values)} {name.lower()}" for name, values in usable.items()])
            + " stints",
            "clear" if all(len(values) >= 5 for values in usable.values()) else "few laps",
            View(kind="chart", chart="tyre-wear"),
        )
    ]


def _wear_by_compound(race: RaceData) -> dict[str, list[float]]:
    rates: dict[str, list[float]] = defaultdict(list)
    for item in race.wear:
        rates[item.compound].append(item.slope)
    return rates


# --- Tables -----------------------------------------------------------------


def _result_table(race: RaceData, stops: Counter[str]) -> Table:
    bests = {driver: best_lap(laps) for driver, laps in race.laps.items()}
    rows = []
    for item in race.finishers:
        best = bests.get(item.driver)
        rows.append(
            [
                item.position if item.finished else item.gap,
                item.driver,
                item.team,
                item.grid or ("PL" if item.grid == 0 else "–"),
                f"{item.gained:+d}" if item.gained and item.finished else "–",
                item.gap if item.finished else "–",
                format_lap(best.lap_time_seconds) if best else "–",
                stops.get(item.driver, 0),
            ]
        )
    return Table(
        "result",
        "Classification",
        ["Pos", "Driver", "Team", "Grid", "Gained", "Gap", "Best lap", "Stops"],
        rows,
    )


def _pace_table(race: RaceData) -> Table:
    best = race.pace[0].overall.seconds if race.pace else 0.0
    clear_best = min(
        (item.clear_air.seconds for item in race.pace if item.clear_air), default=0.0
    )
    return Table(
        "race-pace",
        "Race pace",
        ["Driver", "Pace gap", "Clear air gap", "In traffic", "Spread", "Clean laps"],
        [
            [
                item.overall.driver,
                f"+{item.overall.seconds - best:.3f}",
                f"+{item.clear_air.seconds - clear_best:.3f}" if item.clear_air else "–",
                f"{item.traffic_share:.0%}",
                f"{item.overall.spread:.2f}",
                item.overall.laps,
            ]
            for item in race.pace
        ],
        note="Seconds per lap. Clear air: laps started more than 2 s behind any car.",
    )


def _teammate_tables(race: RaceData) -> list[Table]:
    paces = {item.overall.driver: item.overall for item in race.pace}
    teams: dict[str, list[str]] = defaultdict(list)
    for item in race.finishers:
        if item.team and item.driver in paces:
            teams[item.team].append(item.driver)
    rows = []
    for team, drivers in teams.items():
        if len(drivers) != 2:
            continue
        faster, slower = sorted((paces[driver] for driver in drivers), key=lambda p: p.seconds)
        rows.append(
            [
                team,
                faster.driver,
                slower.driver,
                f"{slower.seconds - faster.seconds:.3f}",
                compare(faster, slower),
            ]
        )
    if not rows:
        return []
    return [
        Table(
            "teammates",
            "Teammates",
            ["Team", "Quicker", "Slower", "Gap per lap", "Reading"],
            sorted(rows, key=lambda row: -float(row[3])),
            note="“Close” means the gap is within lap-to-lap variation.",
        )
    ]


def _stop_tables(race: RaceData) -> list[Table]:
    if not race.stops:
        return []
    return [
        Table(
            "pit-stops",
            "Pit stops",
            ["Lap", "Driver", "Tyres", "Pit lane", "Status", "Position"],
            [
                [
                    stop.lap,
                    stop.driver,
                    f"{draw.compound_letter(stop.before)} → {draw.compound_letter(stop.after)}",
                    f"{stop.lane_seconds:.1f} s" if stop.lane_seconds else "–",
                    stop.under or "Green",
                    f"{stop.position_before or '–'} → {stop.position_after or '–'}",
                ]
                for stop in sorted(race.stops, key=lambda item: (item.lap, race.order.index(item.driver)))
            ],
            note="Pit lane is entry to exit. Position is one lap before the stop and two laps after.",
        )
    ]


def _wear_tables(race: RaceData) -> list[Table]:
    if not race.wear:
        return []
    return [
        Table(
            "tyre-wear",
            "Tyre wear by stint",
            ["Driver", "Tyre", "From lap", "Clean laps", "Wear per lap"],
            [
                [
                    item.driver,
                    item.compound.title(),
                    item.first_lap,
                    item.laps,
                    f"{item.slope:+.3f}",
                ]
                for item in race.wear
            ],
            note="Seconds lost per lap of tyre age, corrected for fuel.",
        )
    ]


def _notes(race: RaceData) -> list[str]:
    total = sum(1 for lap in race.dataset.laps if lap.lap_time_seconds)
    kept = sum(len(laps) for laps in race.clean.values())
    notes = [
        f"Clean laps: {kept} of {total} timed laps. Lap 1, in and out laps, SC, VSC and red-flag laps, deleted laps and laps more than 5% off the stint median are left out.",
        f"Fuel correction: {race.fuel:.3f} s per lap. This is an assumption (full race load over 305 km, 0.03 s per kg), not a measurement.",
        "Race pace includes the effect of tyre choice: a driver who ran softer or fresher tyres looks quicker.",
        "Pace gaps marked “close” are smaller than twice their standard error.",
    ]
    if race.wet:
        notes.append(
            "Rain or wet tyres were recorded. Race pace mixes track conditions, so tyre wear is not summarised."
        )
    return notes


# --- Charts -----------------------------------------------------------------


def _position_charts(race: RaceData, style: Style) -> list[Chart]:
    charts: list[Chart] = []
    if any(lap.position for lap in race.dataset.laps):
        charts.append(
            Chart(
                "positions",
                "Position by lap",
                "Lap 0 is the grid. Dashed lines are the second car of each team.",
                lambda figure, _: _draw_positions(figure, race, style),
                (11.0, 7.4),
            )
        )
    if any(lap.lap_end_time_seconds for lap in race.dataset.laps):
        charts.append(
            Chart(
                "gap-to-leader",
                "Gap to the leader",
                "Top ten finishers, measured each time they cross the line.",
                lambda figure, _: _draw_gaps(figure, race, style),
            )
        )
    return charts


def _draw_positions(figure: Any, race: RaceData, style: Style) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style, grid="none")
    draw.shade_periods(axes, race.periods, style)
    starts, ends = [], []
    for item in race.finishers:
        points = [(0, item.grid)] if item.grid else []
        points += [
            (lap.lap_number, lap.position)
            for lap in race.laps.get(item.driver, [])
            if lap.position
        ]
        if not points:
            continue
        color = style.color(item.driver)
        axes.plot(
            *zip(*points, strict=True), color=color, linestyle=style.dash(item.driver), linewidth=2
        )
        starts.append((points[0][1], item.driver, color))
        if points[-1][0] >= race.total_laps - 3 and item.finished:
            ends.append((points[-1][1], item.driver, color))
        else:
            axes.plot(*points[-1], marker="X", color=color, markersize=9, markeredgecolor=style.theme.surface)
            axes.annotate(
                item.driver, points[-1], xytext=(8, 0), textcoords="offset points",
                color=style.theme.muted, fontsize=9, va="center",
            )
    field = len(race.finishers)
    draw.end_labels(axes, starts, x=0, gap=0.9, align="right", ink=style.theme.ink)
    draw.end_labels(axes, ends, x=race.total_laps, gap=0.9, ink=style.theme.ink)
    axes.set_ylim(field + 0.6, 0.4)
    axes.set_yticks([])
    axes.set_xlim(0, race.total_laps)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel("Lap")


def _draw_gaps(figure: Any, race: RaceData, style: Style) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style)
    draw.shade_periods(axes, race.periods, style)
    leader: dict[int, float] = {}
    for lap in race.dataset.laps:
        if lap.lap_end_time_seconds is not None:
            current = leader.get(lap.lap_number)
            if current is None or lap.lap_end_time_seconds < current:
                leader[lap.lap_number] = lap.lap_end_time_seconds
    ends, largest = [], 0.0
    for driver in race.order[:10]:
        points = [
            (lap.lap_number, lap.lap_end_time_seconds - leader[lap.lap_number])
            for lap in race.laps.get(driver, [])
            if lap.lap_end_time_seconds is not None
        ]
        if not points:
            continue
        axes.plot(
            *zip(*points, strict=True),
            color=style.color(driver),
            linestyle=style.dash(driver),
            linewidth=2,
        )
        ends.append((points[-1][1], driver, style.color(driver)))
        largest = max(largest, points[-1][1])
    # Early stops can put a car a full pit stop back; keep the scale readable.
    limit = max(30.0, min(largest * 1.15, 110.0))
    draw.end_labels(
        axes,
        [item for item in ends if item[0] <= limit],
        x=race.total_laps,
        gap=limit / 22,
        ink=style.theme.ink,
    )
    axes.set_ylim(limit, -limit * 0.02)
    axes.set_xlim(1, race.total_laps)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel("Lap")
    axes.set_ylabel("Seconds behind the leader")


def _pace_charts(race: RaceData, style: Style, shown: list[str]) -> list[Chart]:
    if not race.pace:
        return []
    return [
        Chart(
            "race-pace",
            "Race pace by driver",
            "Clean laps corrected for fuel. The box holds the middle half of the laps, the line is the median.",
            lambda figure, _: _draw_pace(figure, race, style),
            (11.0, 6.8),
        ),
        Chart(
            "lap-times",
            f"Lap times: {join_names(shown)}",
            "Clean laps as driven, without fuel correction. Lines break at pit stops and neutralised laps.",
            lambda figure, _: _draw_lap_times(figure, race, style, shown),
        ),
    ]


def _draw_pace(figure: Any, race: RaceData, style: Style) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style, grid="x")
    best = race.pace[0].overall.seconds
    for row, item in enumerate(race.pace):
        driver = item.overall.driver
        color = style.color(driver)
        gaps = [race.corrected(lap) - best for lap in race.clean[driver]]
        axes.boxplot(
            [gaps],
            positions=[row],
            orientation="horizontal",
            widths=0.62,
            showfliers=False,
            patch_artist=True,
            boxprops={"facecolor": color, "alpha": 0.55, "linewidth": 0},
            medianprops={"color": style.theme.ink, "linewidth": 2.2},
            whiskerprops={"color": color, "linewidth": 1.5},
            capprops={"linewidth": 0},
        )
    axes.set_yticks(
        range(len(race.pace)),
        [f"{item.overall.driver}  +{item.overall.seconds - best:.2f}" for item in race.pace],
    )
    axes.tick_params(axis="y", labelcolor=style.theme.ink)
    axes.set_ylim(len(race.pace) - 0.4, -0.6)
    axes.set_xlabel("Seconds per lap behind the best median")


def _draw_lap_times(
    figure: Any, race: RaceData, style: Style, shown: list[str]
) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style)
    draw.shade_periods(axes, race.periods, style)
    values: list[float] = []
    for index, driver in enumerate(shown):
        numbers = {lap.lap_number: lap.lap_time_seconds for lap in race.clean[driver]}
        if not numbers:
            continue
        values.extend(numbers.values())
        last = max(numbers)
        line = [numbers.get(number, float("nan")) for number in range(1, last + 1)]
        axes.plot(
            range(1, last + 1),
            line,
            color=style.color(driver),
            linestyle=style.dash(driver),
            linewidth=2,
            marker="os^Dv"[index % 5],
            markersize=5,
            label=driver,
        )
    if values:
        low, high = min(values), max(values)
        axes.set_ylim(low - 0.05 * (high - low + 1), high + 0.05 * (high - low + 1))
        axes.legend(
            loc="upper right", ncols=5, frameon=False, labelcolor=style.theme.ink
        )
    draw.lap_axis(axes.yaxis)
    axes.set_xlim(1, race.total_laps)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel("Lap")


def _strategy_charts(race: RaceData, style: Style) -> list[Chart]:
    charts: list[Chart] = []
    if any(draw.compound_letter(lap.compound) != "?" for lap in race.dataset.laps):
        charts.append(
            Chart(
                "strategy",
                "Tyre strategy",
                "Finishing order. Letter is the compound, number is the laps run.",
                lambda figure, _: _draw_strategy(figure, race, style),
                (11.0, 7.0),
            )
        )
    curves = {} if race.wet else _wear_curves(race)
    if curves:
        charts.append(
            Chart(
                "tyre-wear",
                "Tyre wear by compound",
                "Median loss against the start of the stint, corrected for fuel. The band holds the middle half of the stints; at least three stints per point.",
                lambda figure, _: _draw_wear(figure, curves, style),
                (11.0, 5.4),
            )
        )
    return charts


def _draw_strategy(figure: Any, race: RaceData, style: Style) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style, grid="none")
    draw.shade_periods(axes, race.periods, style)
    rows = []
    for driver in race.order:
        if driver not in race.laps:
            continue
        rows.append(
            (
                driver,
                [
                    (
                        stint[0].lap_number - 0.5,
                        stint[-1].lap_number - stint[0].lap_number + 1,
                        stint[0].compound,
                    )
                    for stint in split_stints(race.laps[driver])
                ],
            )
        )
    draw.stint_bars(axes, rows, style)
    axes.set_xlim(0.5, race.total_laps + 0.5)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel("Lap")


def _wear_curves(race: RaceData) -> dict[str, list[tuple[float, float, float, float]]]:
    """Per compound: (tyre age, median, lower quartile, upper quartile)."""

    from numpy import percentile

    losses: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    for driver, laps in race.laps.items():
        clean = {lap.lap_number for lap in race.clean[driver]}
        for stint in split_stints(laps):
            run = [lap for lap in stint if lap.lap_number in clean and lap.compound]
            if len(run) < MIN_STINT_LAPS:
                continue
            start = median(race.corrected(lap) for lap in run[:3])
            for lap in run:
                age = lap.lap_number - stint[0].lap_number + 1
                losses[lap.compound][age].append(race.corrected(lap) - start)
    curves = {}
    for compound, ages in losses.items():
        points = [
            (age, median(values), *map(float, percentile(values, [25, 75])))
            for age, values in sorted(ages.items())
            if len(values) >= 3
        ]
        if len(points) >= 4:
            curves[compound] = points
    return curves


def _draw_wear(
    figure: Any,
    curves: dict[str, list[tuple[float, float, float, float]]],
    style: Style,
) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style)
    axes.axhline(0, color=style.theme.faint, linewidth=1)
    for compound, points in curves.items():
        ages, middle, low, high = zip(*points, strict=True)
        color = draw.compound_color(compound)
        if style.theme.name == "light" and compound == "HARD":
            color = "#7B828E"
        axes.fill_between(ages, low, high, color=color, alpha=0.14, linewidth=0)
        axes.plot(ages, middle, color=color, linewidth=2.4)
        axes.annotate(
            compound.title(),
            (ages[-1], middle[-1]),
            xytext=(7, 0),
            textcoords="offset points",
            va="center",
            color=style.theme.ink,
            fontsize=11,
        )
    axes.margins(x=0.08)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel("Laps into the stint")
    axes.set_ylabel("Seconds lost per lap")
