import React, { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import {
  Bot,
  CheckCircle2,
  Eye,
  EyeOff,
  FileSearch,
  LifeBuoy,
  Lock,
  Mail,
  ShieldCheck,
  Sparkles,
  User,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import ProviderBanner from "../components/ProviderBanner";

export default function LoginPage() {
  const { isAuthenticated, login, register, aiStatus } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [mode, setMode] = useState("login"); // login | register
  const [name, setName] = useState("");
  const [department, setDepartment] = useState("Engineering");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  const validate = () => {
    const emailRe = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (mode === "register" && name.trim().length < 2) {
      return "Please enter your full name (at least 2 characters).";
    }
    if (!emailRe.test(email.trim())) {
      return "Please enter a valid email address.";
    }
    if (password.length < (mode === "register" ? 8 : 1)) {
      return mode === "register"
        ? "Password must be at least 8 characters long."
        : "Please enter your password.";
    }
    return "";
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const validationErr = validate();
    if (validationErr) {
      setError(validationErr);
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      if (mode === "login") {
        const user = await login(email.trim(), password);
        showToast(`Welcome back, ${user.name}!`, "success");
        navigate(user.role === "admin" ? "/admin" : "/dashboard");
      } else {
        const user = await register({
          name: name.trim(),
          email: email.trim(),
          password,
          department: department.trim() || "General",
        });
        showToast(`Account created for ${user.name}!`, "success");
        navigate("/dashboard");
      }
    } catch (err) {
      const apiError = err.response?.data?.error;
      if (apiError) {
        setError(apiError);
      } else if (!err.response || err.response.status >= 500) {
        setError(
          "Cannot reach the backend server (http://127.0.0.1:5000). Please make sure the Flask backend is running in your first terminal."
        );
      } else {
        setError("Authentication failed. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (role) => {
    setMode("login");
    setError("");
    if (role === "admin") {
      setEmail("admin@demo.company.com");
      setPassword("Admin@123");
    } else {
      setEmail("employee@demo.company.com");
      setPassword("Employee@123");
    }
  };

  return (
    <div className="flex min-h-screen bg-surface-bg">
      {/* Left Brand Showcase Panel */}
      <div className="relative hidden w-1/2 flex-col justify-between overflow-hidden bg-gradient-to-br from-ibm-800 via-ibm-600 to-ibm-500 p-12 text-white lg:flex">
        <div className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-white/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -left-16 h-96 w-96 rounded-full bg-sky-300/15 blur-3xl" />

        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/15 backdrop-blur-md ring-1 ring-white/25">
            <Sparkles className="h-6 w-6 text-white" />
          </div>
          <div>
            <p className="text-lg font-bold leading-tight">HR Support Assistant</p>
            <p className="text-xs text-ibm-100">Powered by IBM Watsonx Architecture</p>
          </div>
        </div>

        <div className="relative z-10 max-w-lg">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-ibm-50 ring-1 ring-white/20">
            <ShieldCheck className="h-3.5 w-3.5" /> Enterprise Cognitive Automation Demo
          </span>
          <h1 className="mt-5 text-4xl font-extrabold leading-tight tracking-tight">
            Instant HR Answers. Grounded in Your Company Policies.
          </h1>
          <p className="mt-4 text-base leading-relaxed text-ibm-100">
            Ask natural-language questions about leaves, payroll, benefits, holidays, or onboarding.
            Retrieve cited passages from uploaded documents and escalate seamlessly to HR support tickets.
          </p>

          <div className="mt-8 grid gap-4">
            {[
              {
                icon: Bot,
                title: "Dual IBM Watsonx Provider Layer",
                desc: "Modular support for watsonx Assistant v2, watsonx.ai Granite models, and transparent local demo mode.",
              },
              {
                icon: FileSearch,
                title: "Retrieval-Grounded Knowledge Base",
                desc: "Upload PDF & TXT policy documents with automatic chunking, search, and source citations.",
              },
              {
                icon: LifeBuoy,
                title: "Automated Ticket Escalation",
                desc: "When policies don't cover a question, employees can raise tracked HR tickets in one click.",
              },
            ].map(({ icon: Icon, title, desc }) => (
              <div
                key={title}
                className="flex items-start gap-3.5 rounded-xl bg-white/10 p-4 backdrop-blur-sm ring-1 ring-white/15"
              >
                <div className="rounded-lg bg-white/15 p-2">
                  <Icon className="h-5 w-5 text-white" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-white">{title}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-ibm-100">{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="relative z-10 text-xs text-ibm-100/80">
          Portfolio Project • React, Flask, SQLite & IBM Watsonx REST APIs
        </p>
      </div>

      {/* Right Auth Card Panel */}
      <div className="flex flex-1 flex-col items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-5">
          {/* Mobile brand header */}
          <div className="flex items-center justify-center gap-2.5 lg:hidden">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-ibm-500 text-white">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <p className="text-base font-bold text-slate-900">HR Support Assistant</p>
              <p className="text-xs text-ibm-600">IBM Watsonx Edition</p>
            </div>
          </div>

          <div className="card p-7 sm:p-8">
            <div className="mb-6">
              <h2 className="text-2xl font-bold text-slate-900">
                {mode === "login" ? "Sign in to your account" : "Create employee account"}
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                {mode === "login"
                  ? "Access HR policies, AI chatbot support, and ticket tracking."
                  : "Register to start asking HR policy questions."}
              </p>
            </div>

            {error && (
              <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "register" && (
                <>
                  <div>
                    <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                      Full Name
                    </label>
                    <div className="relative">
                      <User className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="e.g., Rohan Verma"
                        className="input-field pl-10"
                        required
                      />
                    </div>
                  </div>
                  <div>
                    <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                      Department
                    </label>
                    <input
                      type="text"
                      value={department}
                      onChange={(e) => setDepartment(e.target.value)}
                      placeholder="e.g., Software Engineering"
                      className="input-field"
                    />
                  </div>
                </>
              )}

              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Work Email
                </label>
                <div className="relative">
                  <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@demo.company.com"
                    className="input-field pl-10"
                    autoComplete="email"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Password
                </label>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === "register" ? "Min 8 chars, letter + number" : "Enter password"}
                    className="input-field pl-10 pr-10"
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                    aria-label="Toggle password visibility"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
                {submitting
                  ? mode === "login"
                    ? "Signing in..."
                    : "Creating account..."
                  : mode === "login"
                  ? "Sign In"
                  : "Create Account"}
              </button>
            </form>

            <div className="mt-5 text-center text-sm text-slate-600">
              {mode === "login" ? "New employee? " : "Already have an account? "}
              <button
                type="button"
                onClick={() => {
                  setMode(mode === "login" ? "register" : "login");
                  setError("");
                }}
                className="font-semibold text-ibm-600 hover:underline"
              >
                {mode === "login" ? "Create an account" : "Sign in"}
              </button>
            </div>

            {/* Demo Credentials Panel */}
            <div className="mt-6 rounded-xl border border-ibm-100 bg-ibm-50/70 p-4">
              <div className="mb-2.5 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-ibm-700">
                <CheckCircle2 className="h-3.5 w-3.5" /> Demo Login Credentials
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <button
                  type="button"
                  onClick={() => fillDemo("employee")}
                  className="rounded-lg border border-ibm-200 bg-white p-2.5 text-left transition hover:border-ibm-400 hover:shadow-sm"
                >
                  <p className="text-xs font-bold text-slate-900">Employee Demo</p>
                  <p className="truncate text-[11px] text-slate-500">employee@demo.company.com</p>
                  <p className="text-[11px] font-mono text-ibm-600">Employee@123</p>
                </button>
                <button
                  type="button"
                  onClick={() => fillDemo("admin")}
                  className="rounded-lg border border-ibm-200 bg-white p-2.5 text-left transition hover:border-ibm-400 hover:shadow-sm"
                >
                  <p className="text-xs font-bold text-slate-900">HR Admin Demo</p>
                  <p className="truncate text-[11px] text-slate-500">admin@demo.company.com</p>
                  <p className="text-[11px] font-mono text-ibm-600">Admin@123</p>
                </button>
              </div>
            </div>
          </div>

          <ProviderBanner aiStatus={aiStatus} />
        </div>
      </div>
    </div>
  );
}
