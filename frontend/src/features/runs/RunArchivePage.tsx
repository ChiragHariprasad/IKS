import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";

export const RunArchivePage: React.FC = () => {
  const { data: runs = [] } = useQuery({ queryKey: ["runs"], queryFn: api.listRuns });
  const [selectedRunId, setSelectedRunId] = useState<string>("");
  const activeId = selectedRunId || runs[0]?.run_id || "";
  const { data: detail } = useQuery({
    queryKey: ["run-detail", activeId],
    queryFn: () => api.getRun(activeId),
    enabled: !!activeId,
  });

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold">Immutable Run Archive</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Append-only SQLite + Parquet execution ledger with SHA-256 profile, lockfile, code commit, and artifact verification.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-3 space-y-2 max-h-[650px] overflow-y-auto">
          {runs.length === 0 ? (
            <div className="text-xs text-slate-500 p-2">No runs archived yet.</div>
          ) : (
            runs.map((r: any) => (
              <button
                key={r.run_id}
                onClick={() => setSelectedRunId(r.run_id)}
                className={`w-full text-left p-2.5 rounded border text-xs ${
                  activeId === r.run_id
                    ? "bg-teal-50 border-teal-400 dark:bg-teal-950/50 dark:border-teal-700"
                    : "border-slate-200 dark:border-slate-800 hover:bg-slate-50"
                }`}
              >
                <div className="mono font-bold">{r.run_id}</div>
                <div className="text-slate-600 dark:text-slate-400">{r.experiment_id}</div>
                <div className="text-[10px] mono text-slate-500 mt-1">{r.created_at_utc}</div>
              </button>
            ))
          )}
        </div>

        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3 text-xs">
          {detail ? (
            <>
              <div className="flex flex-wrap justify-between items-center gap-2 border-b border-slate-200 pb-2">
                <div>
                  <h3 className="text-sm font-bold mono">{detail.manifest.run_id}</h3>
                  <div className="text-[11px] mono text-slate-500">Manifest SHA-256: {detail.manifest.manifest_sha256}</div>
                </div>
                <a
                  href={`/api/exports/run/${detail.manifest.run_id}/bundle`}
                  className="px-3 py-1.5 rounded bg-[#0f766e] text-white font-medium"
                >
                  Download Reproducibility Bundle (.zip)
                </a>
              </div>
              <pre className="text-[11px] mono bg-slate-50 dark:bg-slate-950 p-3 rounded border border-slate-200 dark:border-slate-800 max-h-[520px] overflow-auto">
                {JSON.stringify(detail.manifest, null, 2)}
              </pre>
            </>
          ) : (
            <div className="text-slate-500">Select an immutable run manifest to inspect.</div>
          )}
        </div>
      </div>
    </div>
  );
};
