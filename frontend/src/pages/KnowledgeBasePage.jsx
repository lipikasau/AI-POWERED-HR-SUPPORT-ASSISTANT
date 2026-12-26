import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  Eye,
  FileText,
  FileUp,
  Info,
  Layers,
  Loader2,
  Lock,
  Search,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import Layout from "../components/Layout";
import LoadingSpinner from "../components/LoadingSpinner";
import ConfirmModal from "../components/ConfirmModal";
import DocumentModal from "../components/DocumentModal";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { documentsAPI } from "../services/api";

const UPLOAD_CATEGORIES = [
  "Leave & Attendance",
  "Payroll & Benefits",
  "Company Rules & WFH",
  "Holidays & Onboarding",
  "Documentation",
  "General",
];

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024;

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

export default function KnowledgeBasePage() {
  const { isAdmin } = useAuth();
  const { showToast } = useToast();

  const [documents, setDocuments] = useState([]);
  const [categories, setCategories] = useState([]);
  const [embeddingStatus, setEmbeddingStatus] = useState(null);
  const [showTechInfo, setShowTechInfo] = useState(false);

  const [selectedCategory, setSelectedCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const [viewDocId, setViewDocId] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  // Upload state with real progress & stage status
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadCategory, setUploadCategory] = useState("General");
  const [uploadStage, setUploadStage] = useState("idle"); // idle | uploading | processing | success | error
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState("");

  const fetchDocuments = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await documentsAPI.list({
        search: search.trim() || undefined,
        category: selectedCategory !== "All" ? selectedCategory : undefined,
      });
      setDocuments(data.documents || []);
      setCategories(data.categories || []);
      if (data.embedding_status) setEmbeddingStatus(data.embedding_status);
    } catch {
      showToast("Failed to load HR policy documents.", "error");
    } finally {
      setLoading(false);
    }
  }, [search, selectedCategory, showToast]);

  useEffect(() => {
    const timer = setTimeout(fetchDocuments, 220);
    return () => clearTimeout(timer);
  }, [fetchDocuments]);

  const resetUploadModal = () => {
    setUploadFile(null);
    setUploadCategory("General");
    setUploadStage("idle");
    setUploadProgress(0);
    setUploadError("");
  };

  const openUploadModal = () => {
    resetUploadModal();
    setUploadOpen(true);
  };

  const handleFileChange = (file) => {
    setUploadError("");
    setUploadStage("idle");
    setUploadProgress(0);
    if (!file) {
      setUploadFile(null);
      return;
    }
    const ext = file.name.split(".").pop()?.toLowerCase();
    if (!["pdf", "txt"].includes(ext)) {
      setUploadError("Invalid file format. Only PDF (.pdf) and Text (.txt) files are supported.");
      setUploadFile(null);
      return;
    }
    if (file.size === 0) {
      setUploadError("The selected file is empty.");
      setUploadFile(null);
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setUploadError("File exceeds the 10 MB upload limit.");
      setUploadFile(null);
      return;
    }
    setUploadFile(file);
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!uploadFile) {
      setUploadError("Please select a PDF or TXT file before uploading.");
      return;
    }
    setUploadError("");
    setUploadStage("uploading");
    setUploadProgress(0);

    try {
      const formData = new FormData();
      formData.append("file", uploadFile);
      formData.append("category", uploadCategory);

      await documentsAPI.upload(formData, (evt) => {
        if (evt.total) {
          const pct = Math.min(100, Math.round((evt.loaded * 100) / evt.total));
          setUploadProgress(pct);
          if (pct >= 100) {
            setUploadStage("processing");
          }
        }
      });

      setUploadProgress(100);
      setUploadStage("success");
      showToast("Document uploaded, chunked, and indexed successfully!", "success");
      await fetchDocuments();
      setTimeout(() => {
        setUploadOpen(false);
        resetUploadModal();
      }, 900);
    } catch (err) {
      const msg = err.response?.data?.error || "Failed to upload and process document.";
      setUploadStage("error");
      setUploadError(msg);
      showToast(msg, "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await documentsAPI.delete(deleteTarget.id);
      showToast(`Deleted "${deleteTarget.filename}".`, "success");
      setDeleteTarget(null);
      await fetchDocuments();
    } catch (err) {
      showToast(err.response?.data?.error || "Failed to delete document.", "error");
    } finally {
      setDeleting(false);
    }
  };

  const clearFilters = () => {
    setSearch("");
    setSelectedCategory("All");
  };

  const hasActiveFilters = Boolean(search.trim()) || selectedCategory !== "All";
  const allCategories = ["All", ...categories];
  const isBusyUploading = uploadStage === "uploading" || uploadStage === "processing";

  return (
    <Layout
      title="HR Knowledge Base"
      subtitle="Search, inspect, and manage policy documents indexed for AI retrieval"
    >
      {/* Toolbar */}
      <div className="card mb-6 p-4 sm:p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative flex-1 max-w-md">
            <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search documents or policy keywords..."
              className="input-field pl-10 pr-9"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label="Clear search"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {isAdmin ? (
            <button onClick={openUploadModal} className="btn-primary shrink-0">
              <Upload className="h-4 w-4" />
              Upload PDF / TXT
            </button>
          ) : (
            <span className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-500">
              <Lock className="h-3.5 w-3.5 text-slate-400" />
              Read-only access
            </span>
          )}
        </div>

        {/* Category Filters & Subtle Indexing Info */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {allCategories.map((cat) => (
              <button
                key={cat}
                onClick={() => setSelectedCategory(cat)}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                  selectedCategory === cat
                    ? "bg-ibm-500 text-white shadow-sm"
                    : "border border-slate-200 bg-white text-slate-600 hover:border-ibm-200 hover:bg-ibm-50"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          {embeddingStatus && (
            <div className="relative">
              <button
                type="button"
                onClick={() => setShowTechInfo((prev) => !prev)}
                className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
                aria-expanded={showTechInfo}
              >
                <Info className="h-3.5 w-3.5" />
                <span>Indexing details</span>
              </button>
              {showTechInfo && (
                <div className="absolute right-0 z-20 mt-1.5 w-72 rounded-xl border border-slate-200 bg-white p-3.5 text-left shadow-elevated animate-fade-in-up">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-[11px] font-bold text-slate-800">Search Index Details</p>
                    <button
                      type="button"
                      onClick={() => setShowTechInfo(false)}
                      className="text-slate-400 hover:text-slate-600"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <p className="mt-1 text-[11px] font-medium text-ibm-700">
                    {embeddingStatus.label}
                  </p>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                    {embeddingStatus.note || embeddingStatus.vector_store}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Results Count Row */}
      {!loading && (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 px-0.5 text-xs text-slate-500">
          <span>
            Showing <strong className="font-semibold text-slate-700">{documents.length}</strong>{" "}
            {documents.length === 1 ? "document" : "documents"}
            {selectedCategory !== "All" && (
              <>
                {" "}
                in <strong className="font-semibold text-slate-700">{selectedCategory}</strong>
              </>
            )}
            {search.trim() && (
              <>
                {" "}
                matching "<strong className="font-semibold text-slate-700">{search.trim()}</strong>"
              </>
            )}
          </span>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={clearFilters}
              className="font-semibold text-ibm-600 hover:underline"
            >
              Clear filters
            </button>
          )}
        </div>
      )}

      {/* Document Grid */}
      {loading ? (
        <div className="flex h-64 items-center justify-center">
          <LoadingSpinner size="lg" label="Loading knowledge base..." />
        </div>
      ) : documents.length === 0 ? (
        <div className="card flex flex-col items-center justify-center px-6 py-16 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
            <Search className="h-6 w-6" />
          </div>
          <h3 className="mt-4 text-base font-bold text-slate-800">
            {hasActiveFilters ? "No matching documents found" : "No documents in the knowledge base"}
          </h3>
          <p className="mt-1.5 max-w-md text-sm text-slate-500">
            {hasActiveFilters
              ? `We couldn't find any documents${
                  search.trim() ? ` matching "${search.trim()}"` : ""
                }${
                  selectedCategory !== "All" ? ` in "${selectedCategory}"` : ""
                }. Try different keywords or reset your filters.`
              : isAdmin
              ? "Upload a PDF or TXT policy document to start indexing answers for the AI assistant."
              : "HR administrators have not uploaded any policy documents yet."}
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2.5">
            {hasActiveFilters && (
              <button onClick={clearFilters} className="btn-secondary text-xs">
                Clear Search & Filters
              </button>
            )}
            {isAdmin && (
              <button onClick={openUploadModal} className="btn-primary text-xs">
                <Upload className="h-3.5 w-3.5" />
                Upload Document
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {documents.map((doc) => (
            <article
              key={doc.id}
              className="card group flex h-full flex-col p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-ibm-200 hover:shadow-elevated"
            >
              {/* Header Row */}
              <div className="flex items-start justify-between gap-2">
                <div
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl transition-transform duration-200 group-hover:scale-105 ${
                    doc.file_type === "pdf"
                      ? "bg-rose-50 text-rose-600"
                      : "bg-ibm-50 text-ibm-600"
                  }`}
                >
                  <FileText className="h-5 w-5" />
                </div>
                <div className="flex flex-wrap items-center justify-end gap-1.5">
                  <span
                    className={`rounded-md px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${fileTypeBadgeClasses(
                      doc.file_type
                    )}`}
                  >
                    {doc.file_type}
                  </span>
                  {doc.is_demo && (
                    <span className="rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-700 ring-1 ring-amber-200/80">
                      Demo
                    </span>
                  )}
                </div>
              </div>

              {/* Title & Meta */}
              <h3
                className="mt-3.5 truncate text-sm font-bold text-slate-900 transition-colors group-hover:text-ibm-700"
                title={doc.filename}
              >
                {doc.filename}
              </h3>

              <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-500">
                <span className="inline-flex items-center gap-1">
                  <Layers className="h-3 w-3 shrink-0 text-slate-400" />
                  {doc.category}
                </span>
                <span className="inline-flex items-center gap-1">
                  <Calendar className="h-3 w-3 shrink-0 text-slate-400" />
                  {new Date(doc.upload_date).toLocaleDateString()}
                </span>
              </div>

              {/* Substantive Content Preview */}
              <p className="mt-3 line-clamp-3 min-h-[3.75rem] flex-1 text-xs leading-relaxed text-slate-600">
                {doc.preview || "No preview text available."}
              </p>

              {/* Real Extracted Section Chips */}
              <div className="mt-3 flex min-h-[1.5rem] flex-wrap gap-1.5">
                {(doc.topics || []).slice(0, 2).map((topic) => (
                  <span
                    key={topic}
                    className="max-w-[160px] truncate rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600"
                    title={topic}
                  >
                    {topic}
                  </span>
                ))}
              </div>

              {/* Pinned Card Footer */}
              <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
                <span className="text-[11px] text-slate-400">
                  {formatBytes(doc.file_size)} • {doc.chunk_count} chunks
                </span>
                <div className="flex shrink-0 items-center gap-1.5">
                  <button
                    onClick={() => setViewDocId(doc.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-ibm-50 px-3 py-1.5 text-xs font-semibold text-ibm-700 transition hover:bg-ibm-100"
                  >
                    <Eye className="h-3.5 w-3.5" /> View
                  </button>
                  {isAdmin && (
                    <button
                      onClick={() => setDeleteTarget(doc)}
                      className="inline-flex items-center rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
                      title="Delete document"
                      aria-label={`Delete ${doc.filename}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Admin Upload Modal with Real Progress & Processing Feedback */}
      {uploadOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-sm"
          onClick={() => {
            if (!isBusyUploading) setUploadOpen(false);
          }}
        >
          <div
            className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-elevated animate-fade-in-up"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
              <div className="flex items-center gap-2.5">
                <div className="rounded-lg bg-ibm-50 p-2 text-ibm-600">
                  <FileUp className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-900">Upload HR Document</h3>
                  <p className="text-xs text-slate-500">
                    PDF or TXT files up to 10 MB • Duplicate detection enabled
                  </p>
                </div>
              </div>
              <button
                onClick={() => setUploadOpen(false)}
                disabled={isBusyUploading}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 disabled:opacity-40"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleUploadSubmit} className="space-y-4 p-6">
              {uploadError && (
                <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{uploadError}</span>
                </div>
              )}

              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Category
                </label>
                <select
                  value={uploadCategory}
                  onChange={(e) => setUploadCategory(e.target.value)}
                  disabled={isBusyUploading}
                  className="input-field disabled:opacity-60"
                >
                  {UPLOAD_CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Select Document (.pdf or .txt)
                </label>
                <label
                  className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-7 text-center transition ${
                    isBusyUploading
                      ? "cursor-not-allowed border-slate-200 bg-slate-50 opacity-70"
                      : "cursor-pointer border-slate-300 bg-slate-50 hover:border-ibm-400 hover:bg-ibm-50/40"
                  }`}
                >
                  <Upload className="h-7 w-7 text-ibm-500" />
                  <p className="mt-2 text-sm font-semibold text-slate-700">
                    {uploadFile ? uploadFile.name : "Click to choose a PDF or TXT file"}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {uploadFile
                      ? `${formatBytes(uploadFile.size)} • Ready to upload and index`
                      : "Text will be extracted, deduplicated, chunked, and indexed automatically"}
                  </p>
                  <input
                    type="file"
                    accept=".pdf,.txt"
                    disabled={isBusyUploading}
                    className="hidden"
                    onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
                  />
                </label>
              </div>

              {/* Upload Progress & Processing Status Bar */}
              {uploadStage !== "idle" && uploadStage !== "error" && (
                <div className="space-y-2 rounded-xl border border-ibm-100 bg-ibm-50/50 p-3.5">
                  <div className="flex items-center justify-between text-xs font-semibold">
                    <span className="inline-flex items-center gap-1.5 text-ibm-700">
                      {uploadStage === "success" ? (
                        <>
                          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                          <span className="text-emerald-700">
                            Document extracted & indexed successfully
                          </span>
                        </>
                      ) : uploadStage === "processing" ? (
                        <>
                          <Loader2 className="h-4 w-4 animate-spin" />
                          Extracting text, chunking & generating embeddings...
                        </>
                      ) : (
                        <>
                          <Loader2 className="h-4 w-4 animate-spin" />
                          Uploading file...
                        </>
                      )}
                    </span>
                    <span className="font-mono text-ibm-700">{uploadProgress}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-ibm-100">
                    <div
                      className={`h-full rounded-full transition-all duration-200 ${
                        uploadStage === "success" ? "bg-emerald-500" : "bg-ibm-500"
                      }`}
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                </div>
              )}

              <div className="flex items-center justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setUploadOpen(false)}
                  disabled={isBusyUploading}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isBusyUploading || !uploadFile || uploadStage === "success"}
                  className="btn-primary"
                >
                  {uploadStage === "uploading"
                    ? `Uploading ${uploadProgress}%`
                    : uploadStage === "processing"
                    ? "Processing..."
                    : uploadStage === "success"
                    ? "Done"
                    : "Upload & Index"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <DocumentModal
        open={Boolean(viewDocId)}
        documentId={viewDocId}
        onClose={() => setViewDocId(null)}
      />

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Policy Document?"
        message={`Are you sure you want to delete "${deleteTarget?.filename}"? Its indexed text chunks and embeddings will also be removed from chatbot search.`}
        confirmLabel="Delete Document"
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </Layout>
  );
}
