import React, { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";

export const EventExplorerPage: React.FC = () => {
  const { data: profiles = [] } = useQuery({ queryKey: ["profiles"], queryFn: api.listProfiles });
  const { data: locations = [] } = useQuery({ queryKey: ["locations"], queryFn: api.getLocations });
  const [profileId, setProfileId] = useState("imd_pac_variable_ayanamsa_de440_v1");
  const [critOverride, setCritOverride] = useState<"sunrise" | "midnight">("sunrise");
  const [dateIso, setDateIso] = useState("2026-06-15");
  const [locationId, setLocationId] = useState("IMD_Central_Station");

  const runMut = useMutation({ mutationFn: api.runReconstruction });

  const handleInspect = () => {
    const prof = profiles.find((p: any) => p.profile_id === profileId);
    const altProf = critOverride === "midnight" && profileId.startsWith("saura_paksa")
      ? "saura_paksa_midnight_assign_v1"
      : profileId;
    runMut.mutate({
      profile_a_id: profileId,
      engine_a_id: prof?.default_engine || "skyfield_de440s",
      profile_b_id: altProf,
      engine_b_id: prof?.default_engine || "skyfield_de440s",
      date_iso: dateIso,
      ist_hour: critOverride === "midnight" ? 0.0 : 6.0,
      location_id: locationId,
      include_modern_ref: false,
      is_exploratory: true,
    });
  };

  const sum = runMut.data?.summary;
  const transitions = sum
    ? [
        ...(sum.day_a.tithi_transitions_in_day || []),
        ...(sum.day_a.nakshatra_transitions_in_day || []),
        ...(sum.day_a.yoga_transitions_in_day || []),
      ]
    : [];

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold">Astronomical Event Explorer</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Inspect exact continuous-time bracketed Brent roots independently of daily civil-day assignment labels.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 flex flex-wrap gap-3 items-end text-xs">
        <div>
          <label className="block font-medium mb-1">Profile</label>
          <select value={profileId} onChange={(e) => setProfileId(e.target.value)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {profiles.map((p: any) => <option key={p.profile_id} value={p.profile_id}>{p.profile_id}</option>)}
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Date</label>
          <input type="date" value={dateIso} onChange={(e) => setDateIso(e.target.value)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent" />
        </div>
        <div>
          <label className="block font-medium mb-1">Location</label>
          <select value={locationId} onChange={(e) => setLocationId(e.target.value)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            {locations.map((l: any) => <option key={l.location_id} value={l.location_id}>{l.location_id}</option>)}
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Critical Instant Toggle</label>
          <select value={critOverride} onChange={(e) => setCritOverride(e.target.value as any)} className="p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent">
            <option value="sunrise">Sunrise Critical Instant</option>
            <option value="midnight">00:00 Midnight Instant</option>
          </select>
        </div>
        <button onClick={handleInspect} className="px-3 py-1.5 rounded bg-[#0f766e] text-white font-medium">
          Solve Events &amp; Diagnostics
        </button>
      </div>

      {sum && (
        <div className="space-y-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 text-xs grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <div className="text-slate-500">Sunrise vs Critical Instant Assignment</div>
              <div className="font-semibold mt-1">
                At Sunrise ({sum.day_a.sunrise_ist_iso?.slice(11, 19)} IST): {sum.day_a.elements_at_critical_instant.tithi_name}
              </div>
              <div className="font-semibold text-[#b45309] mt-0.5">
                At Evaluated Instant ({critOverride}): {sum.instant_b.tithi_name} ({sum.instant_b.elongation_deg.toFixed(4)}°)
              </div>
            </div>
            <div>
              <div className="text-slate-500">Lunar Month Conjunction Rule</div>
              <div className="font-semibold mt-1">{sum.day_a.lunar_month_name} ({sum.day_a.lunar_month_status})</div>
              <div className="text-slate-500 mt-0.5">Reckoning: {sum.day_a.month_reckoning}</div>
            </div>
            <div>
              <div className="text-slate-500">Run Provenance</div>
              <div className="mono mt-1">{sum.run_id}</div>
              <div className="text-slate-500 mt-0.5">Engine: {sum.day_a.engine_id}</div>
            </div>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 overflow-x-auto">
            <h3 className="text-sm font-semibold mb-2">Solved Boundary Events &amp; Root Diagnostics ({transitions.length})</h3>
            <table className="w-full text-xs text-left">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-1.5 pr-2">Event Type</th>
                  <th className="py-1.5 pr-2">Ending Sector</th>
                  <th className="py-1.5 pr-2">Event Instant (IST)</th>
                  <th className="py-1.5 pr-2">Target (°)</th>
                  <th className="py-1.5 pr-2">Rate (°/d)</th>
                  <th className="py-1.5 pr-2">Residual (°)</th>
                  <th className="py-1.5">Brent Iters</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {transitions.map((ev: any) => (
                  <tr key={ev.event_id}>
                    <td className="py-1.5 pr-2 mono">{ev.event_type}</td>
                    <td className="py-1.5 pr-2 font-medium">{ev.sector_name} (#{ev.sector_index})</td>
                    <td className="py-1.5 pr-2 mono">{ev.ist_iso}</td>
                    <td className="py-1.5 pr-2 mono">{ev.target_deg.toFixed(2)}</td>
                    <td className="py-1.5 pr-2 mono">{ev.derivative_deg_per_day.toFixed(3)}</td>
                    <td className="py-1.5 pr-2 mono">{ev.residual_deg.toExponential(2)}</td>
                    <td className="py-1.5 mono">{ev.iterations}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
