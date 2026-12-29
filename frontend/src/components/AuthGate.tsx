"use client";

import { useState } from "react";
import { Briefcase, ShieldCheck, Sparkles, FileSpreadsheet, Loader2 } from "lucide-react";
import { apiFetch, setToken } from "@/lib/api";

interface Props {
  onAuthenticated: (user: any) => void;
}

export default function AuthGate({ onAuthenticated }: Props) {
  const [mode, setMode] = useState<"login" | "register">("register");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const endpoint = mode === "register" ? "/api/auth/register" : "/api/auth/login";
      const body = mode === "register" ? { full_name: fullName, email, password } : { email, password };
      const data = await apiFetch(endpoint, { method: "POST", body: JSON.stringify(body) });
      setToken(data.access_token);
      onAuthenticated(data.user);
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 flex items-center justify-center p-4">
      <div className="w-full max-w-5xl grid md:grid-cols-2 rounded-2xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xl">
        {/* Left brand panel */}
        <div className="bg-slate-900 text-white p-8 md:p-10 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2.5 text-white font-semibold text-lg mb-8">
              <div className="h-9 w-9 rounded-lg bg-indigo-600 flex items-center justify-center">
                <Briefcase className="h-5 w-5" />
              </div>
              AI JobApply
            </div>
            <h1 className="text-3xl font-bold tracking-tight leading-tight mb-4">
              Your compliant AI job search &amp; tracking command center.
            </h1>
            <p className="text-slate-300 text-sm leading-relaxed mb-8">
              Discover live jobs across multiple portals, rank opportunities 0–100 against your preferences, match resumes truthfully, and maintain one continuously updated Excel workbook.
            </p>
            <div className="space-y-4 text-sm">
              <div className="flex items-start gap-3">
                <Sparkles className="h-5 w-5 text-indigo-400 shrink-0 mt-0.5" />
                <div>
                  <div className="font-medium">Live Multi-Portal Discovery</div>
                  <div className="text-slate-400 text-xs">Remote OK, Himalayas &amp; Arbeitnow public APIs + compliant workflows for Naukri, LinkedIn, Indeed, Wellfound, Foundit, Internshala &amp; Glassdoor.</div>
                </div>
              </div>
              <div className="flex items-start gap-3">
                <FileSpreadsheet className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
                <div>
                  <div className="font-medium">Persistent Excel Tracker (.xlsx)</div>
                  <div className="text-slate-400 text-xs">One continuously updated workbook with 15 columns, Dashboard Summary formulas &amp; automatic daily backups.</div>
                </div>
              </div>
              <div className="flex items-start gap-3">
                <ShieldCheck className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
                <div>
                  <div className="font-medium">Safety-First Automation</div>
                  <div className="text-slate-400 text-xs">Never fabricates qualifications, never bypasses CAPTCHA/OTP/anti-bot checks, and stores secrets encrypted with Fernet.</div>
                </div>
              </div>
            </div>
          </div>
          <div className="text-xs text-slate-500 pt-8 border-t border-slate-800 mt-8">
            FastAPI • SQLAlchemy • openpyxl • APScheduler • Next.js
          </div>
        </div>

        {/* Right auth form */}
        <div className="p-8 md:p-10 flex flex-col justify-center">
          <div className="flex gap-2 mb-6 p-1 bg-slate-100 dark:bg-slate-800 rounded-lg w-fit">
            <button
              type="button"
              onClick={() => { setMode("register"); setError(""); }}
              className={`px-4 py-1.5 text-sm font-medium rounded-md transition ${
                mode === "register" ? "bg-white dark:bg-slate-900 shadow-sm text-slate-900 dark:text-white" : "text-slate-500"
              }`}
            >
              Create Account
            </button>
            <button
              type="button"
              onClick={() => { setMode("login"); setError(""); }}
              className={`px-4 py-1.5 text-sm font-medium rounded-md transition ${
                mode === "login" ? "bg-white dark:bg-slate-900 shadow-sm text-slate-900 dark:text-white" : "text-slate-500"
              }`}
            >
              Sign In
            </button>
          </div>

          <h2 className="text-xl font-semibold mb-1">
            {mode === "register" ? "Get started with AI JobApply" : "Welcome back"}
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
            {mode === "register"
              ? "Creates your isolated database workspace and initializes your persistent Excel tracker."
              : "Sign in to access your jobs, resumes, and application tracker."}
          </p>

          {error && (
            <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">Full Name</label>
                <input
                  required
                  type="text"
                  className="input"
                  placeholder="Aarav Sharma"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">Email Address</label>
              <input
                required
                type="email"
                className="input"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">Password</label>
              <input
                required
                minLength={6}
                type="password"
                className="input"
                placeholder="At least 6 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              {mode === "register" ? "Create Workspace" : "Sign In"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
