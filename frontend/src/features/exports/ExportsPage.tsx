import React from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";

export const ExportsPage: React.FC = () => {
  const { data, isLoading } = useQuery({ queryKey: ["exports"], queryFn: api.getExportsSummary });

  if (isLoading || !data) return <div className="text-xs text-slate-500">Loading generated tables and figures...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-bold">Research Exports &amp; Manuscript Evidence</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Every manuscript table (CSV + LaTeX) and publication figure (PNG + SVG + source CSV) regenerated directly from stored experiment runs.
        </p>
      </div>

      {/* Figures Grid */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold">Generated Manuscript Figures ({data.figures?.length || 0})</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {(data.figures || []).map((fig: any) => (
            <div key={fig.name} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-3 space-y-2 text-xs">
              <div className="flex justify-between items-center">
                <span className="mono font-semibold">{fig.name}</span>
                <div className="flex gap-2">
                  <a href={fig.svg_url} target="_blank" rel="noreferrer" className="text-[#0f766e] hover:underline">SVG</a>
                  {fig.data_csv_url && <a href={fig.data_csv_url} className="text-[#b45309] hover:underline">Data CSV</a>}
                </div>
              </div>
              <img src={fig.png_url} alt={fig.name} className="w-full rounded border border-slate-200 dark:border-slate-800 bg-white" />
            </div>
          ))}
        </div>
      </div>

      {/* Tables List */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold">Generated Paper Tables ({data.tables?.length || 0})</h3>
        <div className="space-y-4">
          {(data.tables || []).map((tbl: any) => (
            <div key={tbl.name} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto text-xs">
              <div className="flex justify-between items-center mb-2">
                <span className="mono font-bold">{tbl.name}</span>
                <div className="flex gap-3">
                  <a href={`/api/exports/file/tables/${tbl.name}.csv`} className="text-[#0f766e] hover:underline">Download CSV</a>
                  <a href={`/api/exports/file/tables/${tbl.name}.tex`} className="text-[#b45309] hover:underline">Download LaTeX</a>
                </div>
              </div>
              <table className="w-full text-left">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>{(tbl.columns || []).map((c: string) => <th key={c} className="py-1 pr-3">{c}</th>)}</tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {(tbl.rows || []).map((row: any, i: number) => (
                    <tr key={i}>
                      {(tbl.columns || []).map((c: string) => (
                        <td key={c} className="py-1 pr-3 mono text-[11px]">{String(row[c])}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
