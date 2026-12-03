import React from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { LayoutShell } from "./components/LayoutShell";
import { OverviewPage } from "./features/overview/OverviewPage";
import { ReconstructionLabPage } from "./features/reconstruction/ReconstructionLabPage";
import { ProfileRegistryPage } from "./features/profiles/ProfileRegistryPage";
import { SourceLibraryPage } from "./features/sources/SourceLibraryPage";
import { EventExplorerPage } from "./features/events/EventExplorerPage";
import { DiscrepancyLabPage } from "./features/discrepancy/DiscrepancyLabPage";
import { UncertaintyLabPage } from "./features/uncertainty/UncertaintyLabPage";
import { VerificationCenterPage } from "./features/verification/VerificationCenterPage";
import { BenchmarkStudioPage } from "./features/benchmark/BenchmarkStudioPage";
import { RunArchivePage } from "./features/runs/RunArchivePage";
import { ExportsPage } from "./features/exports/ExportsPage";
import { SettingsPage } from "./features/settings/SettingsPage";

const queryClient = new QueryClient();

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <BrowserRouter>
      <LayoutShell>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/reconstruction" element={<ReconstructionLabPage />} />
          <Route path="/profiles" element={<ProfileRegistryPage />} />
          <Route path="/sources" element={<SourceLibraryPage />} />
          <Route path="/events" element={<EventExplorerPage />} />
          <Route path="/discrepancy" element={<DiscrepancyLabPage />} />
          <Route path="/uncertainty" element={<UncertaintyLabPage />} />
          <Route path="/verification" element={<VerificationCenterPage />} />
          <Route path="/benchmark" element={<BenchmarkStudioPage />} />
          <Route path="/runs" element={<RunArchivePage />} />
          <Route path="/exports" element={<ExportsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Routes>
      </LayoutShell>
    </BrowserRouter>
  </QueryClientProvider>
);

export default App;
