import React from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";

export const BenchmarkStudioPage: React.FC = () => {
  const { data: exps, refetch } = useQuery({ queryKey: ["experiments"], queryFn: api.getExperiments, refetchInterval: 4000 });
  const { data: bench } = useQuery({ queryKey: ["benchmarks"], queryFn: api.getBenchmarks });

  const launchMut = useMutation({
    mutationFn: (id: string) => api.launchExperiment(id),
    onSuccess: () => refetch(),
  });

  const summary = exps?.summary || {};

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-2">
        <div>
          <h2 className="text-lg font-bold">Benchmark Studio (E1–E7 Locked Protocols)</h2>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Execute reproducible experiments in the background worker and inspect IMD 1948 SE golden partition records.
          </p>
        </div>
        <button
          onClick={() => launchMut.mutate("ALL")}
          className="px-3 py-1.5 rounded bg-[#0f766e] text-white text-xs font-medium hover:bg-teal-800"
        >
          Run Complete E1–E7 Suite + Exports
        </button>
      </div>

      {/* E1-E7 Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
        {["E1", "E2", "E3", "E4", "E5", "E6", "E7"].map((eid) => (
          <div key={eid} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-3.5 space-y-2">
            <div className="flex justify-between items-center">
              <span className="font-bold text-sm">{eid}</span>
              <button
                onClick={() => launchMut.mutate(eid)}
                className="px-2 py-0.5 rounded border border-slate-300 dark:border-slate-700 hover:bg-slate-100 text-[11px]"
              >
                Run {eid}
              </button>
            </div>
            <pre className="text-[11px] mono bg-slate-50 dark:bg-slate-950 p-2 rounded max-h-40 overflow-y-auto">
              {summary[eid] ? JSON.stringify(summary[eid], null, 2) : "Not yet run"}
            </pre>
          </div>
        ))}
      </div>

      {/* Background Job Queue */}
      {exps?.jobs?.length > 0 && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 text-xs">
          <h3 className="text-sm font-semibold mb-2">Worker Job Queue</h3>
          <table className="w-full text-left">
            <thead className="border-b border-slate-200 text-slate-500">
              <tr><th className="py-1">Job ID</th><th className="py-1">Type</th><th className="py-1">Status</th><th className="py-1">Updated UTC</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {exps.jobs.slice(0, 8).map((j: any) => (
                <tr key={j.job_id}>
                  <td className="py-1 mono">{j.job_id}</td>
                  <td className="py-1">{j.job_type}</td>
                  <td className="py-1 font-semibold">{j.status}</td>
                  <td className="py-1 mono text-slate-500">{j.updated_at_utc}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Golden Dataset Preview */}
      {bench && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto text-xs">
          <h3 className="text-sm font-semibold mb-2">Partition A: IMD 1948 SE Golden Records ({bench.imd_daily_count} days + {bench.imd_transits?.length} Solar Transits)</h3>
          <table className="w-full text-left">
            <thead className="border-b border-slate-200 text-slate-500">
              <tr>
                <th className="py-1 pr-2">Date</th>
                <th className="py-1 pr-2">Ahargaṇa</th>
                <th className="py-1 pr-2">JD (0h IST)</th>
                <th className="py-1 pr-2">Sunrise (IST)</th>
                <th className="py-1 pr-2">Tithi End</th>
                <th className="py-1">Nakṣatra End</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(bench.imd_daily_sample || []).slice(0, 15).map((r: any) => (
                <tr key={r.case_id}>
                  <td className="py-1 pr-2 mono">{r.gregorian_date}</td>
                  <td className="py-1 pr-2 mono">{r.kali_ahargana}</td>
                  <td className="py-1 pr-2 mono">{r.julian_day_0h_ist}</td>
                  <td className="py-1 pr-2 mono">{r.sunrise_ist_raw}</td>
                  <td className="py-1 pr-2">{r.tithi_raw}</td>
                  <td className="py-1">{r.nakshatra_raw}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
