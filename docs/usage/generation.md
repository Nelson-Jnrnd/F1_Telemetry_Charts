# Chart Packages From A Configuration File

This page is derived documentation. Authoritative requirements live in
`docs/specs/implemented/SPEC-001-f1-analysis-framework.md`. For complete session
reports, use `f1tc report`, described in the [user manual](user-manual.md).

```bash
f1tc generate configs/bahrain-race.toml --json
```

The command loads the configured session, runs each chart template on its own,
and writes the charts and a manifest to the output folder. A template that fails
does not stop the others. The example configuration uses the small offline
fixture, so it needs no network.

The manifest contains:

- the run ID, status and framework version
- the configuration hash and session identity
- the requested templates, and whether each one was produced
- the charts, with paths relative to the package
- warnings and errors
