import React, { useEffect, useState } from "react";
import {
  Bell,
  CheckCircle2,
  Cpu,
  Play,
  Workflow,
} from "lucide-react";
import Layout from "../components/Layout";
import LoadingSpinner from "../components/LoadingSpinner";
import { useToast } from "../context/ToastContext";
import { workflowsAPI } from "../services/api";

export default function WorkflowsPage() {
  const { showToast } = useToast();
  const [status, setStatus] = useState(null);
  const [executions, setExecutions] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);

  const [query, setQuery] = useState("");
  const [autoCreate, setAutoCreate] = useState(true);
  const [running, setRunning] = useState(false);
  const [latestRun, setLatestRun] = useState(null);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [execRes, notifRes] = await Promise.all([
        workflowsAPI.executions(),
        workflowsAPI.notifications(),
      ]);
      setExecutions(execRes.data.executions || []);
      setStatus(execRes.data.orchestrate_status || null);
      setNotifications(notifRes.data.notifications || []);
    } catch {
      showToast("Failed to load workflow logs.", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRunWorkflow = async (e) => {
    e.preventDefault();
    if (!query.trim()) {
      showToast("Please enter an HR query to run through the workflow.", "error");
      return;
    }
    setRunning(true);
    try {
      const { data } = await workflowsAPI.runHrQuery(query.trim(), autoCreate);
      setLatestRun(data.execution);
      setStatus(data.orchestrate_status);
      showToast(
        data.ticket
          ? `Workflow completed & created ticket ${data.ticket.ticket_number}!`
          : `Workflow ${data.execution.run_id} completed (${data.execution.outcome}).`,
        "success"
      );
      setQuery("");
      loadAll();
    } catch (err) {
      showToast(err.response?.data?.error || "Workflow execution failed.", "error");
    } finally {
      setRunning(false);
    }
  };

  const handleMarkRead = async (id) => {
    try {
      await workflowsAPI.markRead(id);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    } catch {
      showToast("Failed to update notification.", "error");
    }
  };

  return (
    <Layout
      title="HR Automation Workflows"
      subtitle="IBM watsonx Orchestrate-compatible end-to-end HR triage & ticket automation"
    >
      {/* Honest Adapter Status Banner */}
      {status && (
        <div
          className={`mb-6 flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${
            status.live_connected && !status.is_mock
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-amber-200 bg-amber-50 text-amber-900"
          }`}
        >
          <Cpu className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">{status.adapter_label}</p>
            <p className="mt-0.5 text-xs opacity-90">{status.status_note}</p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Test & Run Workflow */}
        <div className="space-y-5 lg:col-span-7">
          <form onSubmit={handleRunWorkflow} className="card p-6 space-y-4">
            <div className="flex items-center gap-2.5">
              <div className="rounded-lg bg-ibm-50 p-2 text-ibm-600">
                <Workflow className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Run HR Support Automation Flow
                </h2>
                <p className="text-xs text-slate-500">
                  Query → Intent Triage → Vector KB Search → Decision → Ticket + Auto-Assign → Notify HR
                </p>
              </div>
            </div>

            <textarea
              rows={3}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Try: 'How many casual leaves can I take?' or an uncovered query like 'Urgent missing bonus adjustment for Q4'"
              className="input-field resize-none"
            />

            <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={autoCreate}
                onChange={(e) => setAutoCreate(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-ibm-500 focus:ring-ibm-500"
              />
              Automatically create ticket, assign HR admin & notify when KB answer is missing
            </label>

            <button type="submit" disabled={running} className="btn-primary">
              <Play className="h-4 w-4" />
              {running ? "Running Workflow..." : "Execute Workflow"}
            </button>
          </form>

          {/* Latest Step-by-Step Pipeline Trace */}
          {latestRun && (
            <div className="card p-6 animate-fade-in-up">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    Execution Trace: <span className="font-mono text-ibm-600">{latestRun.run_id}</span>
                  </h3>
                  <p className="text-xs text-slate-500">
                    Outcome: <strong className="capitalize">{latestRun.outcome.replace(/_/g, " ")}</strong>
                    {latestRun.is_mock && " • Simulated via MockOrchestrateAdapter"}
                  </p>
                </div>
              </div>
              <div className="space-y-3 border-l-2 border-ibm-100 pl-4">
                {(latestRun.steps || []).map((st) => (
                  <div key={st.step} className="relative">
                    <span className="absolute -left-[22px] top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-ibm-500 text-[9px] font-bold text-white ring-4 ring-white">
                      {st.step}
                    </span>
                    <p className="text-xs font-bold text-slate-900">{st.name}</p>
                    <p className="mt-0.5 text-xs text-slate-600">{st.detail}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Recent Executions Table */}
          <div className="card overflow-hidden">
            <div className="border-b border-slate-100 px-6 py-4">
              <h3 className="text-base font-bold text-slate-900">Workflow Execution History</h3>
            </div>
            {loading ? (
              <div className="py-12">
                <LoadingSpinner />
              </div>
            ) : executions.length === 0 ? (
              <p className="py-10 text-center text-xs text-slate-400">
                No workflow runs logged yet.
              </p>
            ) : (
              <div className="divide-y divide-slate-100">
                {executions.map((ex) => (
                  <button
                    key={ex.id}
                    onClick={() => setLatestRun(ex)}
                    className="flex w-full items-start justify-between gap-3 px-6 py-3.5 text-left transition hover:bg-surface-bg"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="flex items-center gap-2 text-xs font-bold text-slate-900">
                        <span className="font-mono text-ibm-600">{ex.run_id}</span>
                        {ex.ticket_number && (
                          <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                            {ex.ticket_number}
                          </span>
                        )}
                      </p>
                      <p className="mt-0.5 truncate text-xs text-slate-600">{ex.input_query}</p>
                    </div>
                    <span className="shrink-0 rounded-full bg-ibm-50 px-2.5 py-0.5 text-[10px] font-bold capitalize text-ibm-700">
                      {ex.outcome.replace(/_/g, " ")}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* HR Notification Inbox */}
        <div className="lg:col-span-5">
          <div className="card p-5">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
                <Bell className="h-4 w-4 text-ibm-600" /> HR Team Notifications
              </h3>
              <span className="rounded-full bg-ibm-50 px-2.5 py-0.5 text-xs font-bold text-ibm-700">
                {notifications.filter((n) => !n.is_read).length} unread
              </span>
            </div>

            {notifications.length === 0 ? (
              <p className="py-10 text-center text-xs text-slate-400">
                No escalated HR notifications yet.
              </p>
            ) : (
              <div className="space-y-3 max-h-[560px] overflow-y-auto pr-1">
                {notifications.map((n) => (
                  <div
                    key={n.id}
                    className={`rounded-xl border p-3.5 transition ${
                      n.is_read
                        ? "border-slate-100 bg-slate-50/70"
                        : "border-ibm-200 bg-ibm-50/50"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-xs font-bold text-slate-900">{n.title}</p>
                      {!n.is_read && (
                        <button
                          onClick={() => handleMarkRead(n.id)}
                          className="shrink-0 text-[11px] font-semibold text-ibm-600 hover:underline"
                        >
                          Mark read
                        </button>
                      )}
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600">{n.message}</p>
                    <p className="mt-2 flex items-center gap-1.5 text-[10px] text-slate-400">
                      <CheckCircle2 className="h-3 w-3 text-emerald-500" />
                      Channel: {n.channel} ({n.delivery_status}) •{" "}
                      {n.created_at ? new Date(n.created_at).toLocaleString() : ""}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </Layout>
  );
}
