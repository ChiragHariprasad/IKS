import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";

export const OverviewPage: React.FC = () => {
  const { data, isLoading, error } = useQuery({ queryKey: ["overview"], queryFn: api.getOverview });

  if (isLoading) return <div className="text-sm text-slate-600">Loading live research state...</div>;
  if (error || !data) return <div className="text-sm text-rose-700">Failed to fetch overview: {String(error)}</div>;

  const h = data.health;
  const exps = data.experiments_summary;

  return (
    <div className="space-y-6">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <p className="text-xs uppercase tracking-wider font-semibold text-[#b45309]">Project Charter &amp; Live Research Cockpit</p>
            <h2 className="text-xl font-bold mt-1">{data.project_title}</h2>
            <p className="text-xs text-slate-600 dark:text-slate-300 mt-2 leading-relaxed">{data.research_question}</p>
          </div>
          <div className="flex gap-2">
            <Link to="/reconstruction" className="px-3 py-1.5 rounded bg-[#0f766e] text-white text-xs font-medium hover:bg-teal-800">
              Open Reconstruction Lab
            </Link>
            <Link to="/benchmark" className="px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">
              Benchmark Studio
            </Link>
          </div>
        </div>
      </div>

      {/* Research Health Cards — strictly sourced */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        {[
          { k: "Source Profiles", v: h.total_profiles, sub: `${h.profiles_with_unresolved_fields} w/ unresolved fields` },
          { k: "Evidence Assertions", v: h.evidence_assertions_count, sub: `${h.documented_assertions_count} primary documented` },
          { k: "Golden Vectors", v: h.golden_vectors_count, sub: "IMD 1948 SE daily records" },
          { k: "Archived Runs", v: h.archived_runs_count, sub: "Immutable SQLite+Parquet" },
          { k: "Experiments Executed", v: exps ? `${h.experiments_completed.length} / 7` : "No validated runs yet", sub: "E1–E7 protocol" },
          { k: "Hash Reproducibility", v: exps?.E7 ? `${(exps.E7.reproduction_exact_ratio * 100).toFixed(0)}%` : "Pending E7", sub: "Deterministic SHA-256" },
        ].map((card) => (
          <div key={card.k} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-3.5">
            <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">{card.k}</div>
            <div className="text-xl font-bold mt-1 mono">{card.v}</div>
            <div className="text-[11px] text-slate-500 mt-0.5">{card.sub}</div>
          </div>
        ))}
      </div>

      {/* Experiment Board E1-E7 */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold">Experiment Board (E1–E7 Locked Runs)</h3>
          <Link to="/benchmark" className="text-xs text-[#0f766e] hover:underline">Manage &amp; Run Experiments →</Link>
        </div>
        {!exps ? (
          <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 p-3 rounded">
            No validated benchmark runs yet. Run Benchmark Studio (E1–E7) to populate verified metrics.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded border border-slate-200 dark:border-slate-800">
              <div className="font-semibold">E1 · Source Conformance</div>
              <div className="mono mt-1">Tithi MAE: {exps.E1.tithi_mae_sec.toFixed(1)}s (N={exps.E1.tithi_matched_count})</div>
              <div className="text-slate-500 mt-0.5">Sunrise MAE: {exps.E1.sunrise_mae_sec.toFixed(1)}s · Transits: {exps.E1.solar_transit_mae_sec.toFixed(1)}s</div>
            </div>
            <div className="p-3 rounded border border-slate-200 dark:border-slate-800">
              <div className="font-semibold">E2 · Differential (H1)</div>
              <div className="mono mt-1">Unaligned mismatch: {(exps.E2.naive_unaligned_mismatch_rate * 100).toFixed(1)}%</div>
              <div className="text-slate-500 mt-0.5">Aligned mismatch: {(exps.E2.aligned_unexplained_mismatch_rate * 100).toFixed(1)}%</div>
            </div>
            <div className="p-3 rounded border border-slate-200 dark:border-slate-800">
              <div className="font-semibold">E3 · Fault Injection (H2)</div>
              <div className="mono mt-1">Hybrid F1: {exps.E3.hybrid_full.f1.toFixed(3)} · FPR: {exps.E3.hybrid_full.fpr_legit.toFixed(3)}</div>
              <div className="text-slate-500 mt-0.5">Example-Only F1: {exps.E3.example_only.f1.toFixed(3)}</div>
            </div>
            <div className="p-3 rounded border border-slate-200 dark:border-slate-800">
              <div className="font-semibold">E4 · Attribution (H3)</div>
              <div className="mono mt-1">B4 Graph Acc: {(exps.E4.b4_proposed_accuracy * 100).toFixed(1)}% · Hyb: 0.0%</div>
              <div className="text-slate-500 mt-0.5">B3 Unconstrained Hyb: {(exps.E4.b3_false_historical_hybrid_rate * 100).toFixed(1)}%</div>
            </div>
          </div>
        )}
      </div>

      {/* Profile Completeness Table + Open Issues */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto">
          <h3 className="text-sm font-semibold mb-3">Profile Registry &amp; Evidence Coverage</h3>
          <table className="w-full text-xs text-left">
            <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
              <tr>
                <th className="py-2 pr-3">Profile ID</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Evidence Coverage</th>
                <th className="py-2 pr-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {data.profiles_summary.map((p: any) => (
                <tr key={p.profile_id}>
                  <td className="py-2 pr-3 font-medium mono">{p.profile_id}</td>
                  <td className="py-2 pr-3 text-slate-600 dark:text-slate-400">{p.profile_type}</td>
                  <td className="py-2 pr-3 mono">
                    {p.completeness.resolved_fields}/{p.completeness.total_fields} ({(p.completeness.evidence_coverage_ratio * 100).toFixed(1)}%)
                  </td>
                  <td className="py-2 pr-3"><StatusBadge status={p.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
          <h3 className="text-sm font-semibold">Open Integrity &amp; Source Flags</h3>
          <div className="text-xs p-2.5 rounded bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900">
            <div className="font-semibold text-rose-900 dark:text-rose-200">Unresolved Primary Fields</div>
            <p className="mt-1 text-rose-800 dark:text-rose-300">
              <code>arya_paksa_strict_v1</code> omits Yoga list, Karaṇa sequence, and Amānta/Pūrṇimānta naming in primary <em>Āryabhaṭīya</em>.
            </p>
          </div>
          <div className="text-xs p-2.5 rounded bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900">
            <div className="font-semibold text-amber-900 dark:text-amber-200">Disputed Reading Tracked</div>
            <p className="mt-1 text-amber-800 dark:text-amber-300">
              <code>saura_paksa_burgess_v1</code> advances the solar <em>mandocca</em> from 77°07′48″ at the Kali epoch using 387 revolutions per kalpa.
            </p>
          </div>
          <div className="text-xs">
            <div className="font-semibold mb-1.5">Recent Runs</div>
            <ul className="space-y-1 mono text-[11px]">
              {data.recent_runs.slice(0, 5).map((r: any) => (
                <li key={r.run_id} className="flex justify-between text-slate-600 dark:text-slate-400">
                  <span>{r.run_id}</span>
                  <span>{r.experiment_id}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};
