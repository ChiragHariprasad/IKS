import React, { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  LayoutDashboard, GitCompare, Database, BookOpen, CalendarClock,
  GitBranch, Activity, ShieldCheck, FlaskConical, Archive, FileSpreadsheet, Settings,
  Sun, Moon, Search, Download,
} from "lucide-react";
import { api } from "../api/client";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/reconstruction", label: "Reconstruction Lab", icon: GitCompare },
  { to: "/profiles", label: "Profile Registry", icon: Database },
  { to: "/sources", label: "Source Library", icon: BookOpen },
  { to: "/events", label: "Event Explorer", icon: CalendarClock },
  { to: "/discrepancy", label: "Discrepancy Lab", icon: GitBranch },
  { to: "/uncertainty", label: "Uncertainty Lab", icon: Activity },
  { to: "/verification", label: "Verification Center", icon: ShieldCheck },
  { to: "/benchmark", label: "Benchmark Studio", icon: FlaskConical },
  { to: "/runs", label: "Run Archive", icon: Archive },
  { to: "/exports", label: "Research Exports", icon: FileSpreadsheet },
  { to: "/settings", label: "Data & Environment", icon: Settings },
];

export const LayoutShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [dark, setDark] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const navigate = useNavigate();

  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    refetchInterval: 30000,
  });

  const toggleDark = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
  };

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim().toLowerCase();
    if (!q) return;
    if (q.includes("arya") || q.includes("saura") || q.includes("imd")) navigate("/profiles");
    else if (q.includes("run-")) navigate("/runs");
    else if (q.includes("ev-") || q.includes("src-")) navigate("/sources");
    else navigate("/benchmark");
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#f8f7f4] dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Top Bar */}
      <header className="h-14 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-4 flex items-center justify-between gap-4 sticky top-0 z-30">
        <div className="flex items-center gap-3">
          <div className="w-2.5 h-7 rounded-sm bg-[#b45309]" />
          <div>
            <h1 className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">
              Pañcāṅga Research Workbench
            </h1>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Beyond Panchanga Calculation · Source-Grounded Verification &amp; Attribution
            </p>
          </div>
        </div>

        <div className="hidden md:flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
          <span className="px-2 py-1 rounded bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
            Dataset: Saka 1948 (2026–27) + Historical Anchors
          </span>
          <span className="px-2 py-1 rounded bg-teal-50 dark:bg-teal-950 text-teal-800 dark:text-teal-200 border border-teal-200 dark:border-teal-800 mono">
            {health ? `API OK · Py ${health.python_version}` : "Connecting..."}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <form onSubmit={handleGlobalSearch} className="relative">
            <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search profiles, EV-, RUN-..."
              className="pl-8 pr-3 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 focus:outline-none focus:ring-1 focus:ring-teal-700 w-44 lg:w-56"
            />
          </form>
          <button
            onClick={() => navigate("/exports")}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium rounded border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Manuscript & Evidence Exports"
          >
            <Download className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Exports</span>
          </button>
          <button
            onClick={toggleDark}
            className="p-1.5 rounded border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Toggle color theme"
          >
            {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-700" />}
          </button>
        </div>
      </header>

      {/* Main Split */}
      <div className="flex flex-1 min-h-0">
        <aside className="w-56 shrink-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-2.5 overflow-y-auto">
          <nav className="space-y-0.5" aria-label="Workbench navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 px-2.5 py-2 rounded text-xs font-medium transition-colors ${
                      isActive
                        ? "bg-teal-50 text-teal-900 border border-teal-200 dark:bg-teal-950 dark:text-teal-200 dark:border-teal-800"
                        : "text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                    }`
                  }
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>

          <div className="mt-6 p-2.5 rounded bg-amber-50/70 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-[11px] text-amber-900 dark:text-amber-200 leading-relaxed">
            <strong>Scientific Rule:</strong> A mismatch between two calendar profiles is a question to attribute, never an assumed defect.
          </div>
        </aside>

        <main className="flex-1 p-5 overflow-y-auto max-w-[1440px]">
          {children}
        </main>
      </div>
    </div>
  );
};
