import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  Bot,
  CheckCircle2,
  Clock,
  FileText,
  LifeBuoy,
  MessageSquare,
  Plus,
} from "lucide-react";
import Layout from "../components/Layout";
import StatCard from "../components/StatCard";
import LoadingSpinner from "../components/LoadingSpinner";
import ProviderBanner from "../components/ProviderBanner";
import TicketModal from "../components/TicketModal";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { dashboardAPI } from "../services/api";

function stripMarkdownPreview(text) {
  if (!text) return "";
  return text
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/^\s*#{1,6}\s+/gm, "")
    .replace(/^\s*[-*•]\s+/gm, "")
    .replace(/\s+/g, " ")
    .trim();
}

export default function DashboardPage() {
  const { user, isAdmin, setAiStatus } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [ticketModalOpen, setTicketModalOpen] = useState(false);

  const fetchStats = async () => {
    setLoading(true);
    try {
      const { data: res } = await dashboardAPI.stats();
      setData(res);
      if (res.ai_provider) setAiStatus(res.ai_provider);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const recentTicketActivity = data?.recent_ticket_activity || [];

  return (
    <Layout
      title="Employee Dashboard"
      subtitle="Your personalized HR self-service workspace"
    >
      {loading ? (
        <div className="flex h-72 items-center justify-center">
          <LoadingSpinner size="lg" label="Loading dashboard metrics..." />
        </div>
      ) : (
        <div className="space-y-6">
          {/* Grouped Header Stack: Welcome Banner + Demo Mode Notice */}
          <div className="space-y-4">
            {/* Welcome Hero */}
            <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-ibm-700 via-ibm-600 to-ibm-500 p-6 text-white shadow-elevated sm:p-8">
              <div className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-white/10 blur-2xl" />
              <div className="relative z-10 flex flex-col justify-between gap-5 md:flex-row md:items-center">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-widest text-ibm-100">
                    {user?.department || "Enterprise Team"} •{" "}
                    {user?.role === "admin" ? "HR Admin" : "Employee"}
                  </p>
                  <h2 className="mt-1.5 text-2xl font-extrabold sm:text-3xl">
                    Welcome back, {user?.name?.split(" ")[0]}!
                  </h2>
                  <p className="mt-2 max-w-xl text-sm leading-relaxed text-ibm-100">
                    Get instant answers on leave policies, attendance, payroll, holidays, and
                    benefits from our uploaded HR knowledge base.
                  </p>
                </div>
                <div className="flex flex-wrap gap-3">
                  <Link
                    to="/chatbot"
                    className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-ibm-600 shadow-sm transition-all duration-150 hover:-translate-y-0.5 hover:bg-ibm-50 hover:shadow"
                  >
                    <Bot className="h-4 w-4" />
                    Ask HR Assistant
                  </Link>
                  <button
                    onClick={() => setTicketModalOpen(true)}
                    className="inline-flex items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white backdrop-blur-sm transition-all duration-150 hover:-translate-y-0.5 hover:bg-white/20"
                  >
                    <Plus className="h-4 w-4" />
                    New Ticket
                  </button>
                </div>
              </div>
            </div>

            <ProviderBanner aiStatus={data?.ai_provider} />
          </div>

          {/* Clickable KPI Stat Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              title="Total HR Queries"
              value={data?.user_stats?.total_queries ?? 0}
              subtitle={`${data?.user_stats?.total_conversations ?? 0} conversations`}
              icon={MessageSquare}
              accent="blue"
              to="/chatbot"
            />
            <StatCard
              title="Open Tickets"
              value={data?.user_stats?.open_tickets ?? 0}
              subtitle="Open or in progress"
              icon={Clock}
              accent="amber"
              to="/tickets?status=active"
            />
            <StatCard
              title="Resolved Tickets"
              value={data?.user_stats?.resolved_tickets ?? 0}
              subtitle="Resolved or closed"
              icon={CheckCircle2}
              accent="emerald"
              to="/tickets?status=completed"
            />
            <StatCard
              title="Policy Documents"
              value={data?.user_stats?.knowledge_base_docs ?? 0}
              subtitle="Indexed in knowledge base"
              icon={FileText}
              accent="indigo"
              to="/knowledge-base"
            />
          </div>

          {/* Content Grid */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            {/* Left Column: Recent Conversations + Compact Recent Activity */}
            <div className="space-y-6 lg:col-span-2">
              {/* Recent Conversations */}
              <div className="card p-6">
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      Recent Chatbot Conversations
                    </h3>
                    <p className="text-xs text-slate-500">Pick up where you left off</p>
                  </div>
                  <Link
                    to="/chatbot"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-ibm-600 hover:underline"
                  >
                    Open Chatbot <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>

                {data?.recent_conversations?.length ? (
                  <div className="divide-y divide-slate-100">
                    {data.recent_conversations.map((conv) => {
                      const cleanPreview = stripMarkdownPreview(conv.last_message);
                      return (
                        <Link
                          key={conv.id}
                          to={`/chatbot?conversation=${conv.id}`}
                          className="group flex items-start justify-between gap-4 rounded-xl px-3 py-3.5 transition-all duration-150 hover:bg-surface-bg"
                        >
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-sm font-semibold text-slate-900 transition-colors group-hover:text-ibm-600">
                              {conv.title}
                            </p>
                            <p className="mt-0.5 truncate text-xs text-slate-500">
                              {cleanPreview || "No messages yet"}
                            </p>
                          </div>
                          <div className="shrink-0 text-right">
                            <span className="rounded-full bg-ibm-50 px-2 py-0.5 text-[11px] font-semibold text-ibm-700">
                              {conv.message_count} msgs
                            </span>
                            <p className="mt-1 text-[11px] text-slate-400">
                              {conv.updated_at
                                ? new Date(conv.updated_at).toLocaleDateString()
                                : ""}
                            </p>
                          </div>
                        </Link>
                      );
                    })}
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 py-10 text-center">
                    <Bot className="h-8 w-8 text-slate-300" />
                    <p className="mt-2 text-sm font-semibold text-slate-700">
                      No conversations yet
                    </p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Ask your first HR policy question to get started.
                    </p>
                    <Link to="/chatbot" className="btn-primary mt-4 text-xs">
                      Start Chatting
                    </Link>
                  </div>
                )}
              </div>

              {/* Compact Recent Activity (Real HR Ticket Updates) */}
              <div className="card p-6">
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">Recent Activity</h3>
                    <p className="text-xs text-slate-500">Latest updates on your HR support tickets</p>
                  </div>
                  <Link
                    to="/tickets"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-ibm-600 hover:underline"
                  >
                    View Tickets <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>

                {recentTicketActivity.length ? (
                  <div className="divide-y divide-slate-100">
                    {recentTicketActivity.map((item) => (
                      <Link
                        key={item.id}
                        to="/tickets"
                        className="group flex items-start justify-between gap-3 rounded-xl px-3 py-3 transition-all duration-150 hover:bg-surface-bg"
                      >
                        <div className="flex min-w-0 flex-1 items-start gap-3">
                          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-ibm-50 text-ibm-600 transition-transform duration-150 group-hover:scale-105">
                            <LifeBuoy className="h-4 w-4" />
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono text-xs font-bold text-ibm-600">
                                {item.ticket_number}
                              </span>
                              <StatusBadge status={item.new_status} />
                            </div>
                            <p className="mt-1 truncate text-xs font-medium text-slate-800">
                              {item.subject}
                            </p>
                            {item.note && (
                              <p className="mt-0.5 truncate text-[11px] text-slate-500">
                                {item.note}
                              </p>
                            )}
                          </div>
                        </div>
                        <div className="shrink-0 text-right">
                          <p className="text-[11px] font-medium text-slate-500">
                            {item.timestamp
                              ? new Date(item.timestamp).toLocaleDateString()
                              : ""}
                          </p>
                          <p className="mt-0.5 text-[10px] text-slate-400">
                            by {item.changed_by}
                          </p>
                        </div>
                      </Link>
                    ))}
                  </div>
                ) : (
                  <div className="flex items-center gap-3 rounded-xl border border-dashed border-slate-200 px-4 py-6 text-slate-500">
                    <Clock className="h-5 w-5 shrink-0 text-slate-300" />
                    <p className="text-xs">
                      No recent HR ticket updates yet. Any new tickets or status changes will appear here.
                    </p>
                  </div>
                )}
              </div>
            </div>

            {/* Right Column: Quick Services */}
            <div className="card h-fit p-6">
              <h3 className="text-base font-bold text-slate-900">Quick HR Services</h3>
              <p className="text-xs text-slate-500">Common employee actions</p>
              <div className="mt-4 space-y-2.5">
                {[
                  {
                    to: "/chatbot",
                    icon: Bot,
                    label: "Ask About Leave Policies",
                    desc: "Casual, sick, earned & parental leaves",
                    color: "bg-ibm-50 text-ibm-600",
                  },
                  {
                    to: "/knowledge-base",
                    icon: BookOpen,
                    label: "Browse HR Documents",
                    desc: "Search uploaded policy PDFs & guides",
                    color: "bg-indigo-50 text-indigo-600",
                  },
                  {
                    to: "/tickets",
                    icon: LifeBuoy,
                    label: "Track Support Tickets",
                    desc: "Monitor status updates from HR",
                    color: "bg-emerald-50 text-emerald-600",
                  },
                ].map(({ to, icon: Icon, label, desc, color }) => (
                  <Link
                    key={label}
                    to={to}
                    className="group flex items-center gap-3 rounded-xl border border-slate-100 p-3 transition-all duration-200 hover:-translate-y-0.5 hover:border-ibm-200 hover:bg-ibm-50/40 hover:shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-ibm-500/40"
                  >
                    <div
                      className={`rounded-lg p-2.5 transition-transform duration-200 group-hover:scale-105 ${color}`}
                    >
                      <Icon className="h-4 w-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-slate-900 transition-colors group-hover:text-ibm-700">
                        {label}
                      </p>
                      <p className="truncate text-xs text-slate-500">{desc}</p>
                    </div>
                    <ArrowRight className="h-4 w-4 shrink-0 text-slate-400 transition-all duration-200 group-hover:translate-x-0.5 group-hover:text-ibm-600" />
                  </Link>
                ))}

                {isAdmin && (
                  <Link
                    to="/admin"
                    className="group flex items-center gap-3 rounded-xl border border-ibm-200 bg-ibm-50/60 p-3 transition-all duration-200 hover:-translate-y-0.5 hover:border-ibm-300 hover:bg-ibm-50 hover:shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-ibm-500/40"
                  >
                    <div className="rounded-lg bg-ibm-500 p-2.5 text-white transition-transform duration-200 group-hover:scale-105">
                      <CheckCircle2 className="h-4 w-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-ibm-900">Open Admin Console</p>
                      <p className="truncate text-xs text-ibm-700">
                        Manage tickets, docs & analytics
                      </p>
                    </div>
                    <ArrowRight className="h-4 w-4 shrink-0 text-ibm-600 transition-transform duration-200 group-hover:translate-x-0.5" />
                  </Link>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <TicketModal
        open={ticketModalOpen}
        onClose={() => setTicketModalOpen(false)}
        onCreated={() => fetchStats()}
      />
    </Layout>
  );
}
