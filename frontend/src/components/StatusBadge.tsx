import React from "react";
import { CheckCircle2, AlertTriangle, HelpCircle, XCircle, ShieldAlert } from "lucide-react";

const MAP: Record<string, { cls: string; icon: React.ReactNode; label: string }> = {
  documented: {
    cls: "bg-teal-50 text-teal-900 border-teal-300 dark:bg-teal-950 dark:text-teal-200 dark:border-teal-800",
    icon: <CheckCircle2 className="w-3.5 h-3.5" />,
    label: "documented",
  },
  complete: {
    cls: "bg-teal-50 text-teal-900 border-teal-300 dark:bg-teal-950 dark:text-teal-200 dark:border-teal-800",
    icon: <CheckCircle2 className="w-3.5 h-3.5" />,
    label: "complete",
  },
  aligned: {
    cls: "bg-teal-50 text-teal-900 border-teal-300 dark:bg-teal-950 dark:text-teal-200 dark:border-teal-800",
    icon: <CheckCircle2 className="w-3.5 h-3.5" />,
    label: "aligned",
  },
  inferred: {
    cls: "bg-sky-50 text-sky-900 border-sky-300 dark:bg-sky-950 dark:text-sky-200 dark:border-sky-800",
    icon: <HelpCircle className="w-3.5 h-3.5" />,
    label: "inferred",
  },
  complete_with_commentary: {
    cls: "bg-sky-50 text-sky-900 border-sky-300 dark:bg-sky-950 dark:text-sky-200 dark:border-sky-800",
    icon: <HelpCircle className="w-3.5 h-3.5" />,
    label: "complete (commentary)",
  },
  partially_aligned: {
    cls: "bg-amber-50 text-amber-900 border-amber-300 dark:bg-amber-950 dark:text-amber-200 dark:border-amber-800",
    icon: <AlertTriangle className="w-3.5 h-3.5" />,
    label: "partially aligned",
  },
  disputed: {
    cls: "bg-amber-50 text-amber-900 border-amber-300 dark:bg-amber-950 dark:text-amber-200 dark:border-amber-800",
    icon: <AlertTriangle className="w-3.5 h-3.5" />,
    label: "disputed",
  },
  complete_with_disputed_variant: {
    cls: "bg-amber-50 text-amber-900 border-amber-300 dark:bg-amber-950 dark:text-amber-200 dark:border-amber-800",
    icon: <AlertTriangle className="w-3.5 h-3.5" />,
    label: "complete (disputed variant)",
  },
  experimental_assumption: {
    cls: "bg-purple-50 text-purple-900 border-purple-300 dark:bg-purple-950 dark:text-purple-200 dark:border-purple-800",
    icon: <AlertTriangle className="w-3.5 h-3.5" />,
    label: "experimental assumption",
  },
  unresolved: {
    cls: "bg-rose-50 text-rose-900 border-rose-300 dark:bg-rose-950 dark:text-rose-200 dark:border-rose-800",
    icon: <ShieldAlert className="w-3.5 h-3.5" />,
    label: "unresolved",
  },
  partial_unresolved: {
    cls: "bg-rose-50 text-rose-900 border-rose-300 dark:bg-rose-950 dark:text-rose-200 dark:border-rose-800",
    icon: <ShieldAlert className="w-3.5 h-3.5" />,
    label: "partial (unresolved)",
  },
  not_comparable: {
    cls: "bg-rose-50 text-rose-900 border-rose-300 dark:bg-rose-950 dark:text-rose-200 dark:border-rose-800",
    icon: <XCircle className="w-3.5 h-3.5" />,
    label: "not comparable",
  },
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const cfg = MAP[status] ?? {
    cls: "bg-slate-100 text-slate-800 border-slate-300 dark:bg-slate-800 dark:text-slate-200",
    icon: <HelpCircle className="w-3.5 h-3.5" />,
    label: status.replace(/_/g, " "),
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 text-xs font-medium rounded border ${cfg.cls}`}>
      {cfg.icon}
      <span>{cfg.label}</span>
    </span>
  );
};
