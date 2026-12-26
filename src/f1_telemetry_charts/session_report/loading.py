"""Load a full session for reporting."""

from __future__ import annotations

from pathlib import Path

from f1_telemetry_charts.data.gateways import FastF1SessionGateway, FixtureSessionGateway
from f1_telemetry_charts.data.models import SessionDataset, SessionQuery

DEFAULT_CACHE = Path(".cache/fastf1")
DEFAULT_REPORTS = Path("reports")


def load_session(
    season: int,
    event: str,
    session: str,
    *,
    cache_dir: Path | str = DEFAULT_CACHE,
    offline: bool = False,
) -> SessionDataset:
    """Load every driver, because pace and traffic only mean something in context."""

    query = SessionQuery(season=season, event=event, session=session, drivers=["*"])
    return FastF1SessionGateway(cache_dir, cache_only=offline).load_session(query)


def load_file(path: Path | str) -> SessionDataset:
    """Load a session saved as normalized JSON, whatever session it holds."""

    return FixtureSessionGateway(path).load_any()
