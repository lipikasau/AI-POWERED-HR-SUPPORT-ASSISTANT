import React from "react";
import { Cloud, Cpu } from "lucide-react";

export default function ProviderBanner({ aiStatus, compact = false }) {
  if (!aiStatus) return null;
  const isLive = Boolean(aiStatus.ibm_connected && !aiStatus.is_mock);

  if (compact) {
    return (
      <span
        title={aiStatus.status_note || aiStatus.provider_label}
        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold ${
          isLive
            ? "border-emerald-200 bg-emerald-50 text-emerald-700"
            : "border-amber-200 bg-amber-50 text-amber-800"
        }`}
      >
        <span
          className={`h-1.5 w-1.5 rounded-full ${
            isLive ? "bg-emerald-500" : "bg-amber-500"
          }`}
        />
        {isLive ? aiStatus.provider_label : "Demo Mode (Mock AI)"}
      </span>
    );
  }

  return (
    <div
      className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${
        isLive
          ? "border-emerald-200 bg-emerald-50/80 text-emerald-900"
          : "border-amber-200 bg-amber-50/80 text-amber-900"
      }`}
    >
      {isLive ? (
        <Cloud className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
      ) : (
        <Cpu className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
      )}
      <div className="min-w-0 flex-1">
        <p className="font-semibold">
          {isLive ? aiStatus.provider_label : "Local Demo Mode — Mock AI Provider Active"}
        </p>
        <p className="mt-0.5 text-xs opacity-85">
          {aiStatus.status_note ||
            (isLive
              ? "Live IBM Watsonx integration is connected."
              : "IBM Watsonx is not currently connected. Answers are retrieved strictly from uploaded HR policy documents.")}
        </p>
      </div>
    </div>
  );
}
