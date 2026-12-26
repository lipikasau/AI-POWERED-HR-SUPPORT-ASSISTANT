import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Calendar,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Copy,
  Eye,
  Layers,
  LifeBuoy,
  Plus,
  Search,
  User,
  UserCheck,
  X,
} from "lucide-react";
import Layout from "../components/Layout";
import LoadingSpinner from "../components/LoadingSpinner";
import TicketModal from "../components/TicketModal";
import { PriorityBadge, StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { adminAPI, ticketsAPI } from "../services/api";

const STATUS_OPTIONS = [
  { value: "All", label: "All" },
  { value: "active", label: "Open & In Progress" },
  { value: "completed", label: "Resolved & Closed" },
  { value: "Open", label: "Open" },
  { value: "In Progress", label: "In Progress" },
  { value: "Resolved", label: "Resolved" },
  { value: "Closed", label: "Closed" },
];
const VALID_STATUS_VALUES = new Set(STATUS_OPTIONS.map((o) => o.value));
const CATEGORIES = [
  "All",
  "Leave",
  "Payroll",
  "Attendance",
  "Benefits",
  "Technical Support",
  "Other",
];
const PAGE_SIZE = 8;

const TIMELINE_DOT_COLORS = {
  Open: "bg-sky-500",
  "In Progress": "bg-amber-500",
  Resolved: "bg-emerald-500",
  Closed: "bg-slate-400",
};

function formatDateTime(iso) {
  if (!iso) return "N/A";
  return new Date(iso).toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function SupportTicketsPage() {
  const { isAdmin } = useAuth();
  const { showToast } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const initialStatus = searchParams.get("status");
  const initialCategory = searchParams.get("category");

  const [tickets, setTickets] = useState([]);
  const [pagination, setPagination] = useState({
    page: 1,
    per_page: PAGE_SIZE,
    total: 0,
    total_pages: 1,
    has_prev: false,
    has_next: false,
  });
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState(
    initialStatus && VALID_STATUS_VALUES.has(initialStatus) ? initialStatus : "All"
  );
  const [categoryFilter, setCategoryFilter] = useState(
    initialCategory && CATEGORIES.includes(initialCategory) ? initialCategory : "All"
  );
  const [page, setPage] = useState(1);

  const [createOpen, setCreateOpen] = useState(false);
  const [createdBanner, setCreatedBanner] = useState(null);

  const [selectedTicket, setSelectedTicket] = useState(null);
  const [copiedId, setCopiedId] = useState(false);
  const [newStatus, setNewStatus] = useState("Open");
  const [statusNote, setStatusNote] = useState("");
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [agents, setAgents] = useState([]);
  const [assigneeId, setAssigneeId] = useState("");

  // Sync filters when navigating from dashboard stat cards while mounted
  useEffect(() => {
    const paramStatus = searchParams.get("status");
    const paramCategory = searchParams.get("category");
    setStatusFilter(
      paramStatus && VALID_STATUS_VALUES.has(paramStatus) ? paramStatus : "All"
    );
    setCategoryFilter(
      paramCategory && CATEGORIES.includes(paramCategory) ? paramCategory : "All"
    );
    setPage(1);
  }, [searchParams]);

  const handleStatusFilterChange = (val) => {
    setStatusFilter(val);
    setPage(1);
    const next = new URLSearchParams(searchParams);
    if (val === "All") next.delete("status");
    else next.set("status", val);
    setSearchParams(next, { replace: true });
  };

  const handleCategoryFilterChange = (val) => {
    setCategoryFilter(val);
    setPage(1);
    const next = new URLSearchParams(searchParams);
    if (val === "All") next.delete("category");
    else next.set("category", val);
    setSearchParams(next, { replace: true });
  };

  const handleSearchChange = (val) => {
    setSearch(val);
    setPage(1);
  };

  const clearAllFilters = () => {
    setSearch("");
    setStatusFilter("All");
    setCategoryFilter("All");
    setPage(1);
    setSearchParams({}, { replace: true });
  };

  const fetchTickets = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await ticketsAPI.list({
        search: search.trim() || undefined,
        status: statusFilter !== "All" ? statusFilter : undefined,
        category: categoryFilter !== "All" ? categoryFilter : undefined,
        page,
        per_page: PAGE_SIZE,
      });
      setTickets(data.tickets || []);
      if (data.pagination) {
        setPagination(data.pagination);
      } else {
        const total = data.total ?? (data.tickets || []).length;
        setPagination({
          page: 1,
          per_page: PAGE_SIZE,
          total,
          total_pages: 1,
          has_prev: false,
          has_next: false,
        });
      }
    } catch {
      showToast("Failed to load support tickets.", "error");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, categoryFilter, page, showToast]);

  useEffect(() => {
    const timer = setTimeout(fetchTickets, 200);
    return () => clearTimeout(timer);
  }, [fetchTickets]);

  useEffect(() => {
    if (isAdmin) {
      adminAPI
        .employees()
        .then(({ data }) => {
          setAgents((data.employees || []).filter((e) => e.role === "admin"));
        })
        .catch(() => {});
    }
  }, [isAdmin]);

  const openTicketDetail = (ticket) => {
    setSelectedTicket(ticket);
    setCopiedId(false);
    setNewStatus(ticket.status);
    setAssigneeId(ticket.assigned_to_id ? String(ticket.assigned_to_id) : "");
    setStatusNote("");
  };

  const handleCopyTicketId = async (ticketNumber) => {
    try {
      await navigator.clipboard.writeText(ticketNumber);
      setCopiedId(true);
      setTimeout(() => setCopiedId(false), 1800);
    } catch {
      // No-op fallback
    }
  };

  const handleAssignTicket = async (newAssigneeVal) => {
    if (!selectedTicket || !isAdmin) return;
    setAssigneeId(newAssigneeVal);
    try {
      const { data } = await ticketsAPI.assign(
        selectedTicket.id,
        newAssigneeVal ? Number(newAssigneeVal) : null
      );
      setSelectedTicket(data.ticket);
      showToast("Ticket assignment updated.", "success");
      await fetchTickets();
    } catch (err) {
      showToast(err.response?.data?.error || "Failed to assign ticket.", "error");
    }
  };

  const handleUpdateStatus = async (e) => {
    e.preventDefault();
    if (!selectedTicket || !isAdmin) return;
    setUpdatingStatus(true);
    try {
      const { data } = await ticketsAPI.updateStatus(selectedTicket.id, {
        status: newStatus,
        note: statusNote.trim(),
      });
      showToast(`Ticket updated to ${data.ticket.status}.`, "success");
      setSelectedTicket(data.ticket);
      setStatusNote("");
      await fetchTickets();
    } catch (err) {
      showToast(err.response?.data?.error || "Failed to update ticket status.", "error");
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleTicketCreated = (ticket) => {
    setCreatedBanner(ticket);
    setPage(1);
    fetchTickets();
  };

  const hasActiveFilters =
    Boolean(search.trim()) || statusFilter !== "All" || categoryFilter !== "All";
  const statusLabel =
    STATUS_OPTIONS.find((o) => o.value === statusFilter)?.label || statusFilter;
  const startIdx =
    pagination.total === 0 ? 0 : (pagination.page - 1) * pagination.per_page + 1;
  const endIdx = Math.min(pagination.total, pagination.page * pagination.per_page);

  return (
    <Layout
      title="HR Support Tickets"
      subtitle={
        isAdmin
          ? "Review, assign, and manage employee HR support requests"
          : "Create and track status updates on your HR inquiries"
      }
    >
      {/* Inline Creation Confirmation Banner */}
      {createdBanner && (
        <div className="mb-5 flex flex-col gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/90 px-5 py-4 text-sm text-emerald-950 shadow-sm sm:flex-row sm:items-center sm:justify-between animate-fade-in-up">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
            <div>
              <p className="font-bold text-emerald-900">
                Support ticket created successfully!
              </p>
              <p className="mt-0.5 text-xs text-emerald-800">
                Ticket{" "}
                <span className="font-mono font-bold">{createdBanner.ticket_number}</span>{" "}
                — "{createdBanner.subject}" has been logged with status{" "}
                <strong className="font-semibold">{createdBanner.status}</strong>.
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button
              onClick={() => openTicketDetail(createdBanner)}
              className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-700"
            >
              View Ticket
            </button>
            <button
              onClick={() => setCreatedBanner(null)}
              className="rounded-lg p-1.5 text-emerald-700 hover:bg-emerald-100"
              aria-label="Dismiss confirmation"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Search & Filter Toolbar */}
      <div className="card mb-5 p-4 sm:p-5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-1 flex-col gap-3 sm:flex-row sm:items-center">
            <div className="relative flex-1 sm:max-w-xs">
              <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => handleSearchChange(e.target.value)}
                placeholder="Search by ticket ID or subject..."
                className="input-field py-2 pl-10 pr-9 text-xs"
              />
              {search && (
                <button
                  type="button"
                  onClick={() => handleSearchChange("")}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                  aria-label="Clear ticket search"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <select
                value={statusFilter}
                onChange={(e) => handleStatusFilterChange(e.target.value)}
                className="input-field w-auto py-2 text-xs font-semibold"
              >
                {STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    Status: {opt.label}
                  </option>
                ))}
              </select>
              <select
                value={categoryFilter}
                onChange={(e) => handleCategoryFilterChange(e.target.value)}
                className="input-field w-auto py-2 text-xs font-semibold"
              >
                {CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    Category: {cat}
                  </option>
                ))}
              </select>
              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={clearAllFilters}
                  className="px-2 py-1 text-xs font-semibold text-ibm-600 hover:underline"
                >
                  Clear
                </button>
              )}
            </div>
          </div>

          <button onClick={() => setCreateOpen(true)} className="btn-primary shrink-0">
            <Plus className="h-4 w-4" />
            New Support Ticket
          </button>
        </div>
      </div>

      {/* Tickets Table (Desktop/Tablet) & Stacked Cards (Mobile) */}
      <div className="card overflow-hidden">
        {loading ? (
          <div className="flex h-64 items-center justify-center">
            <LoadingSpinner size="lg" label="Loading tickets..." />
          </div>
        ) : tickets.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-6 py-16 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
              {hasActiveFilters ? <Search className="h-6 w-6" /> : <LifeBuoy className="h-6 w-6" />}
            </div>
            <h3 className="mt-4 text-base font-bold text-slate-800">
              {hasActiveFilters ? "No matching tickets found" : "No support tickets yet"}
            </h3>
            <p className="mt-1.5 max-w-md text-sm text-slate-500">
              {hasActiveFilters
                ? `No tickets matched${
                    search.trim() ? ` "${search.trim()}"` : ""
                  }${statusFilter !== "All" ? ` with status "${statusLabel}"` : ""}${
                    categoryFilter !== "All" ? ` in "${categoryFilter}"` : ""
                  }. Try adjusting or clearing your filters.`
                : "Create a new ticket whenever you need personalized assistance from HR."}
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-2.5">
              {hasActiveFilters && (
                <button onClick={clearAllFilters} className="btn-secondary text-xs">
                  Clear Filters
                </button>
              )}
              <button onClick={() => setCreateOpen(true)} className="btn-primary text-xs">
                <Plus className="h-3.5 w-3.5" /> Create Ticket
              </button>
            </div>
          </div>
        ) : (
          <>
            {/* Desktop & Tablet Table View */}
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-3.5 lg:px-5">Ticket ID</th>
                    <th className="px-4 py-3.5 lg:px-5">Subject</th>
                    {isAdmin && (
                      <th className="hidden px-4 py-3.5 lg:table-cell lg:px-5">Employee</th>
                    )}
                    <th className="px-4 py-3.5 lg:px-5">Category</th>
                    <th className="px-4 py-3.5 lg:px-5">Priority</th>
                    <th className="px-4 py-3.5 lg:px-5">Status</th>
                    <th className="hidden px-4 py-3.5 xl:table-cell xl:px-5">Assigned</th>
                    <th className="px-4 py-3.5 lg:px-5">Created</th>
                    <th className="px-4 py-3.5 text-right lg:px-5">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {tickets.map((t) => (
                    <tr key={t.id} className="transition hover:bg-surface-bg/70">
                      <td className="whitespace-nowrap px-4 py-3.5 font-mono text-xs font-bold text-ibm-600 lg:px-5">
                        {t.ticket_number}
                      </td>
                      <td className="max-w-[220px] px-4 py-3.5 lg:max-w-xs lg:px-5">
                        <p className="truncate font-semibold text-slate-900">{t.subject}</p>
                        <p className="truncate text-xs text-slate-500">{t.description}</p>
                      </td>
                      {isAdmin && (
                        <td className="hidden whitespace-nowrap px-4 py-3.5 text-xs text-slate-600 lg:table-cell lg:px-5">
                          {t.user_name}
                        </td>
                      )}
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs font-medium text-slate-700 lg:px-5">
                        {t.category}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 lg:px-5">
                        <PriorityBadge priority={t.priority} />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 lg:px-5">
                        <StatusBadge status={t.status} />
                      </td>
                      <td className="hidden whitespace-nowrap px-4 py-3.5 text-xs text-slate-600 xl:table-cell xl:px-5">
                        {t.assigned_to_name || "Unassigned"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs text-slate-500 lg:px-5">
                        {t.created_at ? new Date(t.created_at).toLocaleDateString() : ""}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-right lg:px-5">
                        <button
                          onClick={() => openTicketDetail(t)}
                          className="inline-flex items-center gap-1 rounded-lg bg-ibm-50 px-3 py-1.5 text-xs font-semibold text-ibm-700 transition hover:bg-ibm-100"
                        >
                          <Eye className="h-3.5 w-3.5" /> Details
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Mobile Stacked Card View */}
            <div className="divide-y divide-slate-100 md:hidden">
              {tickets.map((t) => (
                <div key={t.id} className="space-y-2.5 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-ibm-600">
                      {t.ticket_number}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <PriorityBadge priority={t.priority} />
                      <StatusBadge status={t.status} />
                    </div>
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{t.subject}</p>
                    <p className="mt-0.5 line-clamp-2 text-xs text-slate-500">{t.description}</p>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-slate-500">
                    <span>
                      {t.category} • {t.assigned_to_name || "Unassigned"} •{" "}
                      {t.created_at ? new Date(t.created_at).toLocaleDateString() : ""}
                    </span>
                    <button
                      onClick={() => openTicketDetail(t)}
                      className="inline-flex items-center gap-1 rounded-lg bg-ibm-50 px-3 py-1.5 text-xs font-semibold text-ibm-700"
                    >
                      <Eye className="h-3.5 w-3.5" /> Details
                    </button>
                  </div>
                </div>
              ))}
            </div>

            {/* Pagination Footer */}
            <div className="flex flex-col items-center justify-between gap-3 border-t border-slate-100 bg-slate-50/50 px-5 py-3.5 sm:flex-row">
              <p className="text-xs text-slate-500">
                Showing <strong className="font-semibold text-slate-700">{startIdx}–{endIdx}</strong>{" "}
                of <strong className="font-semibold text-slate-700">{pagination.total}</strong>{" "}
                {pagination.total === 1 ? "ticket" : "tickets"}
              </p>

              {pagination.total_pages > 1 && (
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    disabled={!pagination.has_prev}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" /> Prev
                  </button>
                  <span className="px-2.5 text-xs font-semibold text-slate-600">
                    Page {pagination.page} of {pagination.total_pages}
                  </span>
                  <button
                    onClick={() => setPage((p) => Math.min(pagination.total_pages, p + 1))}
                    disabled={!pagination.has_next}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    Next <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </div>

      {/* Rich Ticket Details Modal */}
      {selectedTicket && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-sm"
          onClick={() => setSelectedTicket(null)}
        >
          <div
            className="flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-elevated animate-fade-in-up"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-6 py-4">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleCopyTicketId(selectedTicket.ticket_number)}
                    title="Copy Ticket ID"
                    className="inline-flex items-center gap-1.5 rounded-md bg-ibm-50 px-2.5 py-0.5 font-mono text-xs font-bold text-ibm-700 ring-1 ring-ibm-100 transition hover:bg-ibm-100"
                  >
                    {selectedTicket.ticket_number}
                    {copiedId ? (
                      <Check className="h-3 w-3 text-emerald-600" />
                    ) : (
                      <Copy className="h-3 w-3 opacity-60" />
                    )}
                  </button>
                  <StatusBadge status={selectedTicket.status} />
                  <PriorityBadge priority={selectedTicket.priority} />
                </div>
                <h3 className="mt-2 text-lg font-bold leading-snug text-slate-900">
                  {selectedTicket.subject}
                </h3>
              </div>
              <button
                onClick={() => setSelectedTicket(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label="Close ticket details"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Modal Body */}
            <div className="flex-1 space-y-5 overflow-y-auto p-6">
              {/* Complete Metadata Grid */}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <Layers className="h-3 w-3" /> Category
                  </p>
                  <p className="mt-1 text-xs font-semibold text-slate-800">
                    {selectedTicket.category}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <User className="h-3 w-3" /> Submitted By
                  </p>
                  <p className="mt-1 truncate text-xs font-semibold text-slate-800">
                    {selectedTicket.user_name}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <UserCheck className="h-3 w-3" /> Assigned To
                  </p>
                  <p className="mt-1 truncate text-xs font-semibold text-slate-800">
                    {selectedTicket.assigned_to_name || "Unassigned"}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <Calendar className="h-3 w-3" /> Created Date
                  </p>
                  <p className="mt-1 text-xs font-semibold text-slate-800">
                    {formatDateTime(selectedTicket.created_at)}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <Clock className="h-3 w-3" /> Last Updated
                  </p>
                  <p className="mt-1 text-xs font-semibold text-slate-800">
                    {formatDateTime(selectedTicket.updated_at)}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-100 bg-surface-bg p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Priority / Status
                  </p>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5">
                    <PriorityBadge priority={selectedTicket.priority} />
                    <StatusBadge status={selectedTicket.status} />
                  </div>
                </div>
              </div>

              {/* Description */}
              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Description
                </h4>
                <p className="mt-2 whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-700">
                  {selectedTicket.description}
                </p>
              </div>

              {/* Admin-Only Management Panel */}
              {isAdmin && (
                <form
                  onSubmit={handleUpdateStatus}
                  className="space-y-3 rounded-xl border border-ibm-100 bg-ibm-50/50 p-4"
                >
                  <h4 className="text-xs font-bold uppercase tracking-wider text-ibm-700">
                    Administrator Ticket Management
                  </h4>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                        Update Status
                      </label>
                      <select
                        value={newStatus}
                        onChange={(e) => setNewStatus(e.target.value)}
                        className="input-field"
                      >
                        {["Open", "In Progress", "Resolved", "Closed"].map((st) => (
                          <option key={st} value={st}>
                            {st}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                        Assign HR Administrator
                      </label>
                      <select
                        value={assigneeId}
                        onChange={(e) => handleAssignTicket(e.target.value)}
                        className="input-field"
                      >
                        <option value="">Unassigned</option>
                        {agents.map((ag) => (
                          <option key={ag.id} value={ag.id}>
                            {ag.name} ({ag.email})
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <div className="flex flex-col gap-3 sm:flex-row">
                    <input
                      type="text"
                      value={statusNote}
                      onChange={(e) => setStatusNote(e.target.value)}
                      placeholder="Optional status update or resolution note..."
                      className="input-field flex-1"
                    />
                    <button
                      type="submit"
                      disabled={updatingStatus}
                      className="btn-primary shrink-0 py-2.5"
                    >
                      {updatingStatus ? "Updating..." : "Update Status"}
                    </button>
                  </div>
                </form>
              )}

              {/* Activity Timeline */}
              <div>
                <h4 className="mb-3 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
                  <Clock className="h-3.5 w-3.5" /> Activity Timeline (
                  {(selectedTicket.history || []).length})
                </h4>
                {selectedTicket.history?.length ? (
                  <div className="ml-1.5 space-y-4 border-l-2 border-ibm-100 pl-5">
                    {selectedTicket.history.map((entry) => {
                      const dotColor =
                        TIMELINE_DOT_COLORS[entry.new_status] || "bg-ibm-500";
                      return (
                        <div key={entry.id} className="relative">
                          <span
                            className={`absolute -left-[27px] top-1 h-3 w-3 rounded-full ring-4 ring-white ${dotColor}`}
                          />
                          <div className="rounded-xl border border-slate-100 bg-white p-3 shadow-sm">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <p className="flex flex-wrap items-center gap-1.5 text-xs font-bold text-slate-900">
                                {entry.old_status && entry.old_status !== entry.new_status ? (
                                  <>
                                    <span className="text-slate-500 font-medium">
                                      {entry.old_status}
                                    </span>
                                    <span className="text-slate-300">→</span>
                                  </>
                                ) : null}
                                <StatusBadge status={entry.new_status} />
                              </p>
                              <span className="text-[11px] text-slate-400">
                                {formatDateTime(entry.created_at)}
                              </span>
                            </div>
                            {entry.note && (
                              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                                {entry.note}
                              </p>
                            )}
                            <p className="mt-1 text-[11px] font-medium text-slate-400">
                              Updated by {entry.changed_by}
                            </p>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">No activity recorded yet.</p>
                )}
              </div>
            </div>

            {/* Modal Footer */}
            <div className="flex justify-end border-t border-slate-100 bg-slate-50/50 px-6 py-3.5">
              <button onClick={() => setSelectedTicket(null)} className="btn-secondary">
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      <TicketModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={handleTicketCreated}
      />
    </Layout>
  );
}
