import React, { useEffect, useMemo, useState } from "react";
import {
  Calendar,
  Check,
  Copy,
  Database,
  FileText,
  HardDrive,
  Hash,
  Layers,
  Search,
  Type,
  X,
} from "lucide-react";
import { documentsAPI } from "../services/api";
import LoadingSpinner from "./LoadingSpinner";

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function fileTypeBadgeClasses(fileType) {
  if ((fileType || "").toLowerCase() === "pdf") {
    return "bg-rose-50 text-rose-700 ring-1 ring-rose-200/80";
  }
  return "bg-sky-50 text-sky-700 ring-1 ring-sky-200/80";
}

export default function DocumentModal({ documentId, open, onClose }) {
  const [doc, setDoc] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [textFilter, setTextFilter] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!open || !documentId) return;
    let active = true;
    setLoading(true);
    setError("");
    setTextFilter("");
    setCopied(false);
    documentsAPI
      .get(documentId)
      .then(({ data }) => {
        if (active) setDoc(data.document);
      })
      .catch((err) => {
        if (active) setError(err.response?.data?.error || "Failed to load document.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open, documentId]);

  const filteredLines = useMemo(() => {
    if (!doc?.extracted_text) return [];
    const term = textFilter.trim().toLowerCase();
    const lines = doc.extracted_text.split("\n");
    if (!term) return lines;
    return lines.filter((line) => line.toLowerCase().includes(term));
  }, [doc, textFilter]);

  const handleCopyText = async () => {
    if (!doc?.extracted_text) return;
    try {
      await navigator.clipboard.writeText(doc.extracted_text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback no-op
    }
  };

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-elevated animate-fade-in-up"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-6 py-4">
          <div className="flex min-w-0 items-start gap-3">
            <div className="mt-0.5 rounded-xl bg-ibm-50 p-2.5 text-ibm-600 shrink-0">
              <FileText className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="truncate text-base font-bold text-slate-900">
                  {doc?.filename || "Document Details"}
                </h3>
                {doc?.file_type && (
                  <span
                    className={`rounded-md px-2 py-0.5 text-[10px] font-bold uppercase ${fileTypeBadgeClasses(
                      doc.file_type
                    )}`}
                  >
                    {doc.file_type}
                  </span>
                )}
                {doc?.is_demo && (
                  <span className="rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase text-amber-700 ring-1 ring-amber-200/80">
                    Demo Data
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                Indexed HR policy metadata and extracted text
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
            aria-label="Close document details"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {loading && (
            <div className="py-14">
              <LoadingSpinner label="Loading document metadata and extracted text..." />
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}

          {!loading && !error && doc && (
            <>
              {/* Metadata Grid */}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <Layers className="h-3 w-3" /> Category
                  </p>
                  <p className="mt-1 text-xs font-semibold text-slate-800 break-words">
                    {doc.category}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <Calendar className="h-3 w-3" /> Uploaded
                  </p>
                  <p className="mt-1 text-xs font-semibold text-slate-800">
                    {doc.upload_date ? new Date(doc.upload_date).toLocaleDateString() : "N/A"}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <HardDrive className="h-3 w-3" /> File Size
                  </p>
                  <p className="mt-1 text-xs font-semibold text-slate-800">
                    {formatBytes(doc.file_size)}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <Type className="h-3 w-3" /> Words
                  </p>
                  <p className="mt-1 text-xs font-semibold text-slate-800">
                    {(doc.word_count ?? 0).toLocaleString()}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <Database className="h-3 w-3" /> Indexed Chunks
                  </p>
                  <p className="mt-1 text-xs font-semibold text-ibm-700">
                    {doc.chunk_count ?? 0}{" "}
                    <span className="font-normal text-slate-500">
                      {doc.has_embeddings ? "(embedded)" : ""}
                    </span>
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <Hash className="h-3 w-3" /> Digest
                  </p>
                  <p
                    className="mt-1 truncate font-mono text-[11px] font-semibold text-slate-700"
                    title={doc.content_hash || "N/A"}
                  >
                    {doc.content_hash ? `${doc.content_hash.slice(0, 10)}…` : "N/A"}
                  </p>
                </div>
              </div>

              {/* Topics / Sections Detected */}
              {doc.topics?.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-semibold text-slate-400">Sections:</span>
                  {doc.topics.map((topic) => (
                    <span
                      key={topic}
                      className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-600"
                    >
                      {topic}
                    </span>
                  ))}
                </div>
              )}

              {/* Extracted Text Toolbar */}
              <div className="space-y-2.5">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Extracted Text
                  </h4>
                  <div className="flex items-center gap-2">
                    <div className="relative">
                      <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={textFilter}
                        onChange={(e) => setTextFilter(e.target.value)}
                        placeholder="Find inside document..."
                        className="rounded-lg border border-slate-200 bg-white py-1.5 pl-8 pr-3 text-xs text-slate-700 placeholder-slate-400 focus:border-ibm-500 focus:outline-none focus:ring-2 focus:ring-ibm-500/15"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={handleCopyText}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-50"
                    >
                      {copied ? (
                        <>
                          <Check className="h-3.5 w-3.5 text-emerald-600" />
                          <span className="text-emerald-700">Copied</span>
                        </>
                      ) : (
                        <>
                          <Copy className="h-3.5 w-3.5" />
                          Copy Text
                        </>
                      )}
                    </button>
                  </div>
                </div>

                <div className="max-h-[42vh] overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 p-5">
                  {filteredLines.length === 0 ? (
                    <p className="py-6 text-center text-xs text-slate-400">
                      No lines match "{textFilter}".
                    </p>
                  ) : (
                    <pre className="whitespace-pre-wrap break-words font-sans text-sm leading-relaxed text-slate-700">
                      {filteredLines.join("\n")}
                    </pre>
                  )}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50/50 px-6 py-3.5">
          <p className="text-[11px] text-slate-400">
            {doc?.upload_date
              ? `Indexed on ${new Date(doc.upload_date).toLocaleString()}`
              : ""}
          </p>
          <button onClick={onClose} className="btn-secondary">
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
