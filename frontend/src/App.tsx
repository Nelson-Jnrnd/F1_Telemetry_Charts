import { useCallback, useState } from "react";
import * as api from "./api";
import { AppShell, type SidebarRenderer } from "./components/AppShell";
import { ChartLightbox } from "./components/ChartLightbox";
import { DetailPanel } from "./components/DetailPanel";
import { ToastRegion, type AppToast } from "./components/ui/Toast";
import { AnalysisWorkbenchPage } from "./pages/AnalysisWorkbenchPage";
import { PluginsPage } from "./pages/PluginsPage";
import { ReportsPage } from "./pages/ReportsPage";
import type { Artifact, Page, PluginStatus, SelectedDetail } from "./types";

export function App() {
  const [page, setPage] = useState<Page>("reports");
  const [selected, setSelected] = useState<SelectedDetail | null>(null);
  const [overlay, setOverlay] = useState<{ artifact: Artifact; assetBase: string } | null>(null);
  const [plugins, setPlugins] = useState<PluginStatus[]>([]);
  const [toasts, setToasts] = useState<AppToast[]>([]);
  const [workbenchSidebar, setWorkbenchSidebar] = useState<SidebarRenderer | null>(null);

  function notify(title: string, description?: string, tone: AppToast["tone"] = "info") {
    setToasts((current) => [...current, { id: Date.now() + Math.random(), title, description, tone }]);
  }

  const registerWorkbenchSidebar = useCallback((renderer: SidebarRenderer | null) => {
    setWorkbenchSidebar(() => renderer);
  }, []);

  async function validatePlugins(enabled: boolean, localPaths: string[], entryPointsEnabled: boolean) {
    try {
      const payload = await api.validatePlugins(enabled, localPaths, entryPointsEnabled);
      setPlugins(payload);
      notify("Plugins validated", `${payload.length} plugin result(s).`, payload.some((plugin) => plugin.status === "invalid") ? "warning" : "success");
    } catch (error) {
      notify("Plugin validation failed", error instanceof Error ? error.message : String(error), "error");
    }
  }

  return (
    <>
      <AppShell
        page={page}
        setPage={setPage}
        sidebarContent={page === "workbench" ? workbenchSidebar : null}
        detail={page === "plugins" ? <DetailPanel selected={selected} /> : undefined}
      >
        {page === "reports" && <ReportsPage />}
        {page === "workbench" && (
          <AnalysisWorkbenchPage
            notify={notify}
            openArtifact={(artifact, assetBase) => setOverlay({ artifact, assetBase })}
            setSidebarContent={registerWorkbenchSidebar}
          />
        )}
        {page === "plugins" && <PluginsPage plugins={plugins} validatePlugins={validatePlugins} setSelected={setSelected} />}
      </AppShell>
      <ChartLightbox artifact={overlay?.artifact ?? null} assetBase={overlay?.assetBase ?? ""} onOpenChange={(open) => !open && setOverlay(null)} />
      <ToastRegion toasts={toasts} dismiss={(id) => setToasts((current) => current.filter((toast) => toast.id !== id))} />
    </>
  );
}
