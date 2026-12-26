# F1 Telemetry Charts

Choose a Formula 1 session and get a complete report with clear charts and
the numbers behind them. Then explore the session and add your own takeaways. It works for races, sprints, qualifying,
sprint qualifying and practice, with data from
[FastF1](https://github.com/theOehrly/Fast-F1).

## Install

Python 3.11 or newer is required.

```bash
python -m pip install -e .
```

On Windows, you can double-click `Launch F1 Telemetry Charts.cmd` instead. It
installs everything the first time and starts the application.

## Sign in to Formula 1

Formula 1 asks for an account to download most seasons, including the current one.
Sign in once:

```bash
f1tc login
```

FastF1 does the sign-in and keeps an access token on this computer. The 2021 and
2022 seasons work without an account.

## Get a report

In the application:

```bash
f1tc app
```

Choose the season, the Grand Prix and the session, then **Generate report**.

In **Explore**, pick drivers and drag across the chart to choose laps or metres.
The application gives the numbers, a first sentence and what could mislead you.
Write your takeaway and select **Add to report**: it goes at the top of the
report with its chart.

From the command line:

```bash
f1tc report 2024 Bahrain R
f1tc report 2024 Bahrain FP2 Q R --drivers VER LEC --theme light
```

Each session gets its own folder in `reports/`:

| File | Use |
| ---- | --- |
| `report.html` | The full report in one file, easy to read on a phone and to share |
| `report.md` | The same report as Markdown, with links to the charts |
| `charts/*.png` | Every chart |
| `data/*.csv` | Every table |
| `report.json` | A summary for scripts |

The first report of a session downloads its data, which takes a minute or two.
After that the data comes from the local cache, and `--offline` never uses the
network.

## What a report contains

| Session | Content |
| ------- | ------- |
| Race and sprint | Result, places gained, race pace corrected for fuel, safety cars, strategies, pit stops, tyre wear, undercuts |
| Qualifying | Pole and its margin, where the lap time came from, speed trace, track map, cut-offs, teammate gaps, ideal laps |
| Practice | Best laps, speed trace, long runs for each compound, run plan |

Your takeaways come first. Each one shows its basis in one line, such as the
number of clean laps. Differences that are too small to trust are marked as too close to call. Public
timing data does not show fuel loads or engine modes, so practice pace is always
an estimate.

## Make your own charts

The **Charts** page of the application has templates for lap times, telemetry,
stints and strategy, and a race playback on the track map. See
[Charts](docs/usage/charts.md).

## More

- [User manual](docs/usage/user-manual.md)
- [Chart packages from a configuration file](docs/usage/generation.md)
- [Configuration](docs/usage/configuration.md)
- [Data gateway](docs/usage/data-gateway.md)
- [LLM contract](docs/usage/llm-contract.md)

## Development

```bash
python -m unittest discover -s tests -p "test_*.py"
python scripts/benchmark_mvp.py
python scripts/validate_governance.py
python scripts/validate_specs.py
python scripts/validate_drift.py
pnpm --dir frontend install
pnpm --dir frontend test
pnpm --dir frontend build
```

The build output in `src/f1_telemetry_charts/ui/static` is committed, so users do
not need Node.js.

The project is specification-first. Requirements live only in
[`docs/specs/`](docs/SPEC_INDEX.md), and this README is derived from them. Agents
start with [`CLAUDE.md`](CLAUDE.md) and [`AGENTS.md`](AGENTS.md), and people with
[`CONTRIBUTING.md`](CONTRIBUTING.md).
