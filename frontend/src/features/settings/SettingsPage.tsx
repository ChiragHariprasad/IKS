import React from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";

export const SettingsPage: React.FC = () => {
  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.getHealth });
  const { data: locations = [] } = useQuery({ queryKey: ["locations"], queryFn: api.getLocations });
  const { data: engines } = useQuery({ queryKey: ["engines"], queryFn: api.getEngines });

  return (
    <div className="space-y-5 text-xs">
      <div>
        <h2 className="text-lg font-bold">Data, Ephemerides &amp; Environment Provenance</h2>
        <p className="text-slate-600 dark:text-slate-400">
          Pinned runtime environment, SHA-256 external artifact manifests, and documented observatory stations.
        </p>
      </div>

      {health && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-2">
          <h3 className="text-sm font-semibold">Runtime &amp; Artifact Checksums</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 mono text-[11px]">
            <div>Python: {health.python_version}</div>
            <div>Git Commit: {health.git_commit}</div>
            <div>uv.lock SHA-256: {health.lockfile_sha256}</div>
            <div>DE440s SHA-256: {health.de440s_manifest?.sha256}</div>
          </div>
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-2">Documented Benchmark Stations</h3>
        <table className="w-full text-left">
          <thead className="border-b border-slate-200 text-slate-500">
            <tr>
              <th className="py-1.5 pr-2">ID</th>
              <th className="py-1.5 pr-2">Lat (°N)</th>
              <th className="py-1.5 pr-2">Lon (°E)</th>
              <th className="py-1.5 pr-2">Precision (±')</th>
              <th className="py-1.5">Source Citation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {locations.map((l: any) => (
              <tr key={l.location_id}>
                <td className="py-1.5 pr-2 mono font-semibold">{l.location_id}</td>
                <td className="py-1.5 pr-2 mono">{l.latitude_deg.toFixed(4)}</td>
                <td className="py-1.5 pr-2 mono">{l.longitude_deg.toFixed(4)}</td>
                <td className="py-1.5 pr-2 mono">{l.coordinate_precision_arcmin}</td>
                <td className="py-1.5 text-slate-500">{l.source}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {engines && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto">
          <h3 className="text-sm font-semibold mb-2">Engine &amp; Baseline Dependency Audit</h3>
          <table className="w-full text-left">
            <thead className="border-b border-slate-200 text-slate-500">
              <tr>
                <th className="py-1.5 pr-2">Engine / Comparator</th>
                <th className="py-1.5 pr-2">Version / Commit</th>
                <th className="py-1.5 pr-2">License</th>
                <th className="py-1.5 pr-2">SwissEph Independent?</th>
                <th className="py-1.5">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(engines.capability_matrix || []).map((row: any) => (
                <tr key={row.engine_id}>
                  <td className="py-1.5 pr-2 mono font-semibold">{row.engine_id}</td>
                  <td className="py-1.5 pr-2 mono">{row.version_or_commit}</td>
                  <td className="py-1.5 pr-2">{row.license}</td>
                  <td className="py-1.5 pr-2">{row.independent_of_swisseph}</td>
                  <td className="py-1.5 text-slate-500">{row.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
