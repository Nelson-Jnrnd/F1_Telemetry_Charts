"""Colours and figure defaults for report charts."""

from __future__ import annotations

from dataclasses import dataclass, field

from f1_telemetry_charts.data.models import SessionDataset

COMPOUNDS = {
    "SOFT": "#E8484F",
    "MEDIUM": "#F2C230",
    "HARD": "#E9E9EC",
    "INTERMEDIATE": "#43B02A",
    "WET": "#2E86DE",
}
UNKNOWN_COMPOUND = "#8A8F98"


@dataclass(frozen=True)
class Theme:
    name: str
    surface: str
    panel: str
    ink: str
    muted: str
    grid: str
    faint: str
    accent: str


DARK = Theme(
    name="dark",
    surface="#14161B",
    panel="#1C1F26",
    ink="#F1F2F4",
    muted="#A3A9B4",
    grid="#2B2F38",
    faint="#5A606C",
    accent="#5AA9FF",
)
LIGHT = Theme(
    name="light",
    surface="#FFFFFF",
    panel="#F5F6F8",
    ink="#16181D",
    muted="#5C636F",
    grid="#E3E6EA",
    faint="#A9AFB9",
    accent="#1F6FD1",
)
THEMES = {"dark": DARK, "light": LIGHT}


@dataclass(frozen=True)
class Style:
    theme: Theme
    colors: dict[str, str] = field(default_factory=dict)
    second_drivers: frozenset[str] = frozenset()

    def color(self, driver: str) -> str:
        return self.colors.get(driver, self.theme.muted)

    def dash(self, driver: str) -> str | tuple[int, tuple[float, float]]:
        """Team colour names the team, so the dash names the second driver."""

        return (0, (4, 1.6)) if driver in self.second_drivers else "-"


def build_style(dataset: SessionDataset, theme: Theme) -> Style:
    colors: dict[str, str] = {}
    teams: set[str] = set()
    second: set[str] = set()
    for driver in sorted(
        dataset.drivers, key=lambda item: item.classification_position or 99
    ):
        team = driver.team_name
        if team and team in teams:
            second.add(driver.abbreviation)
        elif team:
            teams.add(team)
        raw = (driver.team_color or "").lstrip("#")
        if len(raw) != 6:
            source = dataset.style.driver_colors.get(driver.abbreviation)
            raw = source.color.lstrip("#") if source else ""
        try:
            int(raw, 16)
        except ValueError:
            continue
        if len(raw) == 6:
            colors[driver.abbreviation] = readable(f"#{raw}", theme.surface)
    return Style(theme=theme, colors=colors, second_drivers=frozenset(second))


def readable(color: str, surface: str, minimum: float = 3.0) -> str:
    """Move a team colour towards white or black until it stands out."""

    target = 255 if _luminance(surface) < 0.5 else 0
    channels = _channels(color)
    for _ in range(20):
        current = "#" + "".join(f"{round(value):02X}" for value in channels)
        if contrast(current, surface) >= minimum:
            return current
        channels = [value + (target - value) * 0.12 for value in channels]
    return current


def contrast(first: str, second: str) -> float:
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def text_on(color: str) -> str:
    return "#101216" if _luminance(color) > 0.3 else "#FFFFFF"


def _channels(color: str) -> list[float]:
    raw = color.lstrip("#")
    return [float(int(raw[index : index + 2], 16)) for index in (0, 2, 4)]


def _luminance(color: str) -> float:
    linear = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in (channel / 255 for channel in _channels(color))
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
