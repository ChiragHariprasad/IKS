import React, { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";

export const UncertaintyLabPage: React.FC = () => {
  const { data: profiles = [] } = useQuery({ queryKey: ["profiles"], queryFn: api.listProfiles });
  const { data: locations = [] } = useQuery({ queryKey: ["locations"], queryFn: api.getLocations });
  const [profileId, setProfileId] = useState("imd_pac_variable_ayanamsa_de440_v1");
  const [dateIso, setDateIso] = useState("2026-03-22");
  const [locationId, setLocationId] = useState("IMD_Central_Station");
  const [coordSigma, setCoordSigma] = useState(1.0);
  const [pertSec, setPertSec] = useState(60.0);

  const mut = useMutation({ mutationFn: api.runUncertainty });
  const res = mut.data;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold">Uncertainty &amp; Boundary Sensitivity Lab</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Explicitly separates numerical tolerance bounds, JCGM 100:2008 GUM continuous input propagation, historical epistemic intervals, and discrete cultural convention scenarios.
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
          <label className="block font-medium mb-1">Coord Precision (± arcmin)</label>
          <input type="number" step="0.5" min="0.1" max="30" value={coordSigma} onChange={(e) => setCoordSigma(Number(e.target.value))} className="w-24 p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent" />
        </div>
        <div>
          <label className="block font-medium mb-1">Timestamp Sweep (± sec)</label>
          <input type="number" step="15" min="5" max="600" value={pertSec} onChange={(e) => setPertSec(Number(e.target.value))} className="w-24 p-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent" />
        </div>
        <button
          onClick={() => mut.mutate({ profile_id: profileId, date_iso: dateIso, location_id: locationId, coord_sigma_arcmin: coordSigma, perturbation_seconds: pertSec })}
          className="px-3 py-1.5 rounded bg-[#0f766e] text-white font-medium"
        >
          Run Sensitivity Analysis
        </button>
      </div>

      {res && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* GUM + Numerical + Interval */}
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3 text-xs">
              <h3 className="text-sm font-semibold">Continuous GUM, Numerical &amp; Epistemic Interval Bounds</h3>
              <div className="p-2.5 rounded border border-teal-200 bg-teal-50/50 dark:bg-teal-950/30">
                <div className="flex justify-between">
                  <span className="font-semibold">GUM Location Precision (±{coordSigma}')</span>
                  <StatusBadge status={res.gum_location_sensitivity.epistemic_type} />
                </div>
                <div className="mono mt-1">
                  1σ = {res.gum_location_sensitivity.half_width_seconds.toFixed(3)} s · 95% CI [{res.gum_location_sensitivity.lower_bound.toFixed(2)}, {res.gum_location_sensitivity.upper_bound.toFixed(2)}] s
                </div>
                <div className="text-slate-500 mt-0.5">{res.gum_location_sensitivity.notes}</div>
              </div>

              {(res.parameter_intervals || []).map((pi: any) => (
                <div key={pi.case_id} className="p-2.5 rounded border border-sky-200 bg-sky-50/50 dark:bg-sky-950/30">
                  <div className="flex justify-between">
                    <span className="font-semibold">Historical Parameter Interval ({pi.case_id})</span>
                    <StatusBadge status={pi.epistemic_type} />
                  </div>
                  <div className="mono mt-1">Range: [{pi.lower_bound.toFixed(2)}, {pi.upper_bound.toFixed(2)}] s</div>
                  <div className="text-slate-500 mt-0.5">{pi.notes}</div>
                </div>
              ))}

              <h4 className="font-semibold pt-1">Solver Tolerance Convergence Sweep (brentq)</h4>
              <table className="w-full text-left">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-1">Case</th>
                    <th className="py-1">Epistemic Type</th>
                    <th className="py-1">Bound (s)</th>
                    <th className="py-1">Diagnostics</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {(res.tolerance_sweeps || []).map((t: any) => (
                    <tr key={t.case_id}>
                      <td className="py-1 mono">{t.case_id}</td>
                      <td className="py-1">{t.epistemic_type}</td>
                      <td className="py-1 mono">{t.half_width_seconds.toExponential(2)}</td>
                      <td className="py-1 text-slate-500">{t.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Discrete Scenarios + Boundary Instability */}
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3 text-xs">
              <h3 className="text-sm font-semibold">Discrete Tradition / Convention Scenarios (Never Random Noise)</h3>
              <table className="w-full text-left">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-1">Scenario Branch</th>
                    <th className="py-1">Type</th>
                    <th className="py-1">Sunrise Delta (s)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {(res.discrete_scenarios || []).map((s: any) => (
                    <tr key={s.case_id}>
                      <td className="py-1.5 mono">{s.case_id}</td>
                      <td className="py-1.5"><StatusBadge status={s.epistemic_type} /></td>
                      <td className="py-1.5 mono">{s.nominal_value.toFixed(2)} s</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <h4 className="font-semibold pt-2">Boundary Proximity vs. Label Instability (±{pertSec}s)</h4>
              <table className="w-full text-left">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-1">Margin m(t) (°)</th>
                    <th className="py-1">Time to Bound (m)</th>
                    <th className="py-1">Instability Fraction B</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {(res.boundary_instability_curve || []).map((b: any, i: number) => (
                    <tr key={i}>
                      <td className="py-1 mono">{b.angular_margin_deg.toFixed(4)}°</td>
                      <td className="py-1 mono">{b.time_to_boundary_minutes.toFixed(1)} min</td>
                      <td className="py-1 mono font-semibold">{(b.label_instability_scenario_fraction * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
