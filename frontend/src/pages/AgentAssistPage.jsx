import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  ClipboardList,
  Edit3,
  FileText,
  Headphones,
  Lightbulb,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import Layout from "../components/Layout";
import LoadingSpinner from "../components/LoadingSpinner";
import DocumentModal from "../components/DocumentModal";
import ProviderBanner from "../components/ProviderBanner";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { adminAPI, agentAssistAPI } from "../services/api";

const ACTION_BADGES = {
  pending: "bg-slate-100 text-slate-600",
  accepted: "bg-emerald-50 text-emerald-700 border border-emerald-200",
  edited: "bg-ibm-50 text-ibm-700 border border-ibm-200",
  rejected: "bg-rose-50 text-rose-700 border border-rose-200",
};

export default function AgentAssistPage() {
  const { aiStatus, setAiStatus } = useAuth();
  const { showToast } = useToast();

  const [query, setQuery] = useState("");
  const [conversations, setConversations] = useState([]);
  const [selectedConvId, setSelectedConvId] = useState("");
  const [analyzing, setAnalyzing] = useState(false);

  const [activeSuggestion, setActiveSuggestion] = useState(null);
  const [retrievedChunks, setRetrievedChunks] = useState([]);
  const [editing, setEditing] = useState(false);
  const [editedText, setEditedText] = useState("");
  const [deciding, setDeciding] = useState(false);

  const [logs, setLogs] = useState([]);
  const [stats, setStats] = useState({ total: 0, accepted: 0, edited: 0, rejected: 0 });
  const [loadingLogs, setLoadingLogs] = useState(true);
  const [docModalId, setDocModalId] = useState(null);

  const fetchLogsAndConversations = async () => {
    setLoadingLogs(true);
    try {
      const [logsRes, convRes] = await Promise.all([
        agentAssistAPI.logs(),
        adminAPI.conversations(),
      ]);
      setLogs(logsRes.data.logs || []);
      setStats(logsRes.data.stats || { total: 0, accepted: 0, edited: 0, rejected: 0 });
      setConversations(convRes.data.conversations || []);
    } catch {
      showToast("Failed to load Agent Assist workspace.", "error");
    } finally {
      setLoadingLogs(false);
    }
  };

  useEffect(() => {
    fetchLogsAndConversations();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleAnalyze = async (e) => {
    e.preventDefault();
    if (!query.trim() && !selectedConvId) {
      showToast("Enter an employee query or choose a conversation to analyze.", "error");
      return;
    }
    setAnalyzing(true);
    setEditing(false);
    try {
      const { data } = await agentAssistAPI.analyze({
        query: query.trim(),
        conversation_id: selectedConvId ? Number(selectedConvId) : undefined,
      });
      if (data.provider_status) setAiStatus(data.provider_status);
      setActiveSuggestion(data.suggestion);
      setRetrievedChunks(data.retrieved_chunks || []);
      setEditedText(data.suggestion.suggested_response);
      showToast("Agent Assist suggestion generated!", "success");
      fetchLogsAndConversations();
    } catch (err) {
      showToast(err.response?.data?.error || "Failed to analyze query.", "error");
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDecision = async (action) => {
    if (!activeSuggestion) return;
    if (action === "edited" && editedText.trim().length < 5) {
      showToast("Edited reply must be at least 5 characters.", "error");
      return;
    }
    setDeciding(true);
    try {
      const { data } = await agentAssistAPI.decide(
        activeSuggestion.id,
        action,
        action === "edited" ? editedText.trim() : ""
      );
      setActiveSuggestion(data.suggestion);
      setEditing(false);
      showToast(`Suggestion marked as ${action}.`, "success");
      fetchLogsAndConversations();
    } catch (err) {
      showToast(err.response?.data?.error || "Failed to save agent decision.", "error");
    } finally {
      setDeciding(false);
    }
  };

  return (
    <Layout
      title="HR Agent Assist"
      subtitle="Internal HR agent copilot — distinct from the employee-facing chatbot"
    >
      <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex-1">
          <ProviderBanner aiStatus={aiStatus} />
        </div>
        <div className="inline-flex shrink-0 items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2.5 text-xs font-bold text-indigo-800">
          <Headphones className="h-4 w-4 text-indigo-600" />
          Internal HR Agent Console (Admin Only)
        </div>
      </div>

      {/* Adoption Mini-Stats */}
      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: "Total Suggestions", value: stats.total, color: "text-slate-900" },
          { label: "Accepted", value: stats.accepted, color: "text-emerald-600" },
          { label: "Edited", value: stats.edited, color: "text-ibm-600" },
          { label: "Rejected", value: stats.rejected, color: "text-rose-600" },
        ].map((item) => (
          <div key={item.label} className="card p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {item.label}
            </p>
            <p className={`mt-1 text-2xl font-bold ${item.color}`}>{item.value}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Input + Active Suggestion */}
        <div className="space-y-5 lg:col-span-7">
          <form onSubmit={handleAnalyze} className="card p-5 space-y-4">
            <div className="flex items-center gap-2">
              <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-base font-bold text-slate-900">Analyze Employee Inquiry</h2>
                <p className="text-xs text-slate-500">
                  Detect intent, pull grounded HR policy passages, draft a reply & recommend next actions.
                </p>
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                Link Existing Employee Conversation (Optional)
              </label>
              <select
                value={selectedConvId}
                onChange={(e) => setSelectedConvId(e.target.value)}
                className="input-field"
              >
                <option value="">-- Analyze standalone query --</option>
                {conversations.map((c) => (
                  <option key={c.id} value={c.id}>
                    #{c.id} • {c.user_name}: {c.title}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                Employee Query
              </label>
              <textarea
                rows={3}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Paste an employee question, e.g. 'I forgot to clock out yesterday and need leave next Friday...'"
                className="input-field resize-none"
              />
            </div>

            <button type="submit" disabled={analyzing} className="btn-primary">
              <Sparkles className="h-4 w-4" />
              {analyzing ? "Analyzing & Retrieving Policies..." : "Generate Agent Suggestion"}
            </button>
          </form>

          {/* Active Draft Card */}
          {activeSuggestion && (
            <div className="card p-5 space-y-4 border-ibm-200 animate-fade-in-up">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900">Suggested Agent Response</h3>
                  <p className="text-xs text-slate-500">
                    Intent:{" "}
                    <span className="font-semibold text-ibm-700">
                      {activeSuggestion.detected_intent.replace(/_/g, " ")}
                    </span>{" "}
                    • Confidence: {(activeSuggestion.confidence * 100).toFixed(0)}%
                  </p>
                </div>
                <span
                  className={`rounded-full px-3 py-1 text-xs font-bold capitalize ${
                    ACTION_BADGES[activeSuggestion.action_taken] || ACTION_BADGES.pending
                  }`}
                >
                  {activeSuggestion.action_taken}
                </span>
              </div>

              {/* Conversation Summary */}
              {activeSuggestion.summary && (
                <div className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-3.5">
                  <p className="mb-1 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-indigo-700">
                    <ClipboardList className="h-3.5 w-3.5" /> Conversation Summary
                  </p>
                  <p className="text-xs leading-relaxed text-indigo-950">
                    {activeSuggestion.summary}
                  </p>
                </div>
              )}

              {/* Draft / Editor */}
              {editing ? (
                <div className="space-y-2">
                  <textarea
                    rows={7}
                    value={editedText}
                    onChange={(e) => setEditedText(e.target.value)}
                    className="input-field font-sans text-sm"
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleDecision("edited")}
                      disabled={deciding}
                      className="btn-primary text-xs"
                    >
                      Save Edited Response
                    </button>
                    <button
                      onClick={() => setEditing(false)}
                      className="btn-secondary text-xs"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-800">
                    {activeSuggestion.action_taken === "edited" && activeSuggestion.final_response
                      ? activeSuggestion.final_response
                      : activeSuggestion.suggested_response}
                  </pre>
                </div>
              )}

              {/* Action Buttons */}
              {!editing && (
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => handleDecision("accepted")}
                    disabled={deciding}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-emerald-700"
                  >
                    <ThumbsUp className="h-3.5 w-3.5" /> Accept
                  </button>
                  <button
                    onClick={() => {
                      setEditedText(activeSuggestion.final_response || activeSuggestion.suggested_response);
                      setEditing(true);
                    }}
                    disabled={deciding}
                    className="btn-secondary px-3.5 py-2 text-xs"
                  >
                    <Edit3 className="h-3.5 w-3.5 text-ibm-600" /> Edit & Approve
                  </button>
                  <button
                    onClick={() => handleDecision("rejected")}
                    disabled={deciding}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-100"
                  >
                    <ThumbsDown className="h-3.5 w-3.5" /> Reject
                  </button>
                </div>
              )}

              {/* Next Best Actions */}
              {activeSuggestion.next_best_actions?.length > 0 && (
                <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-amber-800">
                    <Lightbulb className="h-3.5 w-3.5" /> Recommended Next Best Actions
                  </p>
                  <ul className="space-y-1.5 text-xs text-amber-950">
                    {activeSuggestion.next_best_actions.map((step, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                        <span>{step}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right: Retrieved Sources + Audit History */}
        <div className="space-y-5 lg:col-span-5">
          {retrievedChunks.length > 0 && (
            <div className="card p-5">
              <h3 className="mb-3 text-sm font-bold text-slate-900">
                Retrieved Policy Evidence (Hybrid Vector Search)
              </h3>
              <div className="space-y-3">
                {retrievedChunks.map((chunk) => (
                  <div
                    key={chunk.chunk_id}
                    className="rounded-xl border border-slate-200 bg-surface-bg p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <button
                        onClick={() => setDocModalId(chunk.document_id)}
                        className="inline-flex items-center gap-1 truncate text-xs font-bold text-ibm-700 hover:underline"
                      >
                        <FileText className="h-3.5 w-3.5 shrink-0" />
                        <span className="truncate">{chunk.filename}</span>
                      </button>
                      <span className="shrink-0 rounded bg-white px-2 py-0.5 text-[10px] font-bold text-slate-600 ring-1 ring-slate-200">
                        {(chunk.score * 100).toFixed(0)}% match
                      </span>
                    </div>
                    <p className="mt-1.5 line-clamp-3 text-[11px] leading-relaxed text-slate-600">
                      {chunk.content}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="card p-5">
            <h3 className="mb-3 text-sm font-bold text-slate-900">Recent Agent Assist Reviews</h3>
            {loadingLogs ? (
              <div className="py-8">
                <LoadingSpinner size="sm" />
              </div>
            ) : logs.length === 0 ? (
              <p className="py-6 text-center text-xs text-slate-400">
                No Agent Assist suggestions yet. Run your first analysis on the left.
              </p>
            ) : (
              <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                {logs.map((log) => (
                  <button
                    key={log.id}
                    onClick={() => {
                      setActiveSuggestion(log);
                      setEditing(false);
                    }}
                    className="w-full rounded-xl border border-slate-100 p-3 text-left transition hover:border-ibm-200 hover:bg-ibm-50/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-slate-900">
                        {log.employee_query}
                      </p>
                      <span
                        className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold capitalize ${
                          ACTION_BADGES[log.action_taken] || ACTION_BADGES.pending
                        }`}
                      >
                        {log.action_taken}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {log.detected_intent.replace(/_/g, " ")} • {log.agent_name}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      <DocumentModal
        open={Boolean(docModalId)}
        documentId={docModalId}
        onClose={() => setDocModalId(null)}
      />
    </Layout>
  );
}
