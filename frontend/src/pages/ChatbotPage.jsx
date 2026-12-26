import React, { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Bot,
  Calendar,
  Check,
  ClipboardList,
  Copy,
  Eye,
  FileText,
  Home,
  LifeBuoy,
  MessageSquarePlus,
  Receipt,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  User,
} from "lucide-react";
import Layout from "../components/Layout";
import LoadingSpinner from "../components/LoadingSpinner";
import ConfirmModal from "../components/ConfirmModal";
import TicketModal from "../components/TicketModal";
import DocumentModal from "../components/DocumentModal";
import ProviderBanner from "../components/ProviderBanner";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { chatAPI } from "../services/api";

const SUGGESTED_QUESTIONS = [
  {
    category: "Leave",
    icon: Calendar,
    text: "How many casual leaves can I take?",
  },
  {
    category: "Leave",
    icon: ClipboardList,
    text: "How do I apply for leave?",
  },
  {
    category: "Work Mode",
    icon: Home,
    text: "What are the work-from-home policies?",
  },
  {
    category: "Payroll",
    icon: Receipt,
    text: "How can I download my payslip?",
  },
  {
    category: "Holidays",
    icon: Calendar,
    text: "What are the company holidays in 2026?",
  },
  {
    category: "Documents",
    icon: FileText,
    text: "How do I request an experience letter?",
  },
];

function stripMarkdownForCopy(text) {
  return (text || "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .trim();
}

function FormattedText({ text }) {
  // Safe lightweight markdown renderer for bold (**text**), italic (*text*), and bullet lists (- item)
  const lines = (text || "").split("\n");
  const renderInline = (line, keyPrefix) => {
    const parts = line.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
    return parts.map((part, idx) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={`${keyPrefix}-${idx}`} className="font-semibold text-slate-900">
            {part.slice(2, -2)}
          </strong>
        );
      }
      if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
        return (
          <em key={`${keyPrefix}-${idx}`} className="italic text-slate-600">
            {part.slice(1, -1)}
          </em>
        );
      }
      return <React.Fragment key={`${keyPrefix}-${idx}`}>{part}</React.Fragment>;
    });
  };

  return (
    <div className="space-y-2 text-sm leading-relaxed text-slate-800">
      {lines.map((line, idx) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={idx} className="h-0.5" />;
        if (trimmed.startsWith("- ") || trimmed.startsWith("• ")) {
          return (
            <div key={idx} className="flex items-start gap-2.5 pl-1">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-ibm-500" />
              <span className="flex-1">{renderInline(trimmed.slice(2), idx)}</span>
            </div>
          );
        }
        return <p key={idx}>{renderInline(line, idx)}</p>;
      })}
    </div>
  );
}

export default function ChatbotPage() {
  const { user, aiStatus, setAiStatus } = useAuth();
  const { showToast } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [sending, setSending] = useState(false);
  const [regeneratingId, setRegeneratingId] = useState(null);
  const [copiedId, setCopiedId] = useState(null);
  const [followUps, setFollowUps] = useState([]);
  const [summaryText, setSummaryText] = useState("");
  const [summarizing, setSummarizing] = useState(false);

  // Explicit confirm dialog state (never mutates activeConvId before confirmation)
  const [confirmDialog, setConfirmDialog] = useState({
    open: false,
    mode: "single", // "single" | "all"
    conversationId: null,
    title: "",
  });
  const [clearing, setClearing] = useState(false);

  const [ticketModal, setTicketModal] = useState({
    open: false,
    category: "Other",
    subject: "",
    description: "",
  });
  const [docModalId, setDocModalId] = useState(null);

  const bottomRef = useRef(null);
  const inputRef = useRef(null);
  const isLiveIBM = Boolean(aiStatus?.ibm_connected && !aiStatus?.is_mock);

  const loadHistory = async (preferredConvId = null, keepEmpty = false) => {
    setLoadingHistory(true);
    try {
      const { data } = await chatAPI.getHistory();
      const list = data.conversations || [];
      setConversations(list);
      if (data.provider_status) setAiStatus(data.provider_status);

      if (keepEmpty) {
        setActiveConvId(null);
        setMessages([]);
        return;
      }

      const targetId = preferredConvId || Number(searchParams.get("conversation")) || null;
      if (targetId) {
        const found = list.find((c) => c.id === targetId);
        if (found) {
          setActiveConvId(found.id);
          setMessages(found.messages || []);
          return;
        }
      }
      if (list.length > 0 && !preferredConvId) {
        setActiveConvId(list[0].id);
        setMessages(list[0].messages || []);
      } else if (list.length === 0) {
        setActiveConvId(null);
        setMessages([]);
      }
    } catch {
      showToast("Failed to load conversation history.", "error");
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setFollowUps([]);
    setSummaryText("");
    setSearchParams({});
    inputRef.current?.focus();
  };

  const selectConversation = (conv) => {
    setActiveConvId(conv.id);
    setMessages(conv.messages || []);
    setFollowUps([]);
    setSummaryText("");
    setSearchParams({ conversation: String(conv.id) });
  };

  const handleCopyResponse = async (msg) => {
    const cleanText = stripMarkdownForCopy(msg.message);
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(cleanText);
      } else {
        const ta = document.createElement("textarea");
        ta.value = cleanText;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      setCopiedId(msg.id);
      showToast("Response copied to clipboard.", "success");
      setTimeout(() => {
        setCopiedId((prev) => (prev === msg.id ? null : prev));
      }, 2000);
    } catch {
      showToast("Could not copy response.", "error");
    }
  };

  const handleRegenerate = async (msgId) => {
    if (sending || regeneratingId || typeof msgId !== "number") return;
    setRegeneratingId(msgId);
    try {
      const { data } = await chatAPI.regenerateMessage(msgId);
      if (data.provider_status) setAiStatus(data.provider_status);
      if (data.fallback_notice) showToast(data.fallback_notice, "info", 5500);

      setMessages((prev) =>
        prev.map((m) => (m.id === msgId ? data.assistant_message : m))
      );
      setFollowUps(data.follow_up_questions || []);
      showToast("Response regenerated from latest knowledge base.", "success");

      const { data: histData } = await chatAPI.getHistory();
      setConversations(histData.conversations || []);
    } catch (err) {
      showToast(err.response?.data?.error || "Failed to regenerate response.", "error");
    } finally {
      setRegeneratingId(null);
    }
  };

  const handleFeedback = async (messageId, rating) => {
    try {
      const { data } = await chatAPI.submitFeedback(messageId, rating);
      setMessages((prev) =>
        prev.map((m) => (m.id === messageId ? data.assistant_message : m))
      );
      showToast("Feedback saved. Thank you!", "success");
    } catch {
      showToast("Failed to save feedback.", "error");
    }
  };

  const handleSummarize = async () => {
    if (!activeConvId) return;
    setSummarizing(true);
    try {
      const { data } = await chatAPI.summarizeConversation(activeConvId);
      setSummaryText(data.summary || "");
    } catch {
      showToast("Failed to generate conversation summary.", "error");
    } finally {
      setSummarizing(false);
    }
  };

  const sendMessage = async (textOverride = null) => {
    const messageText = (textOverride ?? input).trim();
    if (!messageText || sending) return;

    const optimisticMsg = {
      id: `temp-${Date.now()}`,
      sender: "user",
      message: messageText,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticMsg]);
    setInput("");
    setSending(true);

    try {
      const { data } = await chatAPI.sendMessage(messageText, activeConvId);
      if (data.provider_status) setAiStatus(data.provider_status);
      if (data.fallback_notice) showToast(data.fallback_notice, "info", 5500);

      const convMeta = data.conversation;
      setActiveConvId(convMeta.id);
      setSearchParams({ conversation: String(convMeta.id) });
      setFollowUps(data.follow_up_questions || []);
      setSummaryText("");

      setMessages((prev) => {
        const filtered = prev.filter((m) => m.id !== optimisticMsg.id);
        return [...filtered, data.user_message, data.assistant_message];
      });

      // Refresh sidebar conversation list silently
      const { data: histData } = await chatAPI.getHistory();
      setConversations(histData.conversations || []);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticMsg.id));
      showToast(err.response?.data?.error || "Failed to get AI response.", "error");
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const openDeleteSingle = (convId, title = "this conversation") => {
    setConfirmDialog({
      open: true,
      mode: "single",
      conversationId: convId,
      title,
    });
  };

  const openClearAll = () => {
    setConfirmDialog({
      open: true,
      mode: "all",
      conversationId: null,
      title: "",
    });
  };

  const handleConfirmDelete = async () => {
    setClearing(true);
    try {
      if (confirmDialog.mode === "single" && confirmDialog.conversationId) {
        await chatAPI.deleteConversation(confirmDialog.conversationId);
        showToast("Conversation deleted.", "success");
        const deletedActive = confirmDialog.conversationId === activeConvId;
        setConfirmDialog({ open: false, mode: "single", conversationId: null, title: "" });
        if (deletedActive) {
          setSearchParams({});
          setFollowUps([]);
          setSummaryText("");
          await loadHistory(null, true);
        } else {
          await loadHistory(activeConvId);
        }
      } else {
        await chatAPI.clearAllHistory();
        showToast("All conversation history cleared.", "success");
        setConfirmDialog({ open: false, mode: "single", conversationId: null, title: "" });
        setSearchParams({});
        setFollowUps([]);
        setSummaryText("");
        await loadHistory(null, true);
      }
    } catch {
      showToast("Failed to clear conversation history.", "error");
    } finally {
      setClearing(false);
    }
  };

  const openEscalationTicket = (questionText = "") => {
    setTicketModal({
      open: true,
      category: "Other",
      subject: questionText ? `HR Question: ${questionText.slice(0, 70)}` : "HR Policy Clarification",
      description: questionText
        ? `The AI HR Assistant could not find a complete answer for my question:\n\n"${questionText}"\n\nPlease assist.`
        : "",
    });
  };

  return (
    <Layout
      title="AI HR Chatbot"
      subtitle="Ask policy questions grounded in your uploaded HR knowledge base"
    >
      <div className="mb-4">
        <ProviderBanner aiStatus={aiStatus} />
      </div>

      <div className="card grid h-[calc(100vh-14rem)] min-h-[560px] grid-cols-1 overflow-hidden lg:grid-cols-[290px_1fr]">
        {/* Conversation History Sidebar */}
        <aside className="hidden flex-col border-r border-slate-200 bg-slate-50/70 lg:flex">
          <div className="border-b border-slate-200 p-3.5">
            <button onClick={startNewChat} className="btn-primary w-full py-2.5 text-xs">
              <MessageSquarePlus className="h-4 w-4" />
              New Conversation
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-2.5">
            <p className="px-2 pb-1.5 text-[10px] font-bold uppercase tracking-widest text-slate-400">
              History ({conversations.length})
            </p>
            {loadingHistory ? (
              <div className="py-8">
                <LoadingSpinner size="sm" />
              </div>
            ) : conversations.length === 0 ? (
              <p className="px-2 py-6 text-center text-xs text-slate-400">
                No previous conversations yet.
              </p>
            ) : (
              <div className="space-y-1">
                {conversations.map((conv) => (
                  <div
                    key={conv.id}
                    className={`group flex items-start gap-1.5 rounded-xl px-2.5 py-2.5 transition ${
                      activeConvId === conv.id
                        ? "bg-ibm-50 text-ibm-700 ring-1 ring-ibm-200"
                        : "text-slate-700 hover:bg-white"
                    }`}
                  >
                    <button
                      onClick={() => selectConversation(conv)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <p className="truncate text-xs font-semibold">{conv.title}</p>
                      <p className="mt-0.5 text-[10px] text-slate-400">
                        {conv.message_count} messages •{" "}
                        {conv.updated_at ? new Date(conv.updated_at).toLocaleDateString() : ""}
                      </p>
                    </button>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        openDeleteSingle(conv.id, conv.title);
                      }}
                      title="Delete conversation"
                      aria-label={`Delete ${conv.title}`}
                      className="shrink-0 rounded-lg p-1 text-slate-400 opacity-0 transition hover:bg-rose-50 hover:text-rose-600 group-hover:opacity-100 focus:opacity-100"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
          {conversations.length > 0 && (
            <div className="border-t border-slate-200 p-3">
              <button
                onClick={openClearAll}
                className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Clear All History
              </button>
            </div>
          )}
        </aside>

        {/* Chat Area */}
        <section className="flex min-h-0 flex-col bg-white">
          {/* Chat Header */}
          <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-5 py-3.5">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-ibm-50 text-ibm-600">
                <Bot className="h-5 w-5" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-bold text-slate-900">HR Policy Assistant</p>
                <p className="truncate text-[11px] text-slate-500">
                  {isLiveIBM
                    ? `Connected: ${aiStatus.provider_label}`
                    : "Local Demo Mode (Mock AI) — Grounded KB Search"}
                </p>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <button
                onClick={startNewChat}
                className="btn-secondary px-3 py-1.5 text-xs lg:hidden"
                title="New conversation"
              >
                <MessageSquarePlus className="h-3.5 w-3.5" /> New
              </button>
              {activeConvId && (
                <>
                  <button
                    onClick={handleSummarize}
                    disabled={summarizing}
                    className="btn-secondary px-3 py-1.5 text-xs"
                    title="Summarize this conversation"
                  >
                    <ClipboardList className="h-3.5 w-3.5 text-ibm-600" />
                    <span className="hidden sm:inline">
                      {summarizing ? "Summarizing..." : "Summary"}
                    </span>
                  </button>
                  <button
                    onClick={() => {
                      const active = conversations.find((c) => c.id === activeConvId);
                      openDeleteSingle(activeConvId, active?.title || "this conversation");
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                    title="Delete current conversation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Clear</span>
                  </button>
                </>
              )}
              <button
                onClick={() => openEscalationTicket("")}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <LifeBuoy className="h-3.5 w-3.5 text-ibm-600" />
                <span className="hidden sm:inline">Raise Ticket</span>
              </button>
            </div>
          </div>

          {/* Conversation Summary Bar */}
          {summaryText && (
            <div className="border-b border-indigo-100 bg-indigo-50/70 px-5 py-3 text-xs text-indigo-950 animate-fade-in-up">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-wider text-indigo-700">
                    Conversation Summary
                  </p>
                  <p className="mt-0.5 leading-relaxed">{summaryText}</p>
                </div>
                <button
                  onClick={() => setSummaryText("")}
                  className="shrink-0 text-[11px] font-semibold text-indigo-600 hover:underline"
                >
                  Dismiss
                </button>
              </div>
            </div>
          )}

          {/* Messages Feed */}
          <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-6">
            {messages.length === 0 ? (
              <div className="mx-auto flex max-w-2xl flex-col items-center justify-center py-6 text-center animate-fade-in-up">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-ibm-500 to-ibm-700 text-white shadow-elevated">
                  <Sparkles className="h-7 w-7" />
                </div>
                <h3 className="mt-4 text-xl font-bold text-slate-900 sm:text-2xl">
                  Welcome{user?.name ? `, ${user.name.split(" ")[0]}` : ""}! How can I help you today?
                </h3>
                <p className="mt-2 max-w-lg text-sm leading-relaxed text-slate-500">
                  Ask anything about leave, attendance, payroll, holidays, benefits, or company rules.
                  Every answer is grounded in uploaded HR knowledge-base documents with clickable source citations.
                </p>

                {/* Capability Pills */}
                <div className="mt-4 flex flex-wrap items-center justify-center gap-2 text-[11px] font-medium text-slate-600">
                  <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1">
                    <ShieldCheck className="h-3.5 w-3.5 text-ibm-600" />
                    Policy-Grounded Answers
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1">
                    <FileText className="h-3.5 w-3.5 text-ibm-600" />
                    Clickable Citations
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1">
                    <LifeBuoy className="h-3.5 w-3.5 text-ibm-600" />
                    One-Click Ticket Escalation
                  </span>
                </div>

                {/* Suggested Question Chips */}
                <div className="mt-6 w-full">
                  <p className="mb-3 text-[11px] font-bold uppercase tracking-widest text-slate-400">
                    Suggested Questions
                  </p>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    {SUGGESTED_QUESTIONS.map(({ category, icon: Icon, text }) => (
                      <button
                        key={text}
                        onClick={() => sendMessage(text)}
                        className="group flex items-start gap-3 rounded-xl border border-slate-200 bg-surface-bg p-3.5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-ibm-300 hover:bg-ibm-50/70 hover:shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-ibm-500/40"
                      >
                        <div className="rounded-lg bg-white p-2 text-ibm-600 shadow-sm ring-1 ring-slate-100 transition group-hover:bg-ibm-500 group-hover:text-white">
                          <Icon className="h-4 w-4" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="text-[10px] font-bold uppercase tracking-wider text-ibm-600">
                            {category}
                          </p>
                          <p className="mt-0.5 text-xs font-semibold leading-snug text-slate-800 group-hover:text-ibm-900">
                            {text}
                          </p>
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <div className="mx-auto max-w-3xl space-y-6">
                {messages.map((msg, index) => {
                  const isUser = msg.sender === "user";
                  const prevUserMsg =
                    !isUser && index > 0 && messages[index - 1]?.sender === "user"
                      ? messages[index - 1].message
                      : "";
                  const isRegenerating = regeneratingId === msg.id;
                  const isCopied = copiedId === msg.id;

                  return (
                    <div
                      key={msg.id}
                      className={`flex items-start gap-3 animate-fade-in-up ${
                        isUser ? "flex-row-reverse" : ""
                      }`}
                    >
                      <div
                        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full shadow-sm ${
                          isUser
                            ? "bg-ibm-500 text-white"
                            : "bg-ibm-50 text-ibm-600 ring-1 ring-ibm-100"
                        }`}
                      >
                        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
                      </div>

                      <div className={`min-w-0 max-w-[85%] space-y-2 ${isUser ? "items-end" : ""}`}>
                        {isUser ? (
                          <div className="rounded-2xl rounded-tr-sm bg-ibm-500 px-4 py-3 text-white shadow-sm">
                            <p className="whitespace-pre-wrap text-sm leading-relaxed">
                              {msg.message}
                            </p>
                          </div>
                        ) : (
                          <div className="overflow-hidden rounded-2xl rounded-tl-sm border border-slate-200/90 bg-white shadow-sm">
                            {/* Response Body */}
                            <div className="bg-surface-bg/70 px-4 py-3.5 sm:px-5">
                              {isRegenerating ? (
                                <div className="flex items-center gap-2.5 py-2 text-xs font-medium text-ibm-700">
                                  <RefreshCw className="h-4 w-4 animate-spin" />
                                  <span>Regenerating answer from knowledge base...</span>
                                </div>
                              ) : (
                                <FormattedText text={msg.message} />
                              )}
                            </div>

                            {/* Source Citations Section */}
                            {msg.sources && msg.sources.length > 0 && !isRegenerating && (
                              <div className="border-t border-slate-100 bg-white px-4 py-2.5 sm:px-5">
                                <p className="mb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                                  Source Documents (click to inspect)
                                </p>
                                <div className="flex flex-wrap gap-1.5">
                                  {msg.sources.map((src, sIdx) => (
                                    <button
                                      key={`${src.document_id}-${sIdx}`}
                                      onClick={() => setDocModalId(src.document_id)}
                                      title={`Inspect ${src.filename}${
                                        src.score ? ` (${Math.round(src.score * 100)}% relevance)` : ""
                                      }`}
                                      className="inline-flex items-center gap-1.5 rounded-lg border border-ibm-200 bg-ibm-50/80 px-2.5 py-1 text-[11px] font-semibold text-ibm-700 transition hover:border-ibm-300 hover:bg-ibm-100"
                                    >
                                      <FileText className="h-3 w-3 shrink-0" />
                                      <span className="max-w-[200px] truncate">{src.filename}</span>
                                      {src.is_demo && (
                                        <span className="rounded bg-amber-100 px-1 text-[9px] font-bold uppercase text-amber-800">
                                          demo
                                        </span>
                                      )}
                                      <Eye className="h-3 w-3 shrink-0 opacity-60" />
                                    </button>
                                  ))}
                                </div>
                              </div>
                            )}

                            {/* Actions, Feedback & Metadata Toolbar */}
                            {!isRegenerating && (
                              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 bg-white px-4 py-2 sm:px-5">
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <button
                                    type="button"
                                    onClick={() => handleCopyResponse(msg)}
                                    className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
                                    title="Copy response"
                                  >
                                    {isCopied ? (
                                      <>
                                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                                        <span className="text-emerald-700">Copied</span>
                                      </>
                                    ) : (
                                      <>
                                        <Copy className="h-3.5 w-3.5" />
                                        <span>Copy</span>
                                      </>
                                    )}
                                  </button>

                                  {typeof msg.id === "number" && (
                                    <>
                                      <button
                                        type="button"
                                        onClick={() => handleRegenerate(msg.id)}
                                        disabled={sending || Boolean(regeneratingId)}
                                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 disabled:opacity-50"
                                        title="Regenerate response"
                                      >
                                        <RefreshCw className="h-3.5 w-3.5" />
                                        <span>Regenerate</span>
                                      </button>

                                      <span className="mx-0.5 h-3.5 w-px bg-slate-200" />

                                      <button
                                        type="button"
                                        onClick={() => handleFeedback(msg.id, "helpful")}
                                        className={`rounded-md p-1 transition ${
                                          msg.feedback === "helpful"
                                            ? "bg-emerald-100 text-emerald-700"
                                            : "text-slate-400 hover:bg-emerald-50 hover:text-emerald-600"
                                        }`}
                                        title="Helpful answer"
                                        aria-label="Mark helpful"
                                      >
                                        <ThumbsUp className="h-3.5 w-3.5" />
                                      </button>
                                      <button
                                        type="button"
                                        onClick={() => handleFeedback(msg.id, "not_helpful")}
                                        className={`rounded-md p-1 transition ${
                                          msg.feedback === "not_helpful"
                                            ? "bg-rose-100 text-rose-700"
                                            : "text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                                        }`}
                                        title="Not helpful"
                                        aria-label="Mark not helpful"
                                      >
                                        <ThumbsDown className="h-3.5 w-3.5" />
                                      </button>
                                    </>
                                  )}

                                  {msg.needs_escalation && (
                                    <button
                                      onClick={() => openEscalationTicket(prevUserMsg)}
                                      className="ml-1 inline-flex items-center gap-1 rounded-full bg-ibm-500 px-2.5 py-1 text-[11px] font-semibold text-white shadow-sm transition hover:bg-ibm-600"
                                    >
                                      <LifeBuoy className="h-3 w-3" />
                                      Create Ticket
                                    </button>
                                  )}
                                </div>

                                <div className="flex flex-wrap items-center gap-2 text-[10px] text-slate-400">
                                  {msg.intent && (
                                    <span className="capitalize">
                                      {msg.intent.replace(/_/g, " ")}
                                    </span>
                                  )}
                                  {msg.is_mock && (
                                    <span className="rounded bg-amber-50 px-1.5 py-0.5 font-semibold text-amber-700 ring-1 ring-amber-200/70">
                                      Mock AI
                                    </span>
                                  )}
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}

                {/* Upgraded AI Typing Indicator */}
                {sending && (
                  <div className="flex items-start gap-3 animate-fade-in-up">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-ibm-50 text-ibm-600 ring-1 ring-ibm-100">
                      <Bot className="h-4 w-4 animate-pulse" />
                    </div>
                    <div className="inline-flex items-center gap-3 rounded-2xl rounded-tl-sm border border-ibm-100 bg-ibm-50/50 px-4 py-3 shadow-sm">
                      <div className="flex items-center gap-1">
                        <span className="typing-dot h-2 w-2 rounded-full bg-ibm-500" />
                        <span className="typing-dot h-2 w-2 rounded-full bg-ibm-500" />
                        <span className="typing-dot h-2 w-2 rounded-full bg-ibm-500" />
                      </div>
                      <span className="text-xs font-medium text-ibm-700">
                        {isLiveIBM
                          ? "Querying IBM Watsonx & HR policies..."
                          : "Searching HR knowledge base (Demo Mode)..."}
                      </span>
                    </div>
                  </div>
                )}
                <div ref={bottomRef} />
              </div>
            )}
          </div>

          {/* Dynamic Follow-up Suggestions */}
          {followUps.length > 0 && !sending && (
            <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 bg-white px-4 py-2.5 sm:px-6">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                Follow-ups:
              </span>
              {followUps.map((fq) => (
                <button
                  key={fq}
                  onClick={() => sendMessage(fq)}
                  className="rounded-full border border-ibm-200 bg-ibm-50/70 px-3 py-1 text-[11px] font-medium text-ibm-700 transition hover:border-ibm-300 hover:bg-ibm-100"
                >
                  {fq}
                </button>
              ))}
            </div>
          )}

          {/* Input Bar */}
          <div className="border-t border-slate-200 bg-slate-50/70 p-4">
            <div className="mx-auto flex max-w-3xl items-end gap-2.5">
              <textarea
                ref={inputRef}
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask a question or follow up on the current topic..."
                className="input-field max-h-32 resize-none py-3"
                disabled={sending}
              />
              <button
                onClick={() => sendMessage()}
                disabled={sending || !input.trim()}
                className="btn-primary h-[46px] px-4"
                aria-label="Send message"
              >
                <Send className="h-4 w-4" />
                <span className="hidden sm:inline">Send</span>
              </button>
            </div>
            <p className="mx-auto mt-2 max-w-3xl text-center text-[11px] text-slate-400">
              Press Enter to send • Conversation context is preserved for follow-up questions
            </p>
          </div>
        </section>
      </div>

      <ConfirmModal
        open={confirmDialog.open}
        title={
          confirmDialog.mode === "single"
            ? "Delete Conversation?"
            : "Clear All Chat History?"
        }
        message={
          confirmDialog.mode === "single"
            ? `This will permanently delete "${confirmDialog.title}" and all of its messages.`
            : "This will permanently delete all of your saved chatbot conversations. This action cannot be undone."
        }
        confirmLabel={confirmDialog.mode === "single" ? "Delete Conversation" : "Clear All"}
        loading={clearing}
        onConfirm={handleConfirmDelete}
        onCancel={() =>
          setConfirmDialog({ open: false, mode: "single", conversationId: null, title: "" })
        }
      />

      <TicketModal
        open={ticketModal.open}
        defaultCategory={ticketModal.category}
        defaultSubject={ticketModal.subject}
        defaultDescription={ticketModal.description}
        onClose={() => setTicketModal((prev) => ({ ...prev, open: false }))}
      />

      <DocumentModal
        open={Boolean(docModalId)}
        documentId={docModalId}
        onClose={() => setDocModalId(null)}
      />
    </Layout>
  );
}
