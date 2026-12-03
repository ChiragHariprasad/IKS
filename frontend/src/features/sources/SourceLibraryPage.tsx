import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";

export const SourceLibraryPage: React.FC = () => {
  const { data, isLoading } = useQuery({ queryKey: ["sources"], queryFn: api.getSources });
  const [filter, setFilter] = useState("");
  const [selectedPassageIdx, setSelectedPassageIdx] = useState(0);

  if (isLoading || !data) return <div className="text-xs text-slate-500">Loading source ledger...</div>;

  const filteredAssertions = (data.evidence_assertions || []).filter(
    (a: any) =>
      !filter ||
      a.assertion_id.toLowerCase().includes(filter.toLowerCase()) ||
      a.profile_id.toLowerCase().includes(filter.toLowerCase()) ||
      a.claimed_value.toLowerCase().includes(filter.toLowerCase())
  );

  const downloadBib = () => {
    const blob = new Blob([data.bibliography_bibtex], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "beyond_panchanga_references.bib";
    a.click();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between items-center gap-2">
        <div>
          <h2 className="text-lg font-bold">Source Library &amp; Evidence Ledger</h2>
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Auditable W3C PROV passage transcriptions, field-level evidence assertions, and systematic prior-art search logs.
          </p>
        </div>
        <button onClick={downloadBib} className="px-3 py-1.5 rounded bg-[#0f766e] text-white text-xs font-medium">
          Export BibTeX (.bib)
        </button>
      </div>

      {/* Split View: Source Passage vs Assertions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
          <div className="flex flex-wrap gap-1.5">
            {(data.passages || []).map((p: any, idx: number) => (
              <button
                key={p.id}
                onClick={() => setSelectedPassageIdx(idx)}
                className={`px-2.5 py-1 rounded text-xs font-medium ${
                  selectedPassageIdx === idx ? "bg-[#b45309] text-white" : "bg-slate-100 dark:bg-slate-800"
                }`}
              >
                {p.filename}
              </button>
            ))}
          </div>
          <pre className="text-xs whitespace-pre-wrap leading-relaxed bg-slate-50 dark:bg-slate-950 p-3 rounded border border-slate-200 dark:border-slate-800 max-h-96 overflow-y-auto">
            {data.passages?.[selectedPassageIdx]?.content || "No passages."}
          </pre>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
          <div className="flex justify-between items-center gap-2">
            <h3 className="text-sm font-semibold">Extracted Evidence Assertions ({filteredAssertions.length})</h3>
            <input
              type="text"
              placeholder="Filter EV-, profile, text..."
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className="px-2 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-transparent"
            />
          </div>
          <div className="max-h-96 overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-1.5 pr-2">ID</th>
                  <th className="py-1.5 pr-2">Profile</th>
                  <th className="py-1.5 pr-2">Claimed Value</th>
                  <th className="py-1.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {filteredAssertions.map((a: any) => (
                  <tr key={a.assertion_id}>
                    <td className="py-1.5 pr-2 mono font-semibold">{a.assertion_id}</td>
                    <td className="py-1.5 pr-2 mono text-[11px]">{a.profile_id}</td>
                    <td className="py-1.5 pr-2">{a.claimed_value}</td>
                    <td className="py-1.5"><StatusBadge status={a.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Prior Art Matrix */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto">
        <h3 className="text-sm font-semibold mb-2">Audited Prior Art &amp; Software Baseline Matrix</h3>
        <table className="w-full text-xs text-left">
          <thead className="border-b border-slate-200 text-slate-500">
            <tr>
              <th className="py-1.5 pr-2">Work / Repo</th>
              <th className="py-1.5 pr-2">Core Ephemeris</th>
              <th className="py-1.5 pr-2">License</th>
              <th className="py-1.5 pr-2">Passage Provenance</th>
              <th className="py-1.5 pr-2">Compatibility Attribution</th>
              <th className="py-1.5">Novelty Gap Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {(data.prior_art_matrix || []).map((row: any) => (
              <tr key={row.work_id}>
                <td className="py-2 pr-2 font-medium">{row.name_or_citation}</td>
                <td className="py-2 pr-2 mono text-[11px]">{row.underlying_astro_core}</td>
                <td className="py-2 pr-2">{row.license}</td>
                <td className="py-2 pr-2">{row.source_passage_provenance}</td>
                <td className="py-2 pr-2">{row.compatibility_constrained_attribution}</td>
                <td className="py-2 text-slate-600 dark:text-slate-400">{row.novelty_gap_notes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
