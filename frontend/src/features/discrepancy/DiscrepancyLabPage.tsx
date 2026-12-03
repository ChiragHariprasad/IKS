import React, { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";

export const DiscrepancyLabPage: React.FC = () => {
  const { data: profiles = [] } = useQuery({ queryKey: ["profiles"], queryFn: api.listProfiles });
  const { data: graph } = useQuery({ queryKey: ["compat-graph"], queryFn: api.getCompatibilityGraph });
  const [profileA, setProfileA] = useState("arya_paksa_commentary_v1");
  const [profileB, setProfileB] = useState("saura_paksa_burgess_v1");
  const [eventType, setEventType] = useState("tithi_boundary");
  const [dateIso, setDateIso] = useState("2026-03-22");

  const attrMut = useMutation({ mutationFn: api.analyzeDiscrepancy });
  const res = attrMut.data;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold">Discrepancy Lab &amp; Compatibility Attribution</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Traces output divergences over the source-valid profile compatibility graph G=(V,E). Refuses unattested historical hybrids and reports non-identifiability explicitly.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 flex flex-wrap gap-3 items-end text-xs">
        <div>
          <label className="block font-medium mb-1">Baseline Profile A</label>
          <select value={profileA} onChange={(e) => setProfileA(e.target.value)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {profiles.map((p: any) => <option key={p.profile_id} value={p.profile_id}>{p.profile_id}</option>)}
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Target Profile B</label>
          <select value={profileB} onChange={(e) => setProfileB(e.target.value)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {profiles.map((p: any) => <option key={p.profile_id} value={p.profile_id}>{p.profile_id}</option>)}
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Event / Output Type</label>
          <select value={eventType} onChange={(e) => setEventType(e.target.value)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            <option value="tithi_boundary">Tithi Boundary Time</option>
            <option value="local_sunrise">Local Sunrise Time</option>
            <option value="daily_critical_instant">Daily Critical-Instant Label</option>
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Date</label>
          <input type="date" value={dateIso} onChange={(e) => setDateIso(e.target.value)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent" />
        </div>
        <button
          onClick={() => attrMut.mutate({ profile_a_id: profileA, profile_b_id: profileB, event_type: eventType, date_iso: dateIso })}
          className="px-3 py-1.5 rounded bg-[#b45309] text-white font-medium hover:bg-amber-800"
        >
          Run Compatibility Attribution
        </button>
      </div>

      {res && (
        <div className="space-y-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-2 text-xs">
            <div className="flex flex-wrap justify-between items-center gap-2">
              <div className="flex items-center gap-2">
                <strong className="text-sm">Attribution Conclusion:</strong>
                <StatusBadge status={res.identifiability_status} />
                {(res.classifications || []).map((c: string) => <StatusBadge key={c} status={c} />)}
              </div>
              <div className="mono font-bold">
                Total Δ: {res.total_delta_seconds !== null ? `${res.total_delta_seconds.toFixed(2)} s` : "N/A"}
              </div>
            </div>
            <p className="text-slate-700 dark:text-slate-300">{res.explanation_summary}</p>
            <div className="mono text-[11px] text-slate-500">
              Label A: {res.label_a} | Label B: {res.label_b} | Interaction: {res.interaction_status}
            </div>
          </div>

          {res.admissible_paths?.length > 0 && (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
              <h3 className="text-sm font-semibold">Admissible Path Contributions ({res.admissible_paths.length} Path(s))</h3>
              {res.admissible_paths.map((path: any, idx: number) => (
                <div key={idx} className="border border-slate-200 dark:border-slate-800 rounded p-3 text-xs space-y-2">
                  <div className="mono font-semibold text-teal-800 dark:text-teal-300">
                    Path {idx + 1}: {path.path_profile_ids.join(" → ")} (Additivity residual: {path.additivity_residual_seconds?.toExponential(2)} s)
                  </div>
                  <table className="w-full text-left">
                    <thead className="border-b border-slate-200 text-slate-500">
                      <tr>
                        <th className="py-1 pr-2">Edge</th>
                        <th className="py-1 pr-2">Factor Group</th>
                        <th className="py-1 pr-2">Delta (s)</th>
                        <th className="py-1">Evidence &amp; Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {path.edge_contributions.map((ec: any) => (
                        <tr key={ec.edge_id}>
                          <td className="py-1.5 pr-2 mono">{ec.edge_id}</td>
                          <td className="py-1.5 pr-2 mono">{ec.factor_group}</td>
                          <td className="py-1.5 pr-2 mono font-semibold">{ec.delta_seconds !== null ? ec.delta_seconds.toFixed(2) : "-"}</td>
                          <td className="py-1.5">{ec.reason} <span className="mono text-slate-400">[{ec.evidence_ids.join(", ")}]</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </div>
          )}

          {res.blocked_hybrids_rejected?.length > 0 && (
            <div className="bg-rose-50 dark:bg-rose-950/30 border border-rose-300 dark:border-rose-900 rounded-lg p-4 text-xs space-y-1.5">
              <h4 className="font-bold text-rose-900 dark:text-rose-200">Blocked Invalid Historical Hybrids (Refused by Compatibility Graph)</h4>
              <ul className="list-disc pl-5 space-y-1 text-rose-800 dark:text-rose-300">
                {res.blocked_hybrids_rejected.map((b: string, i: number) => <li key={i}>{b}</li>)}
              </ul>
            </div>
          )}
        </div>
      )}

      {graph && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 text-xs">
          <h3 className="text-sm font-semibold mb-2">Declared Admissible Transitions in G=(V,E) ({graph.edges.length} edges)</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {graph.edges.map((e: any) => (
              <div key={e.edge_id} className="p-2 rounded border border-slate-200 dark:border-slate-800">
                <div className="mono font-semibold">{e.from_profile_id} ↔ {e.to_profile_id}</div>
                <div className="text-slate-500 mt-0.5">{e.factor_group} · {e.reason}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
