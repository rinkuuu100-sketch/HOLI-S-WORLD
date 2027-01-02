import { useEffect, useState } from "react";
import { Bell, Calendar, CheckCircle2, FolderOpen, Mail, Plus, Target } from "lucide-react";
import { apiV413 } from "../lib/api";

type TabKey = "plan" | "tasks" | "reminders" | "email" | "files";

export function AssistantView() {
  const [tab, setTab] = useState<TabKey>("plan");
  const [plan, setPlan] = useState<any>(null);
  const [tasks, setTasks] = useState<any[]>([]);
  const [reminders, setReminders] = useState<any[]>([]);
  const [goals, setGoals] = useState<any[]>([]);
  const [taskTitle, setTaskTitle] = useState("");
  const [remTitle, setRemTitle] = useState("");
  const [remTime, setRemTime] = useState("2027-01-03T09:00");
  const [emailInput, setEmailInput] = useState("");
  const [emailDraft, setEmailDraft] = useState<any>(null);
  const [orgDir, setOrgDir] = useState("");
  const [orgPlan, setOrgPlan] = useState<any>(null);

  const load = async () => {
    try {
      const [p, t, r, g] = await Promise.all([apiV413.dailyPlan(), apiV413.paTasks(), apiV413.paReminders(), apiV413.paGoals()]);
      setPlan(p);
      setTasks(t.tasks || []);
      setReminders(r.reminders || []);
      setGoals(g.goals || []);
    } catch {}
  };

  useEffect(() => {
    void load();
  }, []);

  const tabs: Array<[TabKey, string, any]> = [
    ["plan", "Daily Plan", Calendar],
    ["tasks", "Tasks & Goals", Target],
    ["reminders", "Reminders", Bell],
    ["email", "Email Drafts", Mail],
    ["files", "File Organizer", FolderOpen],
  ];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <h2 className="text-lg font-bold text-white">Personal Assistant</h2>
          <p className="text-xs text-slate-400">Tasks, reminders, goals, draft-only email help, and safe dry-run file organization.</p>
        </div>
        <div className="flex gap-1.5 flex-wrap">
          {tabs.map(([k, label, Icon]) => (
            <button
              key={k}
              onClick={() => setTab(k)}
              className={`px-3 py-1.5 rounded-xl text-xs border flex items-center gap-1.5 transition ${
                tab === k ? "bg-cyan-500/25 border-cyan-400 text-white" : "bg-white/5 border-white/10 text-slate-300 hover:bg-white/10"
              }`}
            >
              <Icon className="w-3.5 h-3.5" /> {label}
            </button>
          ))}
        </div>
      </div>

      {tab === "plan" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="text-xs font-semibold text-cyan-300 uppercase">Today's Tasks</h3>
            {(plan?.top_tasks || []).map((t: any) => <div key={t.id} className="text-xs text-slate-200">• {t.title}</div>)}
            {!(plan?.top_tasks || []).length && <div className="text-xs text-slate-500">All clear!</div>}
          </div>
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="text-xs font-semibold text-amber-300 uppercase">Reminders</h3>
            {(plan?.reminders || []).map((r: any) => <div key={r.id} className="text-xs text-slate-200">• {r.title} <span className="text-slate-500">({r.trigger_at})</span></div>)}
            {!(plan?.reminders || []).length && <div className="text-xs text-slate-500">No pending reminders.</div>}
          </div>
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="text-xs font-semibold text-purple-300 uppercase">Active Goals</h3>
            {(plan?.active_goals || []).map((g: any) => <div key={g.id} className="text-xs text-slate-200">• {g.title}</div>)}
            {!(plan?.active_goals || []).length && <div className="text-xs text-slate-500">Add a goal in Tasks & Goals.</div>}
          </div>
        </div>
      )}

      {tab === "tasks" && (
        <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-3">
          <div className="flex gap-2">
            <input value={taskTitle} onChange={(e) => setTaskTitle(e.target.value)} placeholder="New task title..." className="flex-1 rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-xs text-white" />
            <button onClick={async () => { if (!taskTitle.trim()) return; await apiV413.paAddTask({ title: taskTitle.trim() }); setTaskTitle(""); void load(); }} className="px-3 py-2 rounded-lg bg-cyan-500/30 text-white text-xs flex items-center gap-1"><Plus className="w-3.5 h-3.5" /> Add Task</button>
          </div>
          <div className="space-y-1.5">
            {tasks.map((t) => (
              <div key={t.id} className="flex items-center justify-between p-2.5 rounded-xl bg-white/5 border border-white/10 text-xs">
                <span className={t.status === "done" ? "line-through text-slate-500" : "text-white"}>{t.title}</span>
                <button onClick={async () => { await apiV413.paUpdateTask(t.id, { status: t.status === "done" ? "todo" : "done" }); void load(); }} className="text-emerald-300 flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" /> {t.status === "done" ? "Reopen" : "Done"}
                </button>
              </div>
            ))}
          </div>
          {goals.length > 0 && <div className="pt-2 text-xs text-slate-300">Goals: {goals.map((g) => g.title).join(" · ")}</div>}
        </div>
      )}

      {tab === "reminders" && (
        <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-3">
          <div className="flex gap-2 flex-wrap">
            <input value={remTitle} onChange={(e) => setRemTitle(e.target.value)} placeholder="Remind me to..." className="flex-1 min-w-[180px] rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-xs text-white" />
            <input type="datetime-local" value={remTime} onChange={(e) => setRemTime(e.target.value)} className="rounded-lg bg-slate-900 border border-white/10 px-2.5 py-2 text-xs text-white" />
            <button onClick={async () => { if (!remTitle.trim()) return; await apiV413.paAddReminder({ title: remTitle.trim(), trigger_at: remTime }); setRemTitle(""); void load(); }} className="px-3 py-2 rounded-lg bg-amber-500/30 text-white text-xs">Set</button>
          </div>
          <div className="space-y-1.5">
            {reminders.map((r) => (
              <div key={r.id} className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-xs flex justify-between">
                <span>{r.title}</span><span className="text-slate-400">{r.trigger_at} · {r.status}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "email" && (
        <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-3">
          <p className="text-xs text-amber-300">Draft-only safety: Holi NEVER sends emails automatically without your approval.</p>
          <textarea value={emailInput} onChange={(e) => setEmailInput(e.target.value)} rows={4} placeholder="Paste incoming email text..." className="w-full rounded-xl bg-slate-950/50 border border-white/10 p-3 text-xs text-white" />
          <button onClick={async () => setEmailDraft(await apiV413.paEmailDraft(emailInput))} className="px-3 py-1.5 rounded-lg bg-cyan-500/30 text-white text-xs">Generate Reply Draft</button>
          {emailDraft && <pre className="p-3 rounded-xl bg-black/40 border border-white/10 text-xs text-slate-200 whitespace-pre-wrap">{emailDraft.draft}</pre>}
        </div>
      )}

      {tab === "files" && (
        <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-3">
          <div className="flex gap-2">
            <input value={orgDir} onChange={(e) => setOrgDir(e.target.value)} placeholder="Windows folder path (e.g. C:\Users\You\Downloads)" className="flex-1 rounded-lg bg-white/5 border border-white/10 px-3 py-2 text-xs text-white" />
            <button onClick={async () => setOrgPlan(await apiV413.paFilesPlan(orgDir))} className="px-3 py-2 rounded-lg bg-cyan-500/25 text-white text-xs">Preview Dry-Run</button>
            {orgPlan?.ok && orgPlan.move_count > 0 && (
              <button onClick={async () => setOrgPlan(await apiV413.paFilesApply(orgDir))} className="px-3 py-2 rounded-lg bg-emerald-500/30 text-white text-xs">Apply + Undo Receipt</button>
            )}
          </div>
          {orgPlan && (
            <div className="text-xs text-slate-300 space-y-1 max-h-52 overflow-y-auto">
              {orgPlan.error && <div className="text-rose-300">{orgPlan.error}</div>}
              {orgPlan.moves?.map((m: any, i: number) => <div key={i}>• {m.src} → {m.dest}</div>)}
              {orgPlan.batch_id && <div className="text-emerald-300">Applied! Undo batch: {orgPlan.batch_id} (available in Undo Time-Machine).</div>}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
