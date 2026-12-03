import React, { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";

export const ReconstructionLabPage: React.FC = () => {
  const navigate = useNavigate();
  const { data: profiles = [] } = useQuery({ queryKey: ["profiles"], queryFn: api.listProfiles });
  const { data: enginesData } = useQuery({ queryKey: ["engines"], queryFn: api.getEngines });
  const { data: locations = [] } = useQuery({ queryKey: ["locations"], queryFn: api.getLocations });

  const [profileA, setProfileA] = useState("arya_paksa_commentary_v1");
  const [engineA, setEngineA] = useState("siddhanta_exact");
  const [profileB, setProfileB] = useState("saura_paksa_burgess_v1");
  const [engineB, setEngineB] = useState("siddhanta_exact");
  const [dateIso, setDateIso] = useState("2026-03-22");
  const [istHour, setIstHour] = useState(6.0);
  const [locationId, setLocationId] = useState("IMD_Central_Station");
  const [wrappedPhase, setWrappedPhase] = useState(true);

  const validateMut = useMutation({ mutationFn: api.validateReconstruction });
  const runMut = useMutation({ mutationFn: api.runReconstruction });

  const payload = {
    profile_a_id: profileA,
    engine_a_id: engineA,
    profile_b_id: profileB,
    engine_b_id: engineB,
    date_iso: dateIso,
    ist_hour: istHour,
    location_id: locationId,
    include_modern_ref: true,
    is_exploratory: true,
  };

  const result = runMut.data?.summary;
  const engines = enginesData?.internal_engines || [];

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold">Reconstruction Lab</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Validate profile–engine alignment and execute immutable side-by-side reconstructions (astronomical events separated from civil-day assignment).
        </p>
      </div>

      {/* Configuration Cockpit */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
        <div>
          <label className="block font-medium mb-1">Profile A</label>
          <select value={profileA} onChange={(e) => setProfileA(e.target.value)} className="w-full p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {profiles.map((p: any) => <option key={p.profile_id} value={p.profile_id}>{p.profile_id}</option>)}
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Engine A</label>
          <select value={engineA} onChange={(e) => setEngineA(e.target.value)} className="w-full p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {engines.map((e: any) => <option key={e.engine_id} value={e.engine_id}>{e.engine_id}</option>)}
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Profile B</label>
          <select value={profileB} onChange={(e) => setProfileB(e.target.value)} className="w-full p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {profiles.map((p: any) => <option key={p.profile_id} value={p.profile_id}>{p.profile_id}</option>)}
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Engine B</label>
          <select value={engineB} onChange={(e) => setEngineB(e.target.value)} className="w-full p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {engines.map((e: any) => <option key={e.engine_id} value={e.engine_id}>{e.engine_id}</option>)}
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Civil Date &amp; Instant (IST)</label>
          <div className="flex gap-1">
            <input type="date" value={dateIso} onChange={(e) => setDateIso(e.target.value)} className="w-32 p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent" />
            <input type="number" step="0.5" min="0" max="24" value={istHour} onChange={(e) => setIstHour(Number(e.target.value))} className="w-16 p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
        </div>
        <div>
          <label className="block font-medium mb-1">Location (Documented Coords)</label>
          <select value={locationId} onChange={(e) => setLocationId(e.target.value)} className="w-full p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {locations.map((l: any) => <option key={l.location_id} value={l.location_id}>{l.location_id}</option>)}
          </select>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => validateMut.mutate(payload)}
          className="px-3 py-1.5 text-xs font-medium rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-50"
        >
          1. Validate Configuration
        </button>
        <button
          onClick={() => runMut.mutate(payload)}
          disabled={runMut.isPending}
          className="px-3 py-1.5 text-xs font-medium rounded bg-[#0f766e] text-white hover:bg-teal-800 disabled:opacity-50"
        >
          {runMut.isPending ? "Running..." : "2. Run Immutable Reconstruction"}
        </button>
        {result && (
          <button
            onClick={() => navigate(`/discrepancy?a=${profileA}&b=${profileB}&date=${dateIso}`)}
            className="px-3 py-1.5 text-xs font-medium rounded border border-[#b45309] text-[#b45309] hover:bg-amber-50"
          >
            Pin to Discrepancy Lab →
          </button>
        )}
      </div>

      {validateMut.data && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-3 text-xs flex flex-wrap gap-6">
          <div>
            <strong>Alignment A ({profileA} / {engineA}): </strong>
            <StatusBadge status={validateMut.data.alignment_a.comparison_status} />
            {validateMut.data.alignment_a.unsupported_fields.length > 0 && (
              <span className="ml-2 text-rose-700">Unsupported: {validateMut.data.alignment_a.unsupported_fields.join(", ")}</span>
            )}
          </div>
          <div>
            <strong>Alignment B ({profileB} / {engineB}): </strong>
            <StatusBadge status={validateMut.data.alignment_b.comparison_status} />
            {validateMut.data.alignment_b.unsupported_fields.length > 0 && (
              <span className="ml-2 text-rose-700">Unsupported: {validateMut.data.alignment_b.unsupported_fields.join(", ")}</span>
            )}
          </div>
        </div>
      )}

      {runMut.error && (
        <div className="p-3 rounded bg-rose-50 border border-rose-300 text-xs text-rose-900">{String(runMut.error)}</div>
      )}

      {result && (
        <div className="space-y-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4">
            <div className="flex flex-wrap justify-between items-center gap-2 mb-3">
              <div className="text-xs">
                <strong>Run ID:</strong> <code className="mono font-bold">{result.run_id}</code> ·{" "}
                <strong>Location:</strong> {result.location.name} ({result.location.latitude_deg.toFixed(4)}°N, {result.location.longitude_deg.toFixed(4)}°E)
              </div>
              {result.imd_golden_record && (
                <span className="text-[11px] px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-900">
                  IMD 1948 SE Golden: {result.imd_golden_record.tithi_raw} (Sunrise {result.imd_golden_record.sunrise_ist_raw} IST)
                </span>
              )}
            </div>

            {/* Comparison Table */}
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <tr>
                    <th className="py-2 pr-3">Dimension / Element</th>
                    <th className="py-2 pr-3">Profile A ({profileA})</th>
                    <th className="py-2 pr-3">Profile B ({profileB})</th>
                    {result.modern_reference && <th className="py-2 pr-3">Modern Ref (DE440s IMD)</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  <tr>
                    <td className="py-2 pr-3 font-medium">Critical Instant</td>
                    <td className="py-2 pr-3 mono">{result.day_a.critical_instant_type} · {result.day_a.critical_instant_ist_iso.slice(11, 19)} IST</td>
                    <td className="py-2 pr-3 mono">{result.day_b.critical_instant_type} · {result.day_b.critical_instant_ist_iso.slice(11, 19)} IST</td>
                    {result.modern_reference && <td className="py-2 pr-3 mono">{result.modern_reference.critical_instant_ist_iso.slice(11, 19)} IST</td>}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-medium">Tithi (at Critical Instant)</td>
                    <td className="py-2 pr-3">{result.day_a.elements_at_critical_instant.paksha} {result.day_a.elements_at_critical_instant.tithi_name} (#{result.day_a.elements_at_critical_instant.tithi_index})</td>
                    <td className="py-2 pr-3">{result.day_b.elements_at_critical_instant.paksha} {result.day_b.elements_at_critical_instant.tithi_name} (#{result.day_b.elements_at_critical_instant.tithi_index})</td>
                    {result.modern_reference && <td className="py-2 pr-3">{result.modern_reference.elements_at_critical_instant.paksha} {result.modern_reference.elements_at_critical_instant.tithi_name}</td>}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-medium">Nakṣatra &amp; Pada</td>
                    <td className="py-2 pr-3">{result.day_a.elements_at_critical_instant.nakshatra_name} (Pada {result.day_a.elements_at_critical_instant.nakshatra_pada ?? "-"})</td>
                    <td className="py-2 pr-3">{result.day_b.elements_at_critical_instant.nakshatra_name} (Pada {result.day_b.elements_at_critical_instant.nakshatra_pada ?? "-"})</td>
                    {result.modern_reference && <td className="py-2 pr-3">{result.modern_reference.elements_at_critical_instant.nakshatra_name}</td>}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-medium">Yoga</td>
                    <td className="py-2 pr-3">{result.day_a.elements_at_critical_instant.yoga_name}</td>
                    <td className="py-2 pr-3">{result.day_b.elements_at_critical_instant.yoga_name}</td>
                    {result.modern_reference && <td className="py-2 pr-3">{result.modern_reference.elements_at_critical_instant.yoga_name}</td>}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-medium">Karaṇa</td>
                    <td className="py-2 pr-3">{result.day_a.elements_at_critical_instant.karana_name}</td>
                    <td className="py-2 pr-3">{result.day_b.elements_at_critical_instant.karana_name}</td>
                    {result.modern_reference && <td className="py-2 pr-3">{result.modern_reference.elements_at_critical_instant.karana_name}</td>}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-medium">Lunar Month &amp; Status</td>
                    <td className="py-2 pr-3">{result.day_a.lunar_month_name} ({result.day_a.lunar_month_status}, {result.day_a.month_reckoning})</td>
                    <td className="py-2 pr-3">{result.day_b.lunar_month_name} ({result.day_b.lunar_month_status}, {result.day_b.month_reckoning})</td>
                    {result.modern_reference && <td className="py-2 pr-3">{result.modern_reference.lunar_month_name} ({result.modern_reference.lunar_month_status})</td>}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-medium">Elongation Δ(t) at {istHour}h IST</td>
                    <td className="py-2 pr-3 mono">{result.instant_a.elongation_deg.toFixed(5)}°</td>
                    <td className="py-2 pr-3 mono">{result.instant_b.elongation_deg.toFixed(5)}°</td>
                    {result.modern_reference && <td className="py-2 pr-3 mono">{result.modern_reference.elements_at_critical_instant.elongation_deg.toFixed(5)}° (sunrise)</td>}
                  </tr>
                  <tr>
                    <td className="py-2 pr-3 font-medium">Tithi Boundary Transitions (IST)</td>
                    <td className="py-2 pr-3 mono">{result.day_a.tithi_transitions_in_day.map((t: any) => `${t.sector_name} @ ${t.ist_iso.slice(11, 19)}`).join("; ") || "None"}</td>
                    <td className="py-2 pr-3 mono">{result.day_b.tithi_transitions_in_day.map((t: any) => `${t.sector_name} @ ${t.ist_iso.slice(11, 19)}`).join("; ") || "None"}</td>
                    {result.modern_reference && <td className="py-2 pr-3 mono">{result.modern_reference.tithi_transitions_in_day.map((t: any) => `${t.sector_name} @ ${t.ist_iso.slice(11, 19)}`).join("; ") || "None"}</td>}
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Interactive SVG Phase Curve */}
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-xs font-semibold">Moon–Sun Relative Phase Curve Δ(t) [0–36h IST, Geocentric]</h3>
              <button onClick={() => setWrappedPhase(!wrappedPhase)} className="text-xs px-2 py-1 rounded border border-slate-300 dark:border-slate-700">
                Mode: {wrappedPhase ? "Wrapped [0, 360°)" : "Modulo 12° Tithi Phase"}
              </button>
            </div>
            <svg viewBox="0 0 700 200" className="w-full h-48 bg-slate-50 dark:bg-slate-950 rounded border border-slate-200 dark:border-slate-800">
              {[0, 90, 180, 270, 360].map((deg) => {
                const y = 180 - (deg / 360) * 160;
                return (
                  <g key={deg}>
                    <line x1="45" y1={y} x2="685" y2={y} stroke="#cbd5e1" strokeDasharray="3 3" />
                    <text x="8" y={y + 4} fontSize="9" fill="#64748b">{wrappedPhase ? `${deg}°` : `${((deg / 360) * 12).toFixed(0)}°`}</text>
                  </g>
                );
              })}
              {["elong_a_deg", "elong_b_deg"].map((key, idx) => {
                const pts = (result.phase_curve || []).map((pt: any) => {
                  const x = 45 + (pt.ist_hour / 36) * 640;
                  const val = wrappedPhase ? pt[key] : (pt[key] % 12) * 30;
                  const y = 180 - (val / 360) * 160;
                  return `${x.toFixed(1)},${y.toFixed(1)}`;
                }).join(" ");
                return (
                  <polyline
                    key={key}
                    fill="none"
                    stroke={idx === 0 ? "#0f766e" : "#b45309"}
                    strokeWidth="2"
                    strokeDasharray={idx === 1 ? "5 3" : undefined}
                    points={pts}
                  />
                );
              })}
            </svg>
            <div className="flex gap-4 text-[11px] mt-1.5 text-slate-600 dark:text-slate-400">
              <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-[#0f766e] inline-block" /> {profileA}</span>
              <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-[#b45309] inline-block" /> {profileB} (dashed)</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
