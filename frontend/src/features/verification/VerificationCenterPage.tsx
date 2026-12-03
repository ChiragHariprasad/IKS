import React from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";

export const VerificationCenterPage: React.FC = () => {
  const { data, isLoading, refetch } = useQuery({ queryKey: ["verification"], queryFn: api.getVerificationSummary });
  const runMut = useMutation({
    mutationFn: api.launchVerification,
    onSuccess: () => setTimeout(() => refetch(), 2500),
  });

  if (isLoading || !data) return <div className="text-xs text-slate-500">Loading verification suites...</div>;

  const e3 = data.e3_summary;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-2">
        <div>
          <h2 className="text-lg font-bold">Verification Center</h2>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Hybrid verification (golden vectors, property invariants, metamorphic relations, differential alignment, and 13 seeded fault mutators).
          </p>
        </div>
        <button
          onClick={() => runMut.mutate()}
          className="px-3 py-1.5 rounded bg-[#0f766e] text-white text-xs font-medium hover:bg-teal-800"
        >
          Re-run Fault Injection Suite (Worker)
        </button>
      </div>

      {e3 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4">
            <h3 className="text-sm font-semibold mb-2">Example-Only Baseline Verifier</h3>
            <div className="grid grid-cols-4 gap-2 mono">
              <div>Precision: <strong>{e3.example_only.precision.toFixed(3)}</strong></div>
              <div>Recall: <strong>{e3.example_only.recall.toFixed(3)}</strong></div>
              <div>F1: <strong>{e3.example_only.f1.toFixed(3)}</strong></div>
              <div className="text-rose-700">Legit FPR: <strong>{e3.example_only.fpr_legit.toFixed(3)}</strong></div>
            </div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-teal-300 dark:border-teal-800 rounded-lg p-4">
            <h3 className="text-sm font-semibold mb-2 text-teal-900 dark:text-teal-200">Hybrid Verifier (Source + Property + MR + Aligned)</h3>
            <div className="grid grid-cols-4 gap-2 mono">
              <div>Precision: <strong>{e3.hybrid_full.precision.toFixed(3)}</strong></div>
              <div>Recall: <strong>{e3.hybrid_full.recall.toFixed(3)}</strong></div>
              <div>F1: <strong>{e3.hybrid_full.f1.toFixed(3)}</strong></div>
              <div className="text-teal-700">Legit FPR: <strong>{e3.hybrid_full.fpr_legit.toFixed(3)}</strong></div>
            </div>
          </div>
        </div>
      )}

      {/* Live Metamorphic Relations */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-2">Live Metamorphic Relation Suite (DE440s + IMD Profile)</h3>
        <table className="w-full text-xs text-left">
          <thead className="border-b border-slate-200 text-slate-500">
            <tr>
              <th className="py-1.5 pr-2">Relation</th>
              <th className="py-1.5 pr-2">Description</th>
              <th className="py-1.5 pr-2">Status</th>
              <th className="py-1.5">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {(data.live_metamorphic_checks || []).map((m: any) => (
              <tr key={m.relation_id}>
                <td className="py-1.5 pr-2 mono font-semibold">{m.relation_id}</td>
                <td className="py-1.5 pr-2">{m.description}</td>
                <td className="py-1.5 pr-2"><StatusBadge status={m.passed ? "complete" : "not_comparable"} /></td>
                <td className="py-1.5 mono text-slate-600 dark:text-slate-400">{m.details}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Fault Matrix */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-2">E3 Fault Injection &amp; Legitimate Variation Matrix ({data.fault_matrix?.length || 0} cases)</h3>
        <table className="w-full text-xs text-left">
          <thead className="border-b border-slate-200 text-slate-500">
            <tr>
              <th className="py-1.5 pr-2">Case ID</th>
              <th className="py-1.5 pr-2">Kind</th>
              <th className="py-1.5 pr-2">Example-Only</th>
              <th className="py-1.5 pr-2">Hybrid Verifier</th>
              <th className="py-1.5">Triggered Checks</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {(data.fault_matrix || []).map((row: any) => (
              <tr key={row.case_id}>
                <td className="py-1.5 pr-2 mono">{row.case_id}</td>
                <td className="py-1.5 pr-2">{row.kind}</td>
                <td className="py-1.5 pr-2 mono">{row.example_only_flagged ? "FLAGGED" : "pass"}</td>
                <td className="py-1.5 pr-2 mono font-semibold">{row.hybrid_full_flagged ? "DETECTED" : "pass"}</td>
                <td className="py-1.5 mono text-[11px] text-slate-500">{row.hybrid_triggers || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
