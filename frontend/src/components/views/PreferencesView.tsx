"use client";

import { useEffect, useState } from "react";
import { Save, Loader2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

const ROLE_OPTIONS = [
  "HR Executive",
  "HR Recruiter",
  "Talent Acquisition Associate",
  "Business Analyst",
  "Data Analyst",
  "Business Development Executive",
  "Marketing Executive",
  "Management Trainee",
  "Operations Executive",
  "Customer Success Associate",
];

const EMPLOYMENT_OPTIONS = ["Full-time", "Part-time", "Internship", "Apprenticeship", "Contract", "Freelance"];
const WORK_MODES = ["Remote", "Hybrid", "On-site"];
const EXPERIENCE_LEVELS = ["Fresher", "Entry-level", "0-1 years", "1-2 years", "2-3 years"];
const JOB_DURATIONS = ["Temporary", "Permanent", "Internship duration"];

export default function PreferencesView() {
  const [pref, setPref] = useState<any>(null);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");
  const [customKw, setCustomKw] = useState("");
  const [exclComp, setExclComp] = useState("");
  const [exclKw, setExclKw] = useState("");
  const [exclInd, setExclInd] = useState("");

  useEffect(() => {
    apiFetch("/api/preferences").then((p) => {
      setPref(p);
      setCustomKw((p.custom_keywords || []).join(", "));
      setExclComp((p.excluded_companies || []).join(", "));
      setExclKw((p.excluded_keywords || []).join(", "));
      setExclInd((p.excluded_industries || []).join(", "));
    });
  }, []);

  if (!pref) return <div className="p-6 text-sm text-slate-500">Loading preferences...</div>;

  function toggleItem(field: string, value: string) {
    const arr: string[] = pref[field] || [];
    const next = arr.includes(value) ? arr.filter((x) => x !== value) : [...arr, value];
    setPref({ ...pref, [field]: next });
  }

  function splitCsv(v: string) {
    return v.split(",").map((x) => x.trim()).filter(Boolean);
  }

  async function save() {
    setSaving(true);
    setMsg("");
    try {
      const updated = await apiFetch("/api/preferences", {
        method: "PUT",
        body: JSON.stringify({
          ...pref,
          custom_keywords: splitCsv(customKw),
          excluded_companies: splitCsv(exclComp),
          excluded_keywords: splitCsv(exclKw),
          excluded_industries: splitCsv(exclInd),
        }),
      });
      setPref(updated);
      setMsg("Preferences saved to database.");
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Job Preferences</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure target roles, salary, experience, locations, exclusions, and daily application target.
          </p>
        </div>
        <button onClick={save} disabled={saving} className="btn-primary">
          {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          Save Preferences
        </button>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-700 dark:bg-emerald-950/40 dark:border-emerald-900 dark:text-emerald-300">
          {msg}
        </div>
      )}

      <div className="card p-5 space-y-4">
        <h3 className="font-semibold text-sm">Target Job Roles</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
          {ROLE_OPTIONS.map((role) => (
            <label key={role} className="flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="checkbox"
                checked={(pref.job_roles || []).includes(role)}
                onChange={() => toggleItem("job_roles", role)}
                className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              {role}
            </label>
          ))}
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Custom Roles / Keywords (comma-separated)</label>
          <input className="input" placeholder="Product Analyst, HRBP, Growth Associate, SQL..." value={customKw} onChange={(e) => setCustomKw(e.target.value)} />
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-5">
        <div className="card p-5 space-y-4">
          <h3 className="font-semibold text-sm">Salary Preferences</h3>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-500">Minimum Salary</label>
              <input type="number" className="input mt-1" value={pref.salary_min ?? ""} onChange={(e) => setPref({ ...pref, salary_min: e.target.value ? Number(e.target.value) : null })} />
            </div>
            <div>
              <label className="text-xs text-slate-500">Maximum Salary</label>
              <input type="number" className="input mt-1" value={pref.salary_max ?? ""} onChange={(e) => setPref({ ...pref, salary_max: e.target.value ? Number(e.target.value) : null })} />
            </div>
            <select className="input" value={pref.salary_period} onChange={(e) => setPref({ ...pref, salary_period: e.target.value })}>
              <option value="annual">Annual</option>
              <option value="monthly">Monthly</option>
            </select>
            <select className="input" value={pref.salary_currency} onChange={(e) => setPref({ ...pref, salary_currency: e.target.value })}>
              <option value="INR">INR (₹)</option>
              <option value="USD">USD ($)</option>
              <option value="EUR">EUR (€)</option>
              <option value="GBP">GBP (£)</option>
            </select>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={pref.allow_undisclosed_salary} onChange={(e) => setPref({ ...pref, allow_undisclosed_salary: e.target.checked })} />
            Allow jobs with undisclosed salaries
          </label>
        </div>

        <div className="card p-5 space-y-4">
          <h3 className="font-semibold text-sm">Location Preferences</h3>
          <div className="grid grid-cols-3 gap-2.5">
            <input className="input" placeholder="Country" value={pref.country || ""} onChange={(e) => setPref({ ...pref, country: e.target.value })} />
            <input className="input" placeholder="State" value={pref.state || ""} onChange={(e) => setPref({ ...pref, state: e.target.value })} />
            <input className="input" placeholder="City" value={pref.city || ""} onChange={(e) => setPref({ ...pref, city: e.target.value })} />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={pref.remote_worldwide} onChange={(e) => setPref({ ...pref, remote_worldwide: e.target.checked })} />
            Include Remote Worldwide opportunities
          </label>
          <div className="grid grid-cols-2 gap-3 pt-1">
            <div>
              <label className="text-xs text-slate-500">Min Relevance Score (0–100)</label>
              <input type="number" min={0} max={100} className="input mt-1" value={pref.min_relevance_score} onChange={(e) => setPref({ ...pref, min_relevance_score: Number(e.target.value) })} />
            </div>
            <div>
              <label className="text-xs text-slate-500">Daily Application Target</label>
              <input type="number" min={1} max={200} className="input mt-1" value={pref.daily_application_target} onChange={(e) => setPref({ ...pref, daily_application_target: Number(e.target.value) })} />
            </div>
          </div>
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-5">
        <div className="card p-5 space-y-3">
          <h3 className="font-semibold text-sm">Employment Type</h3>
          <div className="grid grid-cols-2 gap-2">
            {EMPLOYMENT_OPTIONS.map((opt) => (
              <label key={opt} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={(pref.employment_types || []).includes(opt)} onChange={() => toggleItem("employment_types", opt)} />
                {opt}
              </label>
            ))}
          </div>
          <h3 className="font-semibold text-sm pt-2">Work Mode</h3>
          <div className="flex flex-wrap gap-4">
            {WORK_MODES.map((opt) => (
              <label key={opt} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={(pref.work_modes || []).includes(opt)} onChange={() => toggleItem("work_modes", opt)} />
                {opt}
              </label>
            ))}
          </div>
        </div>

        <div className="card p-5 space-y-3">
          <h3 className="font-semibold text-sm">Experience Level</h3>
          <div className="grid grid-cols-2 gap-2">
            {EXPERIENCE_LEVELS.map((opt) => (
              <label key={opt} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={(pref.experience_levels || []).includes(opt)} onChange={() => toggleItem("experience_levels", opt)} />
                {opt}
              </label>
            ))}
          </div>
          <h3 className="font-semibold text-sm pt-2">Job Duration</h3>
          <div className="flex flex-wrap gap-4">
            {JOB_DURATIONS.map((opt) => (
              <label key={opt} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={(pref.job_durations || []).includes(opt)} onChange={() => toggleItem("job_durations", opt)} />
                {opt}
              </label>
            ))}
          </div>
        </div>
      </div>

      <div className="card p-5 space-y-3">
        <h3 className="font-semibold text-sm">Exclusions &amp; Safety Controls</h3>
        <div className="grid md:grid-cols-3 gap-3">
          <div>
            <label className="text-xs text-slate-500">Excluded Companies</label>
            <input className="input mt-1" placeholder="Company A, Company B" value={exclComp} onChange={(e) => setExclComp(e.target.value)} />
          </div>
          <div>
            <label className="text-xs text-slate-500">Excluded Industries</label>
            <input className="input mt-1" placeholder="Gambling, Crypto..." value={exclInd} onChange={(e) => setExclInd(e.target.value)} />
          </div>
          <div>
            <label className="text-xs text-slate-500">Excluded Keywords</label>
            <input className="input mt-1" placeholder="Commission only, Senior..." value={exclKw} onChange={(e) => setExclKw(e.target.value)} />
          </div>
        </div>
        <div className="flex flex-wrap gap-6 pt-2">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={pref.exclude_previously_applied} onChange={(e) => setPref({ ...pref, exclude_previously_applied: e.target.checked })} />
            Exclude previously applied jobs
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={pref.require_approval_before_submit} onChange={(e) => setPref({ ...pref, require_approval_before_submit: e.target.checked })} />
            Require my approval before submission
          </label>
        </div>
      </div>
    </div>
  );
}
