# User Manual

This page is derived documentation. Authoritative requirements live in
[`docs/specs/`](../SPEC_INDEX.md), mainly SPEC-022 for reports and SPEC-004 to
SPEC-008 for custom charts.

## Start the application

```bash
f1tc app
```

The application opens at `http://127.0.0.1:8000`. Use `--port` to change the port,
`--reports` to change the reports folder and `--no-browser` to start it without
opening a page. It listens only on this computer unless you change `--host`.

## Sign in to Formula 1

Formula 1 asks for an account to download most seasons, including the current one.
Sign in once:

```bash
f1tc login
```

FastF1 does the sign-in and keeps an access token on this computer. The 2021 and
2022 seasons work without an account.

With the Windows launcher, open a terminal in the project folder and run
`.venv\Scripts\f1tc login`.

## Reports

1. Choose the season, the Grand Prix and the session.
2. Optionally enter driver codes, such as `VER NOR`, to choose who appears in the
   detailed comparisons. The top finishers are used otherwise.
3. Select **Generate report**.

The form then folds away; **New report** opens it again. The session opens in
**Explore**. The **Report** tab shows the page. **Open** shows it in its own tab and
**Download** gives a ZIP file with the page, the charts and the tables. Earlier
reports stay listed. Generating the same session again replaces its report.

The same reports are available from the command line:

```bash
f1tc report 2024 Bahrain            # the race
f1tc report 2024 Bahrain FP2 Q R    # several sessions
f1tc report 2024 Bahrain Q --drivers VER LEC --theme light --open
```

### Explore a session

1. Choose a view: **Pace**, **Gap**, **Long runs**, **Best laps** or a chart of the
   report. Each session shows the views it has data for.
2. Choose the drivers.
3. Drag across the chart, or type the limits, to choose the laps or metres.
4. Check the table and the warnings, such as different tyres or a pit stop.
5. Change the suggested sentence as you like and select **Add to report**.

**Worth a look** lists automatic observations. Select one to open its view. They
are not part of the report. Your takeaways can be edited, reordered and deleted,
and they stay when you generate the report again.

### Add an image or a video

A takeaway can hold one image or one video. It goes inside the report file.

1. Select **My file** and choose a JPEG, PNG or WebP image, or an MP4, MOV or WebM
   video.
2. Cut a video to 30 seconds or less. In **Best laps**, **From the start line** does it
   for you: pause when the car crosses the start line, select **Now**, choose the
   driver and select **Cut video**. The cut follows the metres of your range.
3. Say where the file comes from. The report shows it under the media.

**Search networks** shows posts from Bluesky and Mastodon around the session, and
links that open a search on Reddit, X, Instagram, TikTok and YouTube. The application
does not download from them. **Use this post** fills in the source; save the file
yourself, then add it with **My file**. Official footage stays protected, even when
someone reposts it.

Set `F1TC_MASTODON_SERVER` to search another Mastodon server.

### Read a report

- **Takeaways** come first, when you added some. The small line under each chart is
  its basis.
- **Too close to call** means the difference is smaller than its uncertainty.
  **Few laps** means there is not enough data to be sure.
- **Method** at the end lists what was left out and what was assumed.

Race pace uses clean laps only: no first lap, no in or out laps, no safety car, no
deleted laps and no very slow laps. It is corrected for the fuel burned during
the race.

### Charts in a report

A chart is left out when the session has no data for it.

| Session | Charts |
| --- | --- |
| Race, sprint | Positions; gap to the leader; grid, lap 1 and finish; race against the winner's average; race pace; lap times; every lap against the field; pace by sector; traffic; top speed; tyre strategy; tyre wear; pace of each stint; time in the pit lane |
| Qualifying | Gap to the fastest lap; every quick lap; fastest laps; pedals and gears; who is faster where; sectors; time left on track; straights against corners; teammates |
| Practice | Gap to the fastest lap; fastest laps; pedals and gears; who is faster where; sectors; time left on track; straights against corners; every quick lap; long runs by tyre; run plans |

## Charts

The **Charts** page is for custom charts.

1. **Add Session** chooses a session.
2. **Add Chart** chooses a template and its settings.
3. **Generate** draws the chart.

Your charts are saved in `analyses/default`. **New** and **Open** work with other
folders. **Race Playback** replays a loaded race on the track map.

## Extensions

The **Extensions** page checks extra chart templates from a local folder or an
installed package. Extensions run as normal Python code, so only use ones that
you trust.

## Troubleshooting

- **The calendar could not be loaded.** Check the connection. You can still type
  the event and the session.
- **The timing source has no laps for this session yet.** Data usually appears
  30 to 120 minutes after a session ends.
- **FastF1 got no lap data.** Run `f1tc login`, then try again. If you are signed
  in, wait until the session data is published.
- **FastF1 could not load the session.** Check the event name and the connection.
  With `--offline`, the session must have been loaded before.
