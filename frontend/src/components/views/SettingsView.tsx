"use client";

import { useEffect, useState } from "react";
import { Save, Shield, Loader2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function SettingsView({ onUserUpdated }: { onUserUpdated: (u: any) => void }) {
  const [profile, setProfile] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);
  const [skillsText, setSkillsText] = useState("");
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    Promise.all([apiFetch("/api/auth/me"), apiFetch("/api/audit-logs?limit=30")]).then(([u, l]) => {
      setProfile(u);
      setSkillsText((u.skills || []).join(", "));
      setLogs(l);
    });
  }, []);

  if (!profile) return <div className="p-6 text-sm text-slate-500">Loading settings...</div>;

  async function save() {
    setSaving(true);
    setMsg("");
    try {
      const updated = await apiFetch("/api/profile", {
        method: "PUT",
        body: JSON.stringify({
          full_name: profile.full_name,
          phone: profile.phone,
          current_location: profile.current_location,
          linkedin_url: profile.linkedin_url,
          github_url: profile.github_url,
          portfolio_url: profile.portfolio_url,
          headline: profile.headline,
          years_experience: Number(profile.years_experience || 0),
          current_salary: profile.current_salary,
          expected_salary: profile.expected_salary,
          notice_period: profile.notice_period,
          work_authorization: profile.work_authorization,
          skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
          approved_qa: profile.approved_qa,
        }),
      });
      setProfile(updated);
      onUserUpdated(updated);
      setMsg("Verified candidate profile saved.");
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
          <h1 className="text-2xl font-bold tracking-tight">Settings &amp; Verified Profile</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            AI JobApply only uses verified fields saved here when preparing application autofills.
          </p>
        </div>
        <button onClick={save} disabled={saving} className="btn-primary">
          {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />} Save Profile
        </button>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-700">{msg}</div>
      )}

      <div className="card p-5 grid md:grid-cols-2 gap-4">
        <div>
          <label className="text-xs text-slate-500">Full Name</label>
          <input className="input mt-1" value={profile.full_name} onChange={(e) => setProfile({ ...profile, full_name: e.target.value })} />
        </div>
        <div>
          <label className="text-xs text-slate-500">Phone Number</label>
          <input className="input mt-1" placeholder="+91 ..." value={profile.phone} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} />
        </div>
        <div>
          <label className="text-xs text-slate-500">Current Location</label>
          <input className="input mt-1" placeholder="Bengaluru, India" value={profile.current_location} onChange={(e) => setProfile({ ...profile, current_location: e.target.value })} />
        </div>
        <div>
          <label className="text-xs text-slate-500">Years of Experience</label>
          <input type="number" step="0.5" min={0} className="input mt-1" value={profile.years_experience} onChange={(e) => setProfile({ ...profile, years_experience: e.target.value })} />
        </div>
        <div>
          <label className="text-xs text-slate-500">Expected Salary</label>
          <input className="input mt-1" placeholder="e.g. 6 LPA" value={profile.expected_salary} onChange={(e) => setProfile({ ...profile, expected_salary: e.target.value })} />
        </div>
        <div>
          <label className="text-xs text-slate-500">Notice Period</label>
          <input className="input mt-1" value={profile.notice_period} onChange={(e) => setProfile({ ...profile, notice_period: e.target.value })} />
        </div>
        <div>
          <label className="text-xs text-slate-500">LinkedIn URL</label>
          <input className="input mt-1" value={profile.linkedin_url} onChange={(e) => setProfile({ ...profile, linkedin_url: e.target.value })} />
        </div>
        <div>
          <label className="text-xs text-slate-500">Portfolio / GitHub URL</label>
          <input className="input mt-1" value={profile.portfolio_url} onChange={(e) => setProfile({ ...profile, portfolio_url: e.target.value })} />
        </div>
        <div className="md:col-span-2">
          <label className="text-xs text-slate-500">Verified Skills (comma-separated)</label>
          <input className="input mt-1" placeholder="Excel, SQL, Communication, Recruitment, Power BI..." value={skillsText} onChange={(e) => setSkillsText(e.target.value)} />
        </div>
      </div>

      <div className="card p-5 space-y-3">
        <div className="flex items-center gap-2 font-semibold text-sm">
          <Shield className="h-4 w-4 text-indigo-600" /> Security &amp; Application Audit Logs
        </div>
        <div className="max-h-64 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800 text-xs">
          {logs.length === 0 ? (
            <div className="py-4 text-slate-400">No audit entries yet.</div>
          ) : (
            logs.map((l) => (
              <div key={l.id} className="py-2 flex items-center justify-between gap-2">
                <div>
                  <span className="font-semibold uppercase text-slate-500 mr-2">[{l.category}]</span>
                  <span>{l.action}</span>
                </div>
                <span className="text-slate-400 whitespace-nowrap">{l.created_at ? new Date(l.created_at).toLocaleString() : ""}</span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
