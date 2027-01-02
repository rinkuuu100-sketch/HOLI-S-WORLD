import { useEffect, useState } from "react";
import {
  Camera,
  Cloud,
  Cpu,
  LayoutGrid,
  Mic,
  Save,
  Search,
  Shield,
  Sparkles,
  UserCheck,
  Zap,
} from "lucide-react";
import { apiV413 } from "../lib/api";

type CatId = "general" | "ai" | "persona" | "voice" | "camera" | "privacy" | "power" | "system";

function ToggleRow({
  label,
  desc,
  checked,
  onChange,
}: {
  label: string;
  desc: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-4 py-2.5 border-b border-white/5 last:border-b-0">
      <div className="min-w-0">
        <div className="text-sm font-medium text-white">{label}</div>
        <div className="text-xs text-slate-400">{desc}</div>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={`relative w-11 h-6 rounded-full transition shrink-0 ${checked ? "bg-cyan-500" : "bg-white/15"}`}
      >
        <span className={`absolute top-0.5 left-0.5 w-5 h-5 rounded-full bg-white transition-transform ${checked ? "translate-x-5" : ""}`} />
      </button>
    </div>
  );
}

interface Props {
  settings: Record<string, any> | null;
  onSave: (patch: Record<string, any>) => Promise<void>;
  onOpenClassic?: () => void;
}

export function OrganizedSettingsHub({ settings, onSave, onOpenClassic }: Props) {
  const [cat, setCat] = useState<CatId>("general");
  const [search, setSearch] = useState("");
  const [draft, setDraft] = useState<Record<string, any>>({});
  const [customInst, setCustomInst] = useState("");
  const [syncStat, setSyncStat] = useState<any>(null);
  const [savedMsg, setSavedMsg] = useState("");
  const [personality, setPersonality] = useState<any>(null);

  useEffect(() => {
    if (settings) setDraft(settings);
  }, [settings]);

  useEffect(() => {
    void apiV413.getCustomInstructions().then((r) => setCustomInst(r.content || "")).catch(() => {});
    void apiV413.syncStatus().then(setSyncStat).catch(() => {});
    void apiV413.getPersonality().then(setPersonality).catch(() => {});
  }, []);

  const setField = (k: string, v: any) => setDraft((p) => ({ ...p, [k]: v }));

  const saveAll = async () => {
    await onSave(draft);
    await apiV413.saveCustomInstructions(customInst, "replace").catch(() => {});
    if (personality) await apiV413.patchPersonality(personality).catch(() => {});
    (window as any).holiDesktop?.setKeepAliveOnClose?.(Boolean(draft.keep_overlay_alive_on_close ?? true));
    (window as any).holiDesktop?.setAutoStart?.(Boolean(draft.auto_start_windows ?? false));
    (window as any).holiDesktop?.setGazeMode?.(draft.gaze_mode || "auto", Number(draft.auto_gaze_idle_ms || 2500));
    setSavedMsg("All settings saved ✓");
    setTimeout(() => setSavedMsg(""), 2200);
  };

  const categories: Array<{ id: CatId; label: string; icon: any; hint: string }> = [
    { id: "general", label: "General & Window", icon: LayoutGrid, hint: "Background companion, startup, screenshots" },
    { id: "ai", label: "AI & Models", icon: Cpu, hint: "Keys, models, rate limits & offline fallback" },
    { id: "persona", label: "Instructions & Persona", icon: Sparkles, hint: "Custom Instructions, traits & tone" },
    { id: "voice", label: "Voice ID & Triggers", icon: Mic, hint: "Owner/Guest, gender, snap & clap actions" },
    { id: "camera", label: "Camera, Gaze & Gestures", icon: Camera, hint: "HP Wide Vision default, auto-switch & gestures" },
    { id: "privacy", label: "Privacy, Context & Sync", icon: Shield, hint: "Context toggles & Google Drive backup" },
    { id: "power", label: "Power Features", icon: Zap, hint: "Enable/disable extra daily helpers cleanly" },
    { id: "system", label: "System & Diagnostics", icon: Cloud, hint: "Classic advanced controls & Holi Doctor" },
  ];

  const q = search.trim().toLowerCase();
  const visibleCats = q
    ? categories.filter((c) => c.label.toLowerCase().includes(q) || c.hint.toLowerCase().includes(q))
    : categories;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-white">Settings Hub</h2>
          <p className="text-xs text-slate-400">Clean, categorized controls — toggle any feature ON/OFF in one click.</p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search settings..."
            className="w-full pl-9 pr-3 py-2 rounded-xl bg-white/5 border border-white/10 text-xs text-white outline-none focus:border-cyan-400"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <aside className="lg:col-span-3 space-y-1.5">
          {visibleCats.map((c) => {
            const Icon = c.icon;
            return (
              <button
                key={c.id}
                onClick={() => setCat(c.id)}
                className={`w-full text-left p-2.5 rounded-xl border transition flex items-start gap-2.5 ${
                  cat === c.id ? "bg-cyan-500/20 border-cyan-400/60 text-white" : "bg-white/5 border-white/10 text-slate-300 hover:bg-white/10"
                }`}
              >
                <Icon className="w-4 h-4 mt-0.5 shrink-0 text-cyan-300" />
                <div className="min-w-0">
                  <div className="text-xs font-semibold truncate">{c.label}</div>
                  <div className="text-[11px] text-slate-400 truncate">{c.hint}</div>
                </div>
              </button>
            );
          })}
        </aside>

        <section className="lg:col-span-9 liquid-glass rounded-2xl p-5 border border-white/10 space-y-3">
          {cat === "general" && (
            <>
              <h3 className="text-sm font-semibold text-white">General &amp; Window Behavior</h3>
              <ToggleRow
                label="Keep Companion Overlay Alive When Closing Studio"
                desc="Closing the main window hides it to background & System Tray while Holi stays on screen."
                checked={Boolean(draft.keep_overlay_alive_on_close ?? true)}
                onChange={(v) => setField("keep_overlay_alive_on_close", v)}
              />
              <ToggleRow
                label="Auto-Start Holi with Windows"
                desc="Launch quietly into System Tray + Companion Overlay when Windows starts."
                checked={Boolean(draft.auto_start_windows ?? false)}
                onChange={(v) => setField("auto_start_windows", v)}
              />
              <ToggleRow
                label="Hide Overlay in Fullscreen & Screen-Share"
                desc="Auto-hides companion during presentations, fullscreen video, or screen sharing."
                checked={Boolean(draft.fullscreen_auto_hide ?? true)}
                onChange={(v) => setField("fullscreen_auto_hide", v)}
              />
              <ToggleRow
                label="Copy Screenshots to Clipboard Automatically"
                desc="Voice screenshots save to Pictures\\Holi Screenshots and are ready for Ctrl+V."
                checked={Boolean(draft.screenshot_auto_clipboard ?? true)}
                onChange={(v) => setField("screenshot_auto_clipboard", v)}
              />
              <ToggleRow
                label="Hide Companion During Screenshots"
                desc="Keeps the avatar out of your captured screenshots."
                checked={Boolean(draft.hide_overlay_during_capture ?? true)}
                onChange={(v) => setField("hide_overlay_during_capture", v)}
              />
            </>
          )}

          {cat === "ai" && (
            <div className="space-y-3 text-xs">
              <h3 className="text-sm font-semibold text-white">AI, Models &amp; Offline Voice</h3>
              <label className="block space-y-1">
                <span className="text-slate-300">Offline Voice Fallback Mode</span>
                <select value={draft.offline_voice_mode || "auto"} onChange={(e) => setField("offline_voice_mode", e.target.value)} className="w-full rounded-lg bg-slate-900 border border-white/10 px-3 py-2 text-white">
                  <option value="auto">Auto (Zero-Install Windows SAPI first)</option>
                  <option value="sapi">Windows Built-in SAPI / OneCore Only</option>
                  <option value="local_models">Optional Local faster-whisper / Piper</option>
                </select>
              </label>
              <ToggleRow
                label="Smart Audio Ducking"
                desc="Lowers background media volume briefly while Holi speaks."
                checked={Boolean(draft.audio_ducking_enabled ?? true)}
                onChange={(v) => setField("audio_ducking_enabled", v)}
              />
              <ToggleRow
                label="Wispr Flow AI Polish (Stage 2)"
                desc="Smooth punctuation & flow after instant offline filler cleanup (Stage 1 always runs)."
                checked={Boolean(draft.dictation_ai_polish ?? true)}
                onChange={(v) => setField("dictation_ai_polish", v)}
              />
              {onOpenClassic && (
                <button onClick={onOpenClassic} className="px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/15 text-cyan-200">
                  Open Classic Provider / API Key Settings →
                </button>
              )}
            </div>
          )}

          {cat === "persona" && (
            <div className="space-y-3 text-xs">
              <h3 className="text-sm font-semibold text-white">Custom Instructions &amp; Persona</h3>
              <p className="text-slate-400">Saved instructions are automatically injected into ALL future AI responses across every model (mirrored to SQLite &amp; Drive without API keys).</p>
              <textarea
                value={customInst}
                onChange={(e) => setCustomInst(e.target.value)}
                rows={5}
                maxLength={8000}
                placeholder="Write custom instructions for Holi (e.g., always call me Rinku, prefer crisp Hindi/Hinglish answers...)"
                className="w-full rounded-xl bg-slate-950/60 border border-white/15 p-3 text-xs text-white outline-none focus:border-cyan-400"
              />
              <div className="text-right text-[11px] text-slate-500">{customInst.length} / 8000</div>
              {personality && (
                <div className="grid grid-cols-2 gap-3 pt-2 border-t border-white/10">
                  {(["warmth", "humor", "curiosity", "directness", "initiative"] as const).map((k) => (
                    <label key={k} className="space-y-1 capitalize text-slate-300">
                      <span>{k} ({Math.round((personality[k] ?? 0.5) * 100)}%)</span>
                      <input type="range" min={0} max={1} step={0.05} value={personality[k] ?? 0.5} onChange={(e) => setPersonality({ ...personality, [k]: Number(e.target.value) })} className="w-full accent-cyan-400" />
                    </label>
                  ))}
                  <label className="space-y-1 text-slate-300">
                    <span>Register</span>
                    <select value={personality.formality || "tum"} onChange={(e) => setPersonality({ ...personality, formality: e.target.value })} className="w-full rounded bg-slate-900 border border-white/10 px-2 py-1 text-white">
                      <option value="tum">Tum (Friendly)</option>
                      <option value="aap">Aap (Formal)</option>
                    </select>
                  </label>
                </div>
              )}
            </div>
          )}

          {cat === "voice" && (
            <div className="space-y-3 text-xs">
              <h3 className="text-sm font-semibold text-white flex items-center gap-1.5"><UserCheck className="w-4 h-4 text-cyan-300" /> Speaker Identity, Gender &amp; Snap/Clap Triggers</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="space-y-1 text-slate-300">
                  <span>Owner Name</span>
                  <input value={draft.owner_name || ""} onChange={(e) => setField("owner_name", e.target.value)} placeholder="Your name" className="w-full rounded-lg bg-white/5 border border-white/10 px-2.5 py-1.5 text-white" />
                </label>
                <label className="space-y-1 text-slate-300">
                  <span>Speaker Gender Addressing</span>
                  <select value={draft.speaker_gender_override || "auto"} onChange={(e) => setField("speaker_gender_override", e.target.value)} className="w-full rounded-lg bg-slate-900 border border-white/10 px-2.5 py-1.5 text-white">
                    <option value="auto">Auto Detect (Pitch + Cues)</option>
                    <option value="male">Male (पुल्लिंग)</option>
                    <option value="female">Female (स्त्रीलिंग)</option>
                  </select>
                </label>
              </div>
              <label className="block space-y-1 text-slate-300">
                <span>Non-Owner Voice Policy</span>
                <select value={draft.speaker_policy || "owner_only"} onChange={(e) => setField("speaker_policy", e.target.value)} className="w-full rounded-lg bg-slate-900 border border-white/10 px-2.5 py-1.5 text-white">
                  <option value="owner_only">Owner Only (Blocks TV, YouTube &amp; Bystanders locally)</option>
                  <option value="allow_guest_basic">Allow Guest Basic Mode (Hides private notes/memories/PC actions)</option>
                </select>
              </label>
              <ToggleRow
                label="Acoustic Triggers (Finger Snap &amp; Hand Clap)"
                desc="Trigger actions with single/double snap or clap (local NumPy DSP, zero quota)."
                checked={Boolean(draft.sound_triggers_enabled ?? false)}
                onChange={(v) => setField("sound_triggers_enabled", v)}
              />
              <ToggleRow
                label="Double-Only Mode (Noisy Rooms)"
                desc="Require double snap/clap to prevent accidental fan or background triggers."
                checked={Boolean(draft.sound_trigger_double_only ?? false)}
                onChange={(v) => setField("sound_trigger_double_only", v)}
              />
            </div>
          )}

          {cat === "camera" && (
            <div className="space-y-3 text-xs">
              <h3 className="text-sm font-semibold text-white">Camera, Smart Auto-Gaze &amp; Hand Gestures</h3>
              <label className="block space-y-1 text-slate-300">
                <span>Gaze Tracking Mode</span>
                <select value={draft.gaze_mode || "auto"} onChange={(e) => setField("gaze_mode", e.target.value)} className="w-full rounded-lg bg-slate-900 border border-white/10 px-2.5 py-1.5 text-white">
                  <option value="auto">Smart Auto-Switch (Mouse Cursor ↔ Camera Eye)</option>
                  <option value="cursor">Follow Desktop Mouse Cursor Only</option>
                  <option value="eye">Camera Eye-Tracking Only</option>
                  <option value="off">Off (Auto-camera still wakes on visual questions)</option>
                </select>
              </label>
              <label className="block space-y-1 text-slate-300">
                <span>Auto-Switch Idle Delay ({draft.auto_gaze_idle_ms ?? 2500} ms)</span>
                <input type="range" min={1000} max={6000} step={250} value={draft.auto_gaze_idle_ms ?? 2500} onChange={(e) => setField("auto_gaze_idle_ms", Number(e.target.value))} className="w-full accent-cyan-400" />
              </label>
              <ToggleRow
                label="Custom Hand Gesture Control"
                desc="Detect palm, fist, thumbs up/down, victory, wave & swipe locally on the same camera."
                checked={Boolean(draft.gesture_enabled ?? false)}
                onChange={(v) => setField("gesture_enabled", v)}
              />
              <ToggleRow
                label="Auto-Hide Mini-Browser When Idle"
                desc="Closes the floating overlay browser automatically when nothing is playing."
                checked={Boolean(draft.mini_browser_auto_hide_idle ?? false)}
                onChange={(v) => setField("mini_browser_auto_hide_idle", v)}
              />
            </div>
          )}

          {cat === "privacy" && (
            <div className="space-y-2 text-xs">
              <h3 className="text-sm font-semibold text-white">Context Privacy &amp; Google Drive Backup</h3>
              <ToggleRow label="Share Active Window Metadata" desc="Sensitive banking/OTP/incognito titles are always redacted." checked={Boolean(draft.ctx_share_active_window ?? true)} onChange={(v) => setField("ctx_share_active_window", v)} />
              <ToggleRow label="Share Ongoing Tasks &amp; Calendar" desc="Includes active goals &amp; local .ics schedule only." checked={Boolean(draft.ctx_share_calendar ?? true)} onChange={(v) => setField("ctx_share_calendar", v)} />
              <ToggleRow label="Location Awareness (Manual Opt-in Only)" desc="OFF by default. Never silently queries GPS or IP." checked={Boolean(draft.ctx_share_location ?? false)} onChange={(v) => setField("ctx_share_location", v)} />
              <ToggleRow label="Google Drive Auto-Backup Sync" desc="WAL-safe SQLite + JSON snapshots (API keys NEVER exported)." checked={Boolean(draft.drive_sync_enabled ?? true)} onChange={(v) => setField("drive_sync_enabled", v)} />
              <ToggleRow label="Encrypt Drive Backups (AES-256-GCM)" desc="Save passphrase-locked .holibak bundles instead of plaintext JSON." checked={Boolean(draft.drive_sync_encrypt ?? false)} onChange={(v) => setField("drive_sync_encrypt", v)} />
              <div className="flex items-center gap-2 pt-2 flex-wrap">
                <button
                  onClick={async () => {
                    const pick = await (window as any).holiDesktop?.pickBackupDir?.();
                    if (pick?.ok && pick.path) {
                      setField("drive_sync_folder", pick.path);
                      await apiV413.syncConfig({ folder: pick.path });
                    }
                  }}
                  className="px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/15"
                >
                  Pick Drive / Backup Folder
                </button>
                <button onClick={async () => { const r = await apiV413.syncNow(); setSavedMsg(r.ok ? "Drive backup synced ✓" : r.error); }} className="px-3 py-1.5 rounded-lg bg-emerald-500/25 text-emerald-200">
                  Sync Now
                </button>
                <span className="text-slate-400 truncate max-w-xs">{draft.drive_sync_folder || syncStat?.active_folder || "Auto-detect pending"}</span>
              </div>
            </div>
          )}

          {cat === "power" && (
            <div className="space-y-1">
              <h3 className="text-sm font-semibold text-white mb-2">Power Features (Easy ON/OFF Toggles)</h3>
              <ToggleRow label="Smart Clipboard History" desc="Ctrl+Shift+V local history (auto-skips API keys/OTP/passwords)." checked={Boolean(draft.clipboard_history_enabled ?? true)} onChange={(v) => setField("clipboard_history_enabled", v)} />
              <ToggleRow label="Local Wi-Fi Mobile Companion (QR)" desc="Opt-in LAN-only token-authenticated phone control page." checked={Boolean(draft.mobile_companion_enabled ?? false)} onChange={(v) => setField("mobile_companion_enabled", v)} />
              <ToggleRow label="Downloads Folder Watchdog" desc="Checks SHA-256 and flags risky executables/archives." checked={Boolean(draft.downloads_watchdog_enabled ?? false)} onChange={(v) => setField("downloads_watchdog_enabled", v)} />
              <ToggleRow label="Code &amp; Terminal Error Watcher" desc="Opt-in watcher explaining Python/TS/PowerShell errors." checked={Boolean(draft.error_watcher_enabled ?? false)} onChange={(v) => setField("error_watcher_enabled", v)} />
              <ToggleRow label="Hydration &amp; 20-20-20 Eye-Care Reminders" desc="Gentle wellness nudges during long screen sessions." checked={Boolean(draft.eye_care_reminders_enabled ?? false)} onChange={(v) => setField("eye_care_reminders_enabled", v)} />
              <ToggleRow label="Mute Non-Urgent Popups in Focus Mode" desc="Silences distractions during Pomodoro sessions." checked={Boolean(draft.focus_mute_popups ?? true)} onChange={(v) => setField("focus_mute_popups", v)} />
            </div>
          )}

          {cat === "system" && (
            <div className="space-y-3 text-xs">
              <h3 className="text-sm font-semibold text-white">System &amp; Advanced Settings</h3>
              <p className="text-slate-400">Open the original full engine settings for Ollama, SafetyGate, Nut bridge, VRM, OmniParser, or Execution Sandbox.</p>
              {onOpenClassic && (
                <button onClick={onOpenClassic} className="px-3 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-white">
                  Toggle Classic Advanced Settings View
                </button>
              )}
            </div>
          )}

          {/* Sticky Save Bar */}
          <div className="pt-3 border-t border-white/10 flex items-center justify-between gap-2">
            <span className="text-xs text-emerald-300">{savedMsg}</span>
            <button onClick={() => void saveAll()} className="px-4 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs flex items-center gap-1.5">
              <Save className="w-3.5 h-3.5" /> Save Settings
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
