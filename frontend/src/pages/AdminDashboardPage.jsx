import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ClipboardList,
  Clock,
  Eye,
  FileText,
  Headphones,
  LifeBuoy,
  MessageSquare,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
  Timer,
  Users,
  Workflow,
  X,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import Layout from "../components/Layout";
import StatCard from "../components/StatCard";
import LoadingSpinner from "../components/LoadingSpinner";
import ProviderBanner from "../components/ProviderBanner";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { adminAPI, agentAssistAPI, dashboardAPI, ticketsAPI } from "../services/api";

const PIE_COLORS = ["#f59e0b", "#10b981"];

export default function AdminDashboardPage() {
  const { user: currentUser, setAiStatus } = useAuth();
  const { showToast } = useToast();

  const [activeTab, setActiveTab] = useState("analytics"); // analytics | employees | conversations
  const [stats, setStats] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [recentTickets, setRecentTickets] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [loading, setLoading] = useState(true);

  const [viewedConv, setViewedConv] = useState(null);
  const [convSummary, setConvSummary] = useState("");

  const loadData = async () => {
    setLoading(true);
    try {
      const [statsRes, analyticsRes, ticketsRes, empRes, convRes] = await Promise.all([
        dashboardAPI.stats(),
        adminAPI.analytics(),
        ticketsAPI.list(),
        adminAPI.employees(),
        adminAPI.conversations(),
      ]);
      setStats(statsRes.data);
      setAnalytics(analyticsRes.data);
      setRecentTickets((ticketsRes.data.tickets || []).slice(0, 6));
      setEmployees(empRes.data.employees || []);
      setConversations(convRes.data.conversations || []);
      if (statsRes.data.ai_provider) setAiStatus(statsRes.data.ai_provider);
    } catch {
      showToast("Failed to load admin console data.", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleQuickStatus = async (ticketId, status) => {
    try {
      await ticketsAPI.updateStatus(ticketId, {
        status,
        note: `Quick status update to ${status} from Admin Console.`,
      });
      showToast(`Ticket status changed to ${status}.`, "success");
      loadData();
    } catch {
      showToast("Failed to update ticket status.", "error");
    }
  };

  const handleRoleChange = async (empId, role) => {
    try {
      await adminAPI.updateRole(empId, role);
      showToast(`Role updated to ${role}.`, "success");
      loadData();
    } catch (err) {
      showToast(err.response?.data?.error || "Failed to update role.", "error");
    }
  };

  const openConversationMonitor = async (convId) => {
    try {
      const { data } = await adminAPI.conversationDetail(convId);
      setViewedConv(data.conversation);
      setConvSummary("");
    } catch {
      showToast("Failed to load conversation transcript.", "error");
    }
  };

  const generateConvSummary = async (convId) => {
    try {
      const { data } = await agentAssistAPI.summarizeConversation(convId);
      setConvSummary(data.summary);
    } catch {
      showToast("Failed to summarize conversation.", "error");
    }
  };

  const admin = stats?.admin_stats;
  const avgResLabel =
    analytics?.avg_resolution_hours !== null && analytics?.avg_resolution_hours !== undefined
      ? `${analytics.avg_resolution_hours}h`
      : "N/A";

  return (
    <Layout
      title="Admin Console"
      subtitle="Real-time HR analytics, employee management, conversation monitoring & ticket triage"
    >
      {loading ? (
        <div className="flex h-72 items-center justify-center">
          <LoadingSpinner size="lg" label="Loading admin console..." />
        </div>
      ) : (
        <div className="space-y-6">
          <ProviderBanner aiStatus={stats?.ai_provider} />

          {/* Console Navigation Tabs */}
          <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
            {[
              { id: "analytics", label: "Analytics & Overview", icon: BarChart3 },
              { id: "employees", label: `Employees (${employees.length})`, icon: Users },
              { id: "conversations", label: `Conversations (${conversations.length})`, icon: MessageSquare },
            ].map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setActiveTab(id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition ${
                  activeTab === id
                    ? "bg-ibm-500 text-white shadow-sm"
                    : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
          </div>

          {activeTab === "analytics" && (
            <>
              {/* Admin KPI Row */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <StatCard
                  title="Employees"
                  value={admin?.total_employees ?? 0}
                  subtitle="Registered users"
                  icon={Users}
                  accent="indigo"
                />
                <StatCard
                  title="HR Queries"
                  value={admin?.total_queries ?? 0}
                  subtitle={`${admin?.total_conversations ?? 0} conversations`}
                  icon={MessageSquare}
                  accent="blue"
                />
                <StatCard
                  title="Pending Tickets"
                  value={admin?.pending_tickets ?? 0}
                  subtitle={`of ${admin?.total_tickets ?? 0} total`}
                  icon={Clock}
                  accent="amber"
                />
                <StatCard
                  title="Resolved Tickets"
                  value={admin?.resolved_tickets ?? 0}
                  subtitle="Resolved / Closed"
                  icon={CheckCircle2}
                  accent="emerald"
                />
                <StatCard
                  title="Avg Resolution"
                  value={avgResLabel}
                  subtitle={`${analytics?.resolved_sample_size ?? 0} resolved ticket(s)`}
                  icon={Timer}
                  accent="rose"
                />
              </div>

              {/* Row 1 Charts: Daily Queries & Monthly Usage */}
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <div className="card p-6">
                  <h3 className="text-base font-bold text-slate-900">Daily HR Queries (Last 14 Days)</h3>
                  <p className="text-xs text-slate-500">Real query counts from SQLite messages table</p>
                  <div className="mt-4 h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={analytics?.daily_queries || []}>
                        <defs>
                          <linearGradient id="queryGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#0f62fe" stopOpacity={0.25} />
                            <stop offset="95%" stopColor="#0f62fe" stopOpacity={0.02} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                        <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#64748b" }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} />
                        <Tooltip
                          contentStyle={{
                            borderRadius: "10px",
                            border: "1px solid #e2e8f0",
                            fontSize: "12px",
                          }}
                        />
                        <Area
                          type="monotone"
                          dataKey="queries"
                          stroke="#0f62fe"
                          strokeWidth={2.2}
                          fill="url(#queryGrad)"
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="card p-6">
                  <h3 className="text-base font-bold text-slate-900">Monthly Chatbot Usage</h3>
                  <p className="text-xs text-slate-500">Last 6 months of queries & conversations</p>
                  <div className="mt-4 h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={analytics?.monthly_usage || []}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                        <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748b" }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} />
                        <Tooltip
                          contentStyle={{
                            borderRadius: "10px",
                            border: "1px solid #e2e8f0",
                            fontSize: "12px",
                          }}
                        />
                        <Legend wrapperStyle={{ fontSize: "12px" }} />
                        <Bar dataKey="queries" name="Queries" fill="#0f62fe" radius={[5, 5, 0, 0]} />
                        <Bar dataKey="conversations" name="Conversations" fill="#78a9ff" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              {/* Row 2 Charts: Ticket Categories & Open vs Resolved */}
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <div className="card p-6">
                  <h3 className="text-base font-bold text-slate-900">Tickets by Category</h3>
                  <p className="text-xs text-slate-500">Live breakdown from support tickets table</p>
                  <div className="mt-4 h-64 w-full">
                    {analytics?.ticket_categories?.length ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={analytics.ticket_categories}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                          <XAxis dataKey="category" tick={{ fontSize: 11, fill: "#64748b" }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} />
                          <Tooltip
                            contentStyle={{
                              borderRadius: "10px",
                              border: "1px solid #e2e8f0",
                              fontSize: "12px",
                            }}
                          />
                          <Bar dataKey="count" fill="#0f62fe" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <div className="flex h-full items-center justify-center text-sm text-slate-400">
                        No ticket data yet
                      </div>
                    )}
                  </div>
                </div>

                <div className="card p-6">
                  <h3 className="text-base font-bold text-slate-900">Open vs Resolved Tickets</h3>
                  <p className="text-xs text-slate-500">Active workload versus completed requests</p>
                  <div className="mt-4 flex h-64 items-center justify-center">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={analytics?.open_vs_resolved || []}
                          dataKey="value"
                          nameKey="name"
                          cx="50%"
                          cy="50%"
                          innerRadius={54}
                          outerRadius={88}
                          paddingAngle={3}
                          label={({ name, value }) => `${name}: ${value}`}
                        >
                          {(analytics?.open_vs_resolved || []).map((_, idx) => (
                            <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              {/* Feedback & Automation Summary Cards */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="card p-5">
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Chatbot Feedback Ratings
                  </p>
                  <div className="mt-3 flex items-center gap-6">
                    <div className="flex items-center gap-2">
                      <ThumbsUp className="h-5 w-5 text-emerald-600" />
                      <span className="text-2xl font-bold text-slate-900">
                        {analytics?.feedback_stats?.helpful ?? 0}
                      </span>
                      <span className="text-xs text-slate-500">helpful</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <ThumbsDown className="h-5 w-5 text-rose-500" />
                      <span className="text-2xl font-bold text-slate-900">
                        {analytics?.feedback_stats?.not_helpful ?? 0}
                      </span>
                      <span className="text-xs text-slate-500">not helpful</span>
                    </div>
                  </div>
                </div>

                <div className="card p-5">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                      Agent Assist Adoption
                    </p>
                    <Link to="/agent-assist" className="text-xs font-semibold text-ibm-600 hover:underline">
                      Open
                    </Link>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-3 text-xs">
                    <span className="rounded-lg bg-emerald-50 px-2.5 py-1 font-bold text-emerald-700">
                      Accepted: {analytics?.agent_assist_stats?.accepted ?? 0}
                    </span>
                    <span className="rounded-lg bg-ibm-50 px-2.5 py-1 font-bold text-ibm-700">
                      Edited: {analytics?.agent_assist_stats?.edited ?? 0}
                    </span>
                    <span className="rounded-lg bg-rose-50 px-2.5 py-1 font-bold text-rose-700">
                      Rejected: {analytics?.agent_assist_stats?.rejected ?? 0}
                    </span>
                  </div>
                </div>

                <div className="card p-5">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                      Orchestrate Workflows
                    </p>
                    <Link to="/workflows" className="text-xs font-semibold text-ibm-600 hover:underline">
                      Open
                    </Link>
                  </div>
                  <div className="mt-3 flex items-center justify-between">
                    <span className="text-2xl font-bold text-slate-900">
                      {analytics?.total_workflows ?? 0}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800">
                      <Workflow className="h-3 w-3" />
                      {analytics?.orchestrate_status?.is_mock ? "Mock Adapter" : "Live"}
                    </span>
                  </div>
                </div>
              </div>

              {/* Management Grid */}
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                <div className="card overflow-hidden lg:col-span-2">
                  <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
                    <div>
                      <h3 className="text-base font-bold text-slate-900">Manage Support Tickets</h3>
                      <p className="text-xs text-slate-500">Quick status triage for recent requests</p>
                    </div>
                    <Link
                      to="/tickets"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-ibm-600 hover:underline"
                    >
                      View All <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="border-b border-slate-100 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        <tr>
                          <th className="px-5 py-3">Ticket</th>
                          <th className="px-5 py-3">Employee</th>
                          <th className="px-5 py-3">Status</th>
                          <th className="px-5 py-3 text-right">Quick Update</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {recentTickets.map((t) => (
                          <tr key={t.id} className="hover:bg-surface-bg/60">
                            <td className="px-5 py-3">
                              <p className="font-mono text-xs font-bold text-ibm-600">
                                {t.ticket_number}
                              </p>
                              <p className="max-w-[200px] truncate text-xs text-slate-600">
                                {t.subject}
                              </p>
                            </td>
                            <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-600">
                              {t.user_name}
                            </td>
                            <td className="whitespace-nowrap px-5 py-3">
                              <StatusBadge status={t.status} />
                            </td>
                            <td className="whitespace-nowrap px-5 py-3 text-right">
                              <select
                                value={t.status}
                                onChange={(e) => handleQuickStatus(t.id, e.target.value)}
                                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 focus:border-ibm-500 focus:outline-none"
                              >
                                {["Open", "In Progress", "Resolved", "Closed"].map((st) => (
                                  <option key={st} value={st}>
                                    {st}
                                  </option>
                                ))}
                              </select>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="space-y-4">
                  <div className="card p-5">
                    <div className="flex items-center justify-between">
                      <h3 className="text-base font-bold text-slate-900">Knowledge Base</h3>
                      <span className="rounded-full bg-ibm-50 px-2.5 py-0.5 text-xs font-bold text-ibm-700">
                        {admin?.total_documents ?? 0} docs
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Semantic vector store:{" "}
                      {analytics?.embedding_status?.is_mock
                        ? "Local LSA Embeddings"
                        : analytics?.embedding_status?.model}
                    </p>
                    <div className="mt-4 flex gap-2">
                      <Link to="/knowledge-base" className="btn-primary flex-1 py-2 text-xs">
                        <FileText className="h-4 w-4" /> Docs
                      </Link>
                      <Link to="/agent-assist" className="btn-secondary flex-1 py-2 text-xs">
                        <Headphones className="h-4 w-4" /> Assist
                      </Link>
                    </div>
                  </div>

                  <div className="card p-5">
                    <h3 className="mb-3 text-base font-bold text-slate-900">Recent Activity</h3>
                    <div className="space-y-3">
                      {(admin?.recent_activity || []).slice(0, 5).map((act, idx) => (
                        <div key={idx} className="flex items-start gap-2.5">
                          <div
                            className={`mt-0.5 rounded-lg p-1.5 ${
                              act.type === "ticket"
                                ? "bg-amber-50 text-amber-600"
                                : "bg-ibm-50 text-ibm-600"
                            }`}
                          >
                            {act.type === "ticket" ? (
                              <LifeBuoy className="h-3.5 w-3.5" />
                            ) : (
                              <FileText className="h-3.5 w-3.5" />
                            )}
                          </div>
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-xs font-semibold text-slate-800">{act.title}</p>
                            <p className="truncate text-[11px] text-slate-500">{act.subtitle}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </>
          )}

          {/* TAB 2: EMPLOYEE MANAGEMENT */}
          {activeTab === "employees" && (
            <div className="card overflow-hidden">
              <div className="border-b border-slate-100 px-6 py-4">
                <h3 className="text-base font-bold text-slate-900">Employee Directory & Access Roles</h3>
                <p className="text-xs text-slate-500">
                  Manage RBAC privileges across employees and HR admin agents.
                </p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="px-5 py-3.5">Employee</th>
                      <th className="px-5 py-3.5">Department</th>
                      <th className="px-5 py-3.5">Queries</th>
                      <th className="px-5 py-3.5">Tickets</th>
                      <th className="px-5 py-3.5">Role</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {employees.map((emp) => (
                      <tr key={emp.id} className="hover:bg-surface-bg/60">
                        <td className="px-5 py-3.5">
                          <p className="font-semibold text-slate-900">{emp.name}</p>
                          <p className="text-xs text-slate-500">{emp.email}</p>
                        </td>
                        <td className="px-5 py-3.5 text-xs text-slate-600">{emp.department}</td>
                        <td className="px-5 py-3.5 text-xs font-semibold text-slate-700">
                          {emp.query_count}
                        </td>
                        <td className="px-5 py-3.5 text-xs font-semibold text-slate-700">
                          {emp.ticket_count}
                        </td>
                        <td className="px-5 py-3.5">
                          <select
                            value={emp.role}
                            disabled={emp.id === currentUser?.id}
                            onChange={(e) => handleRoleChange(emp.id, e.target.value)}
                            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 disabled:opacity-60"
                          >
                            <option value="employee">employee</option>
                            <option value="admin">admin</option>
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 3: CONVERSATION MONITORING */}
          {activeTab === "conversations" && (
            <div className="space-y-4">
              <div className="flex items-center gap-2 rounded-xl border border-ibm-100 bg-ibm-50/70 px-4 py-3 text-xs text-ibm-900">
                <ShieldCheck className="h-4 w-4 shrink-0 text-ibm-600" />
                <span>
                  Admin-only conversation monitoring for HR quality assurance and escalation review.
                </span>
              </div>
              <div className="card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                      <tr>
                        <th className="px-5 py-3.5">Employee</th>
                        <th className="px-5 py-3.5">Conversation Title</th>
                        <th className="px-5 py-3.5">Messages</th>
                        <th className="px-5 py-3.5">Flag</th>
                        <th className="px-5 py-3.5 text-right">Inspect</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {conversations.map((conv) => (
                        <tr key={conv.id} className="hover:bg-surface-bg/60">
                          <td className="px-5 py-3.5">
                            <p className="text-xs font-semibold text-slate-900">{conv.user_name}</p>
                            <p className="text-[11px] text-slate-500">{conv.user_email}</p>
                          </td>
                          <td className="max-w-xs truncate px-5 py-3.5 text-xs font-medium text-slate-800">
                            {conv.title}
                          </td>
                          <td className="px-5 py-3.5 text-xs text-slate-600">{conv.message_count}</td>
                          <td className="px-5 py-3.5">
                            {conv.has_escalation ? (
                              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold text-amber-800">
                                Escalated
                              </span>
                            ) : (
                              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700">
                                Answered
                              </span>
                            )}
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            <button
                              onClick={() => openConversationMonitor(conv.id)}
                              className="inline-flex items-center gap-1 rounded-lg bg-ibm-50 px-3 py-1.5 text-xs font-semibold text-ibm-700 hover:bg-ibm-100"
                            >
                              <Eye className="h-3.5 w-3.5" /> Review
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Admin Conversation Review Modal */}
      {viewedConv && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-sm">
          <div className="flex max-h-[88vh] w-full max-w-2xl flex-col rounded-2xl border border-slate-200 bg-white shadow-elevated animate-fade-in-up">
            <div className="flex items-start justify-between border-b border-slate-100 px-6 py-4">
              <div>
                <h3 className="text-base font-bold text-slate-900">{viewedConv.title}</h3>
                <p className="text-xs text-slate-500">
                  {viewedConv.user_name} ({viewedConv.user_email})
                </p>
              </div>
              <button
                onClick={() => setViewedConv(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 space-y-3 overflow-y-auto p-6">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => generateConvSummary(viewedConv.id)}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  <ClipboardList className="h-3.5 w-3.5 text-ibm-600" />
                  Generate Summary
                </button>
              </div>
              {convSummary && (
                <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-3 text-xs text-indigo-950">
                  {convSummary}
                </div>
              )}
              {(viewedConv.messages || []).map((m) => (
                <div
                  key={m.id}
                  className={`rounded-xl p-3 text-xs leading-relaxed ${
                    m.sender === "user"
                      ? "ml-8 bg-ibm-500 text-white"
                      : "mr-8 border border-slate-200 bg-slate-50 text-slate-800"
                  }`}
                >
                  <p className="mb-1 text-[10px] font-bold uppercase opacity-75">{m.sender}</p>
                  <p className="whitespace-pre-wrap">{m.message}</p>
                  {m.feedback && (
                    <p className="mt-1.5 text-[10px] font-semibold opacity-80">
                      Employee rating: {m.feedback.replace("_", " ")}
                    </p>
                  )}
                </div>
              ))}
            </div>
            <div className="flex justify-end border-t border-slate-100 px-6 py-3">
              <button onClick={() => setViewedConv(null)} className="btn-secondary">
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </Layout>
  );
}
