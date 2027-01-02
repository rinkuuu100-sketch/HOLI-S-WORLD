import { useEffect, useState } from "react";
import {
  Activity,
  BookOpen,
  Clipboard,
  FileSearch,
  History,
  Lock,
  ShieldCheck,
  Sparkles,
  Volume2,
  Zap,
} from "lucide-react";
import { apiV413 } from "../lib/api";

type GroupKey = "daily" | "security" | "knowledge" | "automation" | "reader";

export function PowerHubView() {
  const [group, setGroup] = useState<GroupKey>("daily");
  const [eod, setEod] = useState<any>(null);
  const [habits, setHabits] = useState<any[]>([]);
  const [habitName, setHabitName] = useState("");
  const [expenses, setExpenses] = useState<any>({ items: [], total: 0 });
  const [receiptTxt, setReceiptTxt] = useState("");
  const [vocab, setVocab] = useState<any[]>([]);
  const [vault, setVault] = useState<any[]>([]);
  const [vLabel, setVLabel] = useState("");
  const [vSecret, setVSecret] = useState("");
  const [vPass, setVPass] = useState("");
  const [vRevealed, setVRevealed] = useState("");
  const [undoList, setUndoList] = useState<any[]>([]);
  const [doctor, setDoctor] = useState<any>(null);
  const [mobile, setMobile] = useState<any>(null);
  const [docs, setDocs] = useState<any[]>([]);
  const [docName, setDocName] = useState("");
  const [docText, setDocText] = useState("");
  const [docQ, setDocQ] = useState("");
  const [docHits, setDocHits] = useState<any[]>([]);
  const [sysMon, setSysMon] = useState<any>(null);
  const [errLog, setErrLog] = useState("");
  const [errAns, setErrAns] = useState<any>(null);
  const [downloads, setDownloads] = useState<any>(null);
  const [clips, setClips] = useState<any[]>([]);
  const [aliases, setAliases] = useState<any[]>([]);
  const [aliasIn, setAliasIn] = useState("");
  const [aliasCmd, setAliasCmd] = useState("");
  const [readText, setReadText] = useState("नमस्ते! मैं होली हूँ — आपकी विंडोज एआई कंपेनियन।");
  const [readRate, setReadRate] = useState(1.0);
  const [prompterOn, setPrompterOn] = useState(false);

  const loadGroup = async () => {
    try {
      const [e, h, ex, v, vl, u, d, m, dc, sm, cl, al] = await Promise.all([
        apiV413.eodRecap(),
        apiV413.habits(),
        apiV413.expenses(),
        apiV413.vocab(),
        apiV413.vaultList(),
        apiV413.undoTimeline(),
        apiV413.doctor(),
        apiV413.mobileCompanion(),
        apiV413.docsList(),
        apiV413.systemMonitor(),
        apiV413.clipboard(),
        apiV413.aliases(),
      ]);
      setEod(e);
      setHabits(h.habits || []);
      setExpenses(ex);
      setVocab(v.cards || []);
      setVault(vl.items || []);
      setUndoList(u.entries || []);
      setDoctor(d);
      setMobile(m);
      setDocs(dc.docs || []);
      setSysMon(sm);
      setClips(cl.items || []);
      setAliases(al.aliases || []);
    } catch {}
  };

  useEffect(() => {
    void loadGroup();
  }, []);

  const groups: Array<[GroupKey, string, any]> = [
    ["daily", "Daily & Growth", Sparkles],
    ["security", "Vault, Undo & Doctor", ShieldCheck],
    ["knowledge", "Docs, Errors & Web", FileSearch],
    ["automation", "Macros, Aliases & Clip", Zap],
    ["reader", "Reader, Prompter & PC", Volume2],
  ];

  const speak = () => {
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(readText);
      u.rate = readRate;
      window.speechSynthesis.speak(u);
    } catch {}
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <h2 className="text-lg font-bold text-white">Power Hub</h2>
          <p className="text-xs text-slate-400">All 20 power tools &amp; daily helpers cleanly grouped into 5 easy sections.</p>
        </div>
        <div className="flex gap-1.5 flex-wrap">
          {groups.map(([k, lbl, Icon]) => (
            <button
              key={k}
              onClick={() => setGroup(k)}
              className={`px-3 py-1.5 rounded-xl text-xs border flex items-center gap-1.5 transition ${
                group === k ? "bg-pink-500/25 border-pink-400 text-white" : "bg-white/5 border-white/10 text-slate-300 hover:bg-white/10"
              }`}
            >
              <Icon className="w-3.5 h-3.5" /> {lbl}
            </button>
          ))}
        </div>
      </div>

      {group === "daily" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2 text-xs">
            <h3 className="font-semibold text-sm text-cyan-300">End-of-Day Recap &amp; Tomorrow Plan</h3>
            <div>Completed today: <b>{eod?.completed_tasks?.length ?? 0}</b> · Notes created: <b>{eod?.notes_created?.length ?? 0}</b> · Pending: <b>{eod?.pending_count ?? 0}</b></div>
            {(eod?.tomorrow_top_3 || []).map((t: any) => <div key={t.id} className="text-slate-300">→ {t.title}</div>)}
            <button onClick={() => void apiV413.focusStart("Focus Session", 25)} className="mt-2 px-3 py-1 rounded-lg bg-purple-500/25 text-purple-200">Start 25-min Focus Session</button>
          </div>
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2 text-xs">
            <h3 className="font-semibold text-sm text-emerald-300">Habits, Hydration &amp; Eye-Care</h3>
            <div className="flex gap-1.5">
              <input value={habitName} onChange={(e) => setHabitName(e.target.value)} placeholder="Add habit (e.g. Water, 20-20-20)" className="flex-1 rounded bg-white/5 border border-white/10 px-2 py-1" />
              <button onClick={async () => { if (!habitName.trim()) return; await apiV413.addHabit(habitName.trim()); setHabitName(""); void loadGroup(); }} className="px-2.5 py-1 rounded bg-emerald-500/30">Add</button>
            </div>
            {habits.map((h) => (
              <div key={h.id} className="flex justify-between items-center p-1.5 rounded bg-white/5">
                <span>{h.name} (Streak: {h.streak})</span>
                <button onClick={async () => { await apiV413.checkinHabit(h.id); void loadGroup(); }} className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-200">Done</button>
              </div>
            ))}
          </div>
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2 text-xs">
            <h3 className="font-semibold text-sm text-amber-300">Expense &amp; Receipt Tracker (Total: ₹{expenses.total || 0})</h3>
            <textarea value={receiptTxt} onChange={(e) => setReceiptTxt(e.target.value)} rows={2} placeholder="Paste receipt text (e.g. Cafe Total Rs. 250)" className="w-full rounded bg-white/5 border border-white/10 p-2" />
            <button onClick={async () => { const p = await apiV413.parseReceipt(receiptTxt); await apiV413.addExpense(p); setReceiptTxt(""); void loadGroup(); }} className="px-2.5 py-1 rounded bg-amber-500/25">Parse &amp; Save</button>
            {(expenses.items || []).slice(0, 4).map((i: any) => <div key={i.id} className="flex justify-between"><span>{i.vendor}</span><span>₹{i.amount}</span></div>)}
          </div>
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2 text-xs">
            <h3 className="font-semibold text-sm text-pink-300 flex items-center gap-1.5"><BookOpen className="w-4 h-4" /> Bilingual Vocabulary Coach</h3>
            {vocab.slice(0, 4).map((c) => (
              <div key={c.id} className="flex justify-between items-center p-1.5 rounded bg-white/5">
                <span><b>{c.word}</b> — {c.meaning_hi || c.meaning_en}</span>
                <button onClick={async () => { await apiV413.bumpVocab(c.id, 1); void loadGroup(); }} className="text-pink-200">★ {c.mastery}/5</button>
              </div>
            ))}
            {vocab.length === 0 && <div className="text-slate-500">Add words via API or voice to start practicing.</div>}
          </div>
        </div>
      )}

      {group === "security" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2 text-xs">
            <h3 className="font-semibold text-sm text-rose-300 flex items-center gap-1.5"><Lock className="w-4 h-4" /> AES-256-GCM Encrypted Local Vault</h3>
            <div className="grid grid-cols-2 gap-1.5">
              <input value={vLabel} onChange={(e) => setVLabel(e.target.value)} placeholder="Label (e.g. PAN)" className="rounded bg-white/5 border border-white/10 px-2 py-1" />
              <input type="password" value={vPass} onChange={(e) => setVPass(e.target.value)} placeholder="Passphrase" className="rounded bg-white/5 border border-white/10 px-2 py-1" />
            </div>
            <input value={vSecret} onChange={(e) => setVSecret(e.target.value)} placeholder="Secret text (never sent to LLM)" className="w-full rounded bg-white/5 border border-white/10 px-2 py-1" />
            <button onClick={async () => { if (!vLabel || !vSecret || !vPass) return; await apiV413.vaultAdd(vLabel, vSecret, vPass); setVLabel(""); setVSecret(""); void loadGroup(); }} className="px-2.5 py-1 rounded bg-rose-500/30">Encrypt &amp; Save</button>
            {vault.map((it) => (
              <div key={it.id} className="flex justify-between items-center p-1.5 rounded bg-white/5">
                <span>{it.label}</span>
                <button onClick={async () => { const r = await apiV413.vaultUnlock(it.id, vPass); setVRevealed(r.ok ? `${it.label}: ${r.secret_text}` : r.error); }} className="text-cyan-300">Unlock</button>
              </div>
            ))}
            {vRevealed && <div className="p-2 rounded bg-black/50 text-emerald-300">{vRevealed}</div>}
          </div>

          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2 text-xs">
            <h3 className="font-semibold text-sm text-emerald-300">1-Click Holi Doctor Diagnostics</h3>
            {(doctor?.checks || []).map((c: any, idx: number) => (
              <div key={idx} className="flex justify-between p-1.5 rounded bg-white/5">
                <span>{c.name}</span>
                <span className={c.ok ? "text-emerald-300" : "text-amber-300"}>{c.ok ? "OK" : "Attention"}</span>
              </div>
            ))}
            <div className="pt-2 border-t border-white/10 text-slate-300">
              <b>LAN Mobile Companion:</b> {mobile?.enabled ? mobile.lan_url : "Disabled (enable in Settings → Power & Extras)"}
            </div>
          </div>

          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2 text-xs md:col-span-2">
            <h3 className="font-semibold text-sm text-cyan-300 flex items-center gap-1.5"><History className="w-4 h-4" /> Central Undo Time-Machine</h3>
            <div className="space-y-1 max-h-44 overflow-y-auto">
              {undoList.map((u) => (
                <div key={u.id} className="flex justify-between items-center p-2 rounded bg-white/5">
                  <span>[{u.domain}] {u.label}</span>
                  <button disabled={u.rolled_back} onClick={async () => { await apiV413.undoRollback(u.id); void loadGroup(); }} className="px-2 py-0.5 rounded bg-cyan-500/20 disabled:opacity-40">
                    {u.rolled_back ? "Rolled Back" : "Rollback"}
                  </button>
                </div>
              ))}
              {undoList.length === 0 && <div className="text-slate-500">No reversible changes recorded yet.</div>}
            </div>
          </div>
        </div>
      )}

      {group === "knowledge" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="font-semibold text-sm text-cyan-300">Offline Document / PDF Q&amp;A</h3>
            <input value={docName} onChange={(e) => setDocName(e.target.value)} placeholder="Doc name (e.g. syllabus.txt)" className="w-full rounded bg-white/5 border border-white/10 px-2 py-1" />
            <textarea value={docText} onChange={(e) => setDocText(e.target.value)} rows={2} placeholder="Paste document text..." className="w-full rounded bg-white/5 border border-white/10 p-2" />
            <button onClick={async () => { if (!docText.trim()) return; await apiV413.docAdd(docName || "doc.txt", docText); setDocText(""); void loadGroup(); }} className="px-2.5 py-1 rounded bg-cyan-500/25">Index Locally ({docs.length} docs)</button>
            <div className="flex gap-1.5 pt-1">
              <input value={docQ} onChange={(e) => setDocQ(e.target.value)} placeholder="Ask a question..." className="flex-1 rounded bg-white/5 border border-white/10 px-2 py-1" />
              <button onClick={async () => setDocHits((await apiV413.docQuery(docQ)).hits || [])} className="px-2.5 py-1 rounded bg-purple-500/25">Ask</button>
            </div>
            {docHits.map((h, i) => <div key={i} className="p-2 rounded bg-black/40"><b>{h.filename} (p.{h.page}):</b> {h.excerpt}</div>)}
          </div>
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="font-semibold text-sm text-amber-300">Code &amp; Terminal Error Explainer</h3>
            <textarea value={errLog} onChange={(e) => setErrLog(e.target.value)} rows={3} placeholder="Paste terminal / Python / TS error..." className="w-full rounded bg-white/5 border border-white/10 p-2" />
            <button onClick={async () => setErrAns(await apiV413.errorExplain(errLog))} className="px-2.5 py-1 rounded bg-amber-500/25">Explain Error</button>
            {errAns?.suggestions?.map((s: string, i: number) => <div key={i} className="text-slate-200">• {s}</div>)}
            <button onClick={async () => setDownloads(await apiV413.downloadsScan())} className="mt-2 px-2.5 py-1 rounded bg-white/10">Scan Downloads Folder (SHA-256)</button>
            {downloads?.items?.slice(0, 3).map((d: any, i: number) => <div key={i} className="text-slate-300">{d.name} ({d.size_mb} MB) {d.warning ? "⚠️" : "✓"}</div>)}
          </div>
        </div>
      )}

      {group === "automation" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="font-semibold text-sm text-cyan-300">Custom Voice Aliases &amp; Shortcuts</h3>
            <div className="flex gap-1.5">
              <input value={aliasIn} onChange={(e) => setAliasIn(e.target.value)} placeholder="Short phrase (e.g. राशन)" className="flex-1 rounded bg-white/5 border border-white/10 px-2 py-1" />
              <input value={aliasCmd} onChange={(e) => setAliasCmd(e.target.value)} placeholder="Target command" className="flex-1 rounded bg-white/5 border border-white/10 px-2 py-1" />
              <button onClick={async () => { if (!aliasIn || !aliasCmd) return; await apiV413.saveAlias(aliasIn, aliasCmd); setAliasIn(""); setAliasCmd(""); void loadGroup(); }} className="px-2.5 py-1 rounded bg-cyan-500/25">Add</button>
            </div>
            {aliases.map((a) => <div key={a.id} className="p-1.5 rounded bg-white/5">{a.alias} → {a.command}</div>)}
            <div className="pt-2 text-slate-400 space-y-0.5">
              <div><b>Alt+Space</b> — Spotlight Bar</div>
              <div><b>Ctrl+Shift+N</b> — Samsung Notes Notepad</div>
              <div><b>Ctrl+Shift+V</b> — Clipboard History</div>
              <div><b>Ctrl+Alt+Space</b> — Wispr Flow Dictation</div>
              <div><b>Ctrl+Shift+M</b> — Global Mic Mute</div>
            </div>
          </div>
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="font-semibold text-sm text-purple-300 flex items-center gap-1.5"><Clipboard className="w-4 h-4" /> Smart Clipboard History (Secrets Auto-Skipped)</h3>
            <div className="space-y-1 max-h-48 overflow-y-auto">
              {clips.map((c) => <div key={c.id} className="p-2 rounded bg-white/5 truncate">{c.content}</div>)}
              {clips.length === 0 && <div className="text-slate-500">No clipboard items saved yet.</div>}
            </div>
          </div>
        </div>
      )}

      {group === "reader" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="font-semibold text-sm text-cyan-300">Read-Aloud Reader &amp; Teleprompter</h3>
            <textarea value={readText} onChange={(e) => setReadText(e.target.value)} rows={4} className="w-full rounded bg-white/5 border border-white/10 p-2" />
            <div className="flex items-center gap-2 flex-wrap">
              <span>Speed: {readRate.toFixed(2)}x</span>
              <input type="range" min={0.75} max={2} step={0.05} value={readRate} onChange={(e) => setReadRate(Number(e.target.value))} className="accent-cyan-400" />
              <button onClick={speak} className="px-3 py-1 rounded bg-cyan-500/30">Read Aloud</button>
              <button onClick={() => setPrompterOn((v) => !v)} className="px-3 py-1 rounded bg-pink-500/25">{prompterOn ? "Close Prompter" : "Teleprompter"}</button>
            </div>
            {prompterOn && (
              <div className="p-4 rounded-xl bg-black/80 border border-cyan-400/40 text-lg leading-relaxed text-white text-center">
                {readText}
              </div>
            )}
          </div>
          <div className="liquid-glass rounded-2xl p-4 border border-white/10 space-y-2">
            <h3 className="font-semibold text-sm text-emerald-300 flex items-center gap-1.5"><Activity className="w-4 h-4" /> System Health &amp; Cleanup (Non-Gaming)</h3>
            <div>CPU: <b>{sysMon?.cpu_pct ?? 0}%</b> · RAM: <b>{sysMon?.ram_pct ?? 0}%</b></div>
            <div>Disk Free: <b>{sysMon?.disk_free_gb ?? 0} GB</b> · Temp Sample: <b>{sysMon?.temp_files_mb ?? 0} MB</b></div>
            {sysMon?.battery && <div>Battery: <b>{sysMon.battery.percent}%</b> ({sysMon.battery.plugged ? "Charging" : "On Battery"})</div>}
            <div className="text-slate-400">Cleanup runs dry-run preview only — nothing is deleted silently.</div>
          </div>
        </div>
      )}
    </div>
  );
}
