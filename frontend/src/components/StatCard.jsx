import React from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight } from "lucide-react";

export default function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  accent = "blue",
  to = null,
}) {
  const accents = {
    blue: "bg-ibm-50 text-ibm-600",
    emerald: "bg-emerald-50 text-emerald-600",
    amber: "bg-amber-50 text-amber-600",
    indigo: "bg-indigo-50 text-indigo-600",
    rose: "bg-rose-50 text-rose-600",
  };

  const inner = (
    <>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{title}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900">{value}</p>
          {subtitle && (
            <div className="mt-1 flex items-center gap-1 text-xs text-slate-500">
              <span>{subtitle}</span>
              {to && (
                <ArrowUpRight className="h-3.5 w-3.5 shrink-0 text-slate-400 opacity-0 transition-all duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-ibm-600 group-hover:opacity-100" />
              )}
            </div>
          )}
        </div>
        {Icon && (
          <div
            className={`shrink-0 rounded-xl p-3 transition-transform duration-200 group-hover:scale-105 ${
              accents[accent] || accents.blue
            }`}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
    </>
  );

  const baseClasses =
    "card group block h-full p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-ibm-200 hover:shadow-elevated";

  if (to) {
    return (
      <Link
        to={to}
        className={`${baseClasses} cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-ibm-500/40`}
      >
        {inner}
      </Link>
    );
  }

  return <div className={baseClasses}>{inner}</div>;
}
