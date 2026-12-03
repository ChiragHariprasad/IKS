const API_BASE = "";

async function request<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`HTTP ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<any>("/api/health"),
  getOverview: () => request<any>("/api/overview"),
  listProfiles: () => request<any[]>("/api/profiles"),
  getProfile: (id: string, version?: string) =>
    request<any>(version ? `/api/profiles/${id}/${version}` : `/api/profiles/${id}`),
  validateProfile: (payload: any) =>
    request<any>("/api/profiles/validate", { method: "POST", body: JSON.stringify(payload) }),
  createProfile: (payload: any) =>
    request<any>("/api/profiles", { method: "POST", body: JSON.stringify(payload) }),
  getCompatibilityGraph: () => request<any>("/api/compatibility-graph"),
  getSources: () => request<any>("/api/sources"),
  getEngines: () => request<any>("/api/engines"),
  getLocations: () => request<any[]>("/api/locations"),
  validateReconstruction: (payload: any) =>
    request<any>("/api/reconstruction/validate", { method: "POST", body: JSON.stringify(payload) }),
  runReconstruction: (payload: any) =>
    request<any>("/api/runs", { method: "POST", body: JSON.stringify(payload) }),
  listRuns: () => request<any[]>("/api/runs"),
  getRun: (id: string) => request<any>(`/api/runs/${id}`),
  getRunEvents: (id: string) => request<any[]>(`/api/runs/${id}/events`),
  analyzeDiscrepancy: (payload: any) =>
    request<any>("/api/discrepancies/analyze", { method: "POST", body: JSON.stringify(payload) }),
  listDiscrepancies: () => request<any[]>("/api/discrepancies"),
  runAttribution: (payload: any) =>
    request<any>("/api/attribution/runs", { method: "POST", body: JSON.stringify(payload) }),
  runUncertainty: (payload: any) =>
    request<any>("/api/uncertainty/runs", { method: "POST", body: JSON.stringify(payload) }),
  getVerificationSummary: () => request<any>("/api/verification/summary"),
  launchVerification: () => request<any>("/api/verification/runs", { method: "POST" }),
  getExperiments: () => request<any>("/api/experiments"),
  launchExperiment: (id: string) => request<any>(`/api/experiments/${id}/runs`, { method: "POST" }),
  getJob: (id: string) => request<any>(`/api/jobs/${id}`),
  getBenchmarks: () => request<any>("/api/benchmarks"),
  getExportsSummary: () => request<any>("/api/exports/summary"),
};
