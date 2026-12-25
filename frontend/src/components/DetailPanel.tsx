import type { SelectedDetail } from "../types";
import { compactPath } from "../lib/utils";
import { Panel } from "./ui/Panel";
import { StatusBadge } from "./ui/StatusBadge";

function Field({ label, value }: { label: string; value: unknown }) {
  const rendered = Array.isArray(value) ? value.join(", ") : value === null || value === undefined || value === "" ? "None" : String(value);
  return (
    <>
      <dt className="text-xs font-semibold uppercase tracking-normal text-muted">{label}</dt>
      <dd className="mb-3 break-words text-sm text-ink">{rendered}</dd>
    </>
  );
}

export function DetailPanel({ selected }: { selected: SelectedDetail | null }) {
  if (!selected) {
    return (
      <Panel title="Detail">
        <div className="flex min-h-44 items-center justify-center rounded-md border border-dashed border-line bg-slate-50 text-center text-sm text-muted">
          No selection
        </div>
      </Panel>
    );
  }

  if (selected.kind === "plugin") {
    const plugin = selected.value;
    return (
      <Panel title="Extension Detail" actions={<StatusBadge value={plugin.status} />}>
        <dl>
          <Field label="Extension ID" value={plugin.plugin_id} />
          <Field label="Name" value={plugin.display_name} />
          <Field label="Version" value={plugin.version} />
          <Field label="Provider" value={plugin.provider} />
          <Field label="Source" value={`${plugin.source_type}: ${compactPath(plugin.source_location)}`} />
          <Field label="Templates" value={plugin.recipes.map((recipe) => recipe.recipe_id)} />
          <Field label="Errors" value={plugin.errors} />
          <Field label="Warnings" value={plugin.warnings} />
        </dl>
      </Panel>
    );
  }

  const recipe = selected.value;
  return (
    <Panel title="Chart Template Detail">
      <dl>
        <Field label="Template ID" value={recipe.recipe_id} />
        <Field label="Name" value={recipe.display_name} />
        <Field label="Extension" value={recipe.plugin_id ?? recipe.source ?? "core"} />
        <Field label="Required Data" value={recipe.required_dataset_fields ?? []} />
        <Field label="Outputs" value={recipe.output_artifact_types ?? []} />
        <Field label="Factory" value={recipe.factory ?? "core"} />
      </dl>
    </Panel>
  );
}
