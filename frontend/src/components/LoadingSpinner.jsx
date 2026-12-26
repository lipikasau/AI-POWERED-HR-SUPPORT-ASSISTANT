import React from "react";
import { Loader2 } from "lucide-react";

export default function LoadingSpinner({ size = "md", label = "" }) {
  const sizes = {
    sm: "h-4 w-4",
    md: "h-6 w-6",
    lg: "h-9 w-9",
  };
  return (
    <div className="flex flex-col items-center justify-center gap-2.5 text-slate-500">
      <Loader2 className={`${sizes[size] || sizes.md} animate-spin text-ibm-500`} />
      {label && <p className="text-sm font-medium">{label}</p>}
    </div>
  );
}
