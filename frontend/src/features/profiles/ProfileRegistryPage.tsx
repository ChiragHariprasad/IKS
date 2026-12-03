import React, { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";

export const ProfileRegistryPage: React.FC = () => {
  const { data: profiles = [] } = useQuery({ queryKey: ["profiles"], queryFn: api.listProfiles });
  const [selectedId, setSelectedId] = useState("saura_paksa_burgess_v1");
  const { data: detail } = useQuery({
    queryKey: ["profile-detail", selectedId],
    queryFn: () => api.getProfile(selectedId),
    enabled: !!selectedId,
  });
  const [tab, setTab] = useState<"all" | "epoch" | "constants" | "manda" | "sidereal" | "observer" | "calendar_rules" | "evidence">("all");
  const validateMut = useMutation({ mutationFn: api.validateProfile });

  const prof = detail?.profile;
  const sections = ["epoch", "constants", "manda", "sidereal", "observer", "calendar_rules"] as const;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold">Profile Registry</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Immutable versioned source-backed specifications. No historical profile can be marked complete while unresolved fields remain.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Left List */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-3 space-y-2 max-h-[700px] overflow-y-auto">
          {profiles.map((p: any) => (
            <button
              key={`${p.profile_id}@${p.version}`}
              onClick={() => setSelectedId(p.profile_id)}
              className={`w-full text-left p-2.5 rounded border text-xs transition-colors ${
                selectedId === p.profile_id
                  ? "bg-teal-50 border-teal-400 dark:bg-teal-950/50 dark:border-teal-700"
                  : "border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50"
              }`}
            >
              <div className="flex justify-between items-start gap-2">
                <span className="font-semibold mono">{p.profile_id}</span>
                <span className="text-[10px] mono text-slate-500">v{p.version}</span>
              </div>
              <div className="text-slate-600 dark:text-slate-400 mt-0.5 truncate">{p.tradition_label}</div>
              <div className="flex items-center justify-between mt-2">
                <StatusBadge status={p.status} />
                <span className="mono text-[11px]">{(p.completeness.evidence_coverage_ratio * 100).toFixed(0)}% coverage</span>
              </div>
            </button>
          ))}
        </div>

        {/* Right Detail */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-4">
          {prof ? (
            <>
              <div className="flex flex-wrap justify-between items-start gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
                <div>
                  <h3 className="text-base font-bold">{prof.tradition_label}</h3>
                  <div className="text-xs text-slate-500 mono mt-0.5">
                    {prof.profile_id}@{prof.version} · SHA-256: {detail.content_sha256.slice(0, 16)}... · Engine: {prof.default_engine}
                  </div>
                </div>
                <div className="flex gap-2 items-center">
                  <StatusBadge status={prof.status} />
                  <button
                    onClick={() => validateMut.mutate(prof)}
                    className="px-2.5 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 hover:bg-slate-100"
                  >
                    Validate Completeness Gate
                  </button>
                </div>
              </div>

              {validateMut.data && (
                <div className="p-2.5 rounded bg-teal-50 dark:bg-teal-950/30 border border-teal-200 text-xs">
                  Gate Check: <strong>{validateMut.data.valid ? "PASSED" : "REJECTED"}</strong> ({validateMut.data.completeness?.resolved_fields}/{validateMut.data.completeness?.total_fields} fields resolved)
                </div>
              )}

              <div className="flex flex-wrap gap-1.5 border-b border-slate-200 dark:border-slate-800 pb-2 text-xs">
                {(["all", ...sections, "evidence"] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setTab(t)}
                    className={`px-2.5 py-1 rounded capitalize ${
                      tab === t ? "bg-[#0f766e] text-white" : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                    }`}
                  >
                    {t.replace("_", " ")}
                  </button>
                ))}
              </div>

              {tab === "evidence" ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="border-b border-slate-200 text-slate-500">
                      <tr>
                        <th className="py-1.5 pr-2">ID</th>
                        <th className="py-1.5 pr-2">Field</th>
                        <th className="py-1.5 pr-2">Value</th>
                        <th className="py-1.5 pr-2">Source</th>
                        <th className="py-1.5">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {(detail.evidence_assertions || []).map((a: any) => (
                        <tr key={a.assertion_id}>
                          <td className="py-1.5 pr-2 mono font-semibold">{a.assertion_id}</td>
                          <td className="py-1.5 pr-2 mono">{a.field_path}</td>
                          <td className="py-1.5 pr-2">{a.claimed_value}</td>
                          <td className="py-1.5 pr-2 text-slate-500">{a.source_doc_id} ({a.passage_locator})</td>
                          <td className="py-1.5"><StatusBadge status={a.status} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="space-y-4 max-h-[500px] overflow-y-auto pr-1">
                  {sections
                    .filter((s) => (tab === "all" || tab === s) && prof[s])
                    .map((sec) => (
                      <div key={sec}>
                        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1.5">{sec.replace("_", " ")}</h4>
                        <table className="w-full text-xs text-left border border-slate-200 dark:border-slate-800 rounded">
                          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                            {Object.entries(prof[sec]).map(([k, v]: [string, any]) =>
                              v && typeof v === "object" && "status" in v ? (
                                <tr key={k}>
                                  <td className="p-2 font-medium mono w-48">{k}</td>
                                  <td className="p-2 mono">{v.value === null ? "UNRESOLVED" : String(v.value)} <span className="text-slate-400">({v.unit})</span></td>
                                  <td className="p-2 text-slate-600 dark:text-slate-400">{v.source_representation}</td>
                                  <td className="p-2"><StatusBadge status={v.status} /></td>
                                </tr>
                              ) : null
                            )}
                          </tbody>
                        </table>
                      </div>
                    ))}
                </div>
              )}
            </>
          ) : (
            <div className="text-xs text-slate-500">Select a profile to inspect.</div>
          )}
        </div>
      </div>
    </div>
  );
};
