"""Generate committed Workbench template previews with the production renderer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from f1_telemetry_charts.charts.renderers import MatplotlibRenderer
from f1_telemetry_charts.config.models import ChartRecipeConfig, ThemeConfig
from f1_telemetry_charts.data.models import SessionDataset
from f1_telemetry_charts.recipes.registry import default_recipe_registry


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def _dataset(path: Path) -> SessionDataset:
    return SessionDataset.model_validate(json.loads(path.read_text(encoding="utf-8")))


def _selected(drivers: list[str], *, extra: dict | None = None, analysis: dict | None = None) -> dict:
    return {
        "selection": {
            "driver_selection_mode": "selected",
            "drivers": drivers,
            **(extra or {}),
        },
        "analysis": analysis or {},
    }


def _race_parameters(dataset: SessionDataset) -> dict[str, dict]:
    drivers = [driver.abbreviation for driver in dataset.drivers]
    if len(drivers) < 3:
        raise ValueError("Race preview data must include at least three drivers")
    focal, rival = drivers[:2]
    focal_stints = sorted(
        {
            f"{lap.driver}:{lap.stint}"
            for lap in dataset.laps
            if lap.driver == focal and lap.stint is not None
        }
    )[:2]
    pit_lap = next(
        (
            lap.lap_number
            for lap in dataset.laps
            if lap.driver == focal and lap.is_pit_in_lap
        ),
        None,
    )
    if len(focal_stints) < 2 or pit_lap is None:
        raise ValueError("Race preview data must include two focal-driver stints and a pit stop")
    field = _selected(drivers[:3])
    return {
        "telemetry_trace": field,
        "lap_time_delta": field,
        "tyre_strategy": field,
        "compound_comparison": field,
        "position_progression": field,
        "stint_pace": _selected([focal], extra={"stints": focal_stints}),
        "pace_evolution": _selected([focal], extra={"stints": focal_stints}),
        "driver_battle": _selected([focal, rival]),
        "race_time_delta_evolution": _selected(
            [focal, rival],
            extra={"focal_driver": rival},
            analysis={
                "delta_mode": "derived_cumulative_pace_delta",
                "reference_driver": focal,
            },
        ),
        "pit_cycle_comparison": _selected(
            [focal, rival],
            extra={"focal_driver": focal, "rival_driver": rival},
            analysis={"pit_stop_lap": pit_lap, "post_stop_window": 3},
        ),
    }


def generate_previews(
    *,
    race_dataset: Path,
    qualifying_dataset: Path,
    practice_dataset: Path,
    output_dir: Path,
) -> None:
    datasets = {
        "race": _dataset(race_dataset),
        "qualifying": _dataset(qualifying_dataset),
        "practice": _dataset(practice_dataset),
    }
    race_parameters = _race_parameters(datasets["race"])
    registry = default_recipe_registry()
    output_dir.mkdir(parents=True, exist_ok=True)
    theme = ThemeConfig(figure_width=12, figure_height=6.75, dpi=100)

    with TemporaryDirectory() as temporary_directory:
        temporary = Path(temporary_directory)
        for metadata in registry.list_metadata():
            if metadata.recipe_id.startswith("qualifying_"):
                dataset = datasets["qualifying"]
                parameters = {}
            elif metadata.recipe_id.startswith("practice_"):
                dataset = datasets["practice"]
                parameters = {}
            else:
                dataset = datasets["race"]
                parameters = race_parameters[metadata.recipe_id]
            spec = registry.create(metadata.recipe_id).build_spec(
                dataset,
                ChartRecipeConfig(
                    recipe_id=metadata.recipe_id,
                    parameters=parameters,
                ),
            )
            artifact = MatplotlibRenderer().render(
                spec,
                theme=theme,
                output_dir=temporary,
                artifact_id=metadata.recipe_id,
            )
            destination = output_dir / f"{metadata.recipe_id}.webp"
            with Image.open(artifact.image_path) as image:
                image.convert("RGB").save(
                    destination,
                    format="WEBP",
                    quality=82,
                    method=6,
                )
            print(destination.relative_to(REPOSITORY_ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--race-dataset",
        type=Path,
        default=REPOSITORY_ROOT / "analyses/race-analysis/sessions/session-6129e831b8/dataset.json",
    )
    parser.add_argument(
        "--qualifying-dataset",
        type=Path,
        default=REPOSITORY_ROOT / ".cache/spec011-acceptance/dry/sessions/session-9401aee2e3/dataset.json",
    )
    parser.add_argument(
        "--practice-dataset",
        type=Path,
        default=REPOSITORY_ROOT / ".cache/spec012-acceptance/dry/sessions/session-9127467017/dataset.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPOSITORY_ROOT / "frontend/public/template-previews",
    )
    arguments = parser.parse_args()
    generate_previews(
        race_dataset=arguments.race_dataset,
        qualifying_dataset=arguments.qualifying_dataset,
        practice_dataset=arguments.practice_dataset,
        output_dir=arguments.output_dir,
    )


if __name__ == "__main__":
    main()
