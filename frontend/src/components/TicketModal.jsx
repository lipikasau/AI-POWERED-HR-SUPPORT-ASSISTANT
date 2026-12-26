import React, { useEffect, useState } from "react";
import { LifeBuoy, X } from "lucide-react";
import { workflowsAPI } from "../services/api";
import { useToast } from "../context/ToastContext";

const CATEGORIES = [
  "Leave",
  "Payroll",
  "Attendance",
  "Benefits",
  "Technical Support",
  "Other",
];
const PRIORITIES = ["Low", "Medium", "High", "Urgent"];

export default function TicketModal({
  open,
  onClose,
  onCreated,
  defaultCategory = "Other",
  defaultSubject = "",
  defaultDescription = "",
}) {
  const { showToast } = useToast();
  const [category, setCategory] = useState(defaultCategory);
  const [priority, setPriority] = useState("Medium");
  const [subject, setSubject] = useState(defaultSubject);
  const [description, setDescription] = useState(defaultDescription);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (open) {
      setCategory(CATEGORIES.includes(defaultCategory) ? defaultCategory : "Other");
      setPriority("Medium");
      setSubject(defaultSubject || "");
      setDescription(defaultDescription || "");
      setError("");
    }
  }, [open, defaultCategory, defaultSubject, defaultDescription]);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (description.trim().length < 10) {
      setError("Please describe your issue in at least 10 characters.");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const { data } = await workflowsAPI.escalate({
        category,
        priority,
        subject: subject.trim(),
        description: description.trim(),
      });
      showToast(
        `Ticket ${data.ticket.ticket_number} created & HR notified via workflow ${data.execution.run_id}!`,
        "success"
      );
      onCreated?.(data.ticket);
      onClose();
    } catch (err) {
      setError(err.response?.data?.error || "Failed to create support ticket.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-sm">
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-elevated animate-fade-in-up">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="rounded-lg bg-ibm-50 p-2 text-ibm-600">
              <LifeBuoy className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">Create HR Support Ticket</h3>
              <p className="text-xs text-slate-500">Escalate an unresolved question to HR</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                Category
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="input-field"
              >
                {CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                Priority
              </label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="input-field"
              >
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
              Subject
            </label>
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Brief summary of your HR request"
              className="input-field"
              maxLength={160}
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
              Description *
            </label>
            <textarea
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Provide details so our HR team can assist you quickly..."
              className="input-field resize-none"
              required
            />
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={submitting} className="btn-primary">
              {submitting ? "Submitting..." : "Submit Ticket"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
