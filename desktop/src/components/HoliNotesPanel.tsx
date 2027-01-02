import { useEffect, useRef, useState } from "react";
import {
  CheckSquare,
  Download,
  FolderPlus,
  Lock,
  PenTool,
  Pin,
  Plus,
  RotateCcw,
  Save,
  Search,
  Star,
  Trash2,
} from "lucide-react";
import { apiV413 } from "../lib/api";

export function HoliNotesPanel() {
  const [folders, setFolders] = useState<any[]>([]);
  const [notes, setNotes] = useState<any[]>([]);
  const [selectedFolder, setSelectedFolder] = useState<string>("");
  const [inTrash, setInTrash] = useState(false);
  const [search, setSearch] = useState("");
  const [activeNote, setActiveNote] = useState<any>(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [template, setTemplate] = useState("blank");
  const [checklist, setChecklist] = useState<Array<{ text: string; done: boolean }>>([]);
  const [newCheck, setNewCheck] = useState("");
  const [newFolderName, setNewFolderName] = useState("");
  const [showCanvas, setShowCanvas] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const drawingRef = useRef(false);

  const loadAll = async () => {
    try {
      const [fRes, nRes] = await Promise.all([
        apiV413.npFolders(),
        apiV413.npListNotes(selectedFolder, inTrash, search),
      ]);
      setFolders(fRes.folders || []);
      setNotes(nRes.notes || []);
    } catch {}
  };

  useEffect(() => {
    void loadAll();
  }, [selectedFolder, inTrash, search]);

  const selectNote = (n: any) => {
    setActiveNote(n);
    setTitle(n.title || "");
    setContent(n.content || "");
    setTemplate(n.template || "blank");
    setChecklist(n.checklist || []);
    setShowCanvas(false);
  };

  const createNote = async () => {
    const res = await apiV413.npCreateNote({
      title: "New Note",
      content: "",
      folder_id: selectedFolder || null,
      template: "blank",
    });
    if (res?.note) {
      selectNote(res.note);
      void loadAll();
      setStatusMsg("Created & synced locally");
    }
  };

  const saveActive = async () => {
    if (!activeNote) return;
    await apiV413.npUpdateNote(activeNote.id, { title, content, template, checklist });
    setStatusMsg("Saved ✓");
    setTimeout(() => setStatusMsg(""), 1800);
    void loadAll();
  };

  const createFolder = async () => {
    if (!newFolderName.trim()) return;
    await apiV413.npCreateFolder(newFolderName.trim(), selectedFolder || null);
    setNewFolderName("");
    void loadAll();
  };

  const exportMd = async () => {
    if (!activeNote) return;
    const res = await apiV413.npExport(activeNote.id, "md");
    if (res?.content) {
      const blob = new Blob([res.content], { type: "text/markdown" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = res.filename || "note.md";
      a.click();
      URL.revokeObjectURL(url);
    }
  };

  const onCanvasMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!drawingRef.current || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const ctx = canvasRef.current.getContext("2d");
    if (!ctx) return;
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2.5;
    ctx.lineCap = "round";
    ctx.lineTo(e.clientX - rect.left, e.clientY - rect.top);
    ctx.stroke();
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 h-full min-h-[560px]">
      {/* Folders Sidebar */}
      <aside className="lg:col-span-3 liquid-glass rounded-2xl p-3 border border-white/10 flex flex-col gap-2">
        <div className="text-xs font-semibold text-slate-300 uppercase tracking-wider px-1">Folders</div>
        <button
          onClick={() => { setInTrash(false); setSelectedFolder(""); }}
          className={`text-left px-3 py-1.5 rounded-lg text-xs ${!inTrash && !selectedFolder ? "bg-cyan-500/25 text-white" : "text-slate-300 hover:bg-white/5"}`}
        >
          All Notes
        </button>
        <div className="space-y-1 max-h-60 overflow-y-auto">
          {folders.map((f) => (
            <button
              key={f.id}
              onClick={() => { setInTrash(false); setSelectedFolder(f.id); }}
              className={`w-full text-left px-3 py-1.5 rounded-lg text-xs truncate ${!inTrash && selectedFolder === f.id ? "bg-cyan-500/25 text-white" : "text-slate-300 hover:bg-white/5"}`}
              title={f.path}
            >
              {f.path || f.name}
            </button>
          ))}
        </div>
        <div className="flex gap-1 pt-1">
          <input
            value={newFolderName}
            onChange={(e) => setNewFolderName(e.target.value)}
            placeholder="Sub-folder..."
            className="flex-1 min-w-0 rounded-lg bg-white/5 border border-white/10 px-2 py-1 text-xs text-white"
          />
          <button onClick={() => void createFolder()} className="p-1.5 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/35 text-cyan-200" title="Add folder">
            <FolderPlus className="w-3.5 h-3.5" />
          </button>
        </div>
        <button
          onClick={() => setInTrash((v) => !v)}
          className={`mt-auto text-left px-3 py-1.5 rounded-lg text-xs flex items-center gap-2 ${inTrash ? "bg-rose-500/25 text-rose-200" : "text-slate-400 hover:bg-white/5"}`}
        >
          <Trash2 className="w-3.5 h-3.5" /> Trash (30d)
        </button>
      </aside>

      {/* Notes List */}
      <section className="lg:col-span-3 liquid-glass rounded-2xl p-3 border border-white/10 flex flex-col gap-2">
        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search notes..."
              className="w-full pl-8 pr-2 py-1.5 rounded-lg bg-white/5 border border-white/10 text-xs text-white"
            />
          </div>
          {!inTrash && (
            <button onClick={() => void createNote()} className="p-1.5 rounded-lg bg-pink-500/25 hover:bg-pink-500/40 text-white" title="New Note">
              <Plus className="w-4 h-4" />
            </button>
          )}
        </div>
        <div className="space-y-1.5 overflow-y-auto flex-1">
          {notes.map((n) => (
            <div
              key={n.id}
              onClick={() => selectNote(n)}
              className={`p-2.5 rounded-xl cursor-pointer border text-xs transition ${
                activeNote?.id === n.id ? "bg-white/10 border-cyan-400/50" : "bg-white/5 border-white/10 hover:bg-white/10"
              }`}
            >
              <div className="flex items-center justify-between gap-1 font-semibold text-white">
                <span className="truncate">{n.title}</span>
                <span className="flex items-center gap-1 shrink-0">
                  {n.pinned && <Pin className="w-3 h-3 text-amber-400" />}
                  {n.favorite && <Star className="w-3 h-3 text-yellow-400" />}
                  {n.is_locked && <Lock className="w-3 h-3 text-rose-400" />}
                </span>
              </div>
              <div className="text-[11px] text-slate-400 line-clamp-2 mt-0.5">{n.is_locked ? "Locked note" : n.content || "Empty note"}</div>
            </div>
          ))}
          {notes.length === 0 && <div className="text-xs text-slate-500 text-center py-8">{inTrash ? "Trash is empty." : "No notes yet. Click + to create one!"}</div>}
        </div>
      </section>

      {/* Rich Editor */}
      <main className="lg:col-span-6 liquid-glass rounded-2xl p-4 border border-white/10 flex flex-col gap-3">
        {activeNote ? (
          <>
            <div className="flex items-center gap-2 flex-wrap">
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Note title..."
                className="flex-1 min-w-[160px] text-base font-semibold bg-transparent border-b border-white/10 pb-1 text-white outline-none focus:border-cyan-400"
              />
              <select
                value={template}
                onChange={(e) => setTemplate(e.target.value)}
                className="rounded-lg bg-slate-900/70 border border-white/10 px-2 py-1 text-xs text-white"
              >
                <option value="blank">Blank</option>
                <option value="lined">Lined</option>
                <option value="grid">Grid</option>
                <option value="daily">Daily Plan</option>
                <option value="meeting">Meeting Notes</option>
              </select>
              <button onClick={() => setShowCanvas((v) => !v)} className="p-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-cyan-300" title="Toggle Sketch Pad">
                <PenTool className="w-4 h-4" />
              </button>
              <button onClick={() => void exportMd()} className="p-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-200" title="Export Markdown">
                <Download className="w-4 h-4" />
              </button>
              {inTrash ? (
                <button onClick={async () => { await apiV413.npRestoreNote(activeNote.id); setActiveNote(null); void loadAll(); }} className="px-2.5 py-1 rounded-lg bg-emerald-500/25 text-emerald-200 text-xs flex items-center gap-1">
                  <RotateCcw className="w-3.5 h-3.5" /> Restore
                </button>
              ) : (
                <>
                  <button onClick={() => void saveActive()} className="px-3 py-1 rounded-lg bg-cyan-500/30 hover:bg-cyan-500/45 text-white text-xs flex items-center gap-1">
                    <Save className="w-3.5 h-3.5" /> Save
                  </button>
                  <button onClick={async () => { await apiV413.npTrashNote(activeNote.id); setActiveNote(null); void loadAll(); }} className="p-1.5 rounded-lg hover:bg-rose-500/20 text-rose-300" title="Move to Trash">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </>
              )}
            </div>

            {showCanvas && (
              <div className="space-y-1">
                <canvas
                  ref={canvasRef}
                  width={520}
                  height={160}
                  onMouseDown={(e) => {
                    drawingRef.current = true;
                    const rect = e.currentTarget.getBoundingClientRect();
                    const ctx = e.currentTarget.getContext("2d");
                    ctx?.beginPath();
                    ctx?.moveTo(e.clientX - rect.left, e.clientY - rect.top);
                  }}
                  onMouseUp={() => { drawingRef.current = false; }}
                  onMouseLeave={() => { drawingRef.current = false; }}
                  onMouseMove={onCanvasMove}
                  className="w-full h-36 rounded-xl bg-slate-950/80 border border-white/15 cursor-crosshair"
                />
                <button onClick={() => canvasRef.current?.getContext("2d")?.clearRect(0, 0, 520, 160)} className="text-[11px] text-slate-400 hover:text-white">
                  Clear Sketch
                </button>
              </div>
            )}

            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Write your note in Hindi, Hinglish, or English... (Ask Holi: 'Work/Projects mein save karo')"
              className="flex-1 min-h-[220px] rounded-xl bg-slate-950/40 border border-white/10 p-3 text-sm text-white outline-none focus:border-cyan-400/60 resize-none"
            />

            {/* Checklist */}
            <div className="space-y-1.5">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-300">
                <CheckSquare className="w-3.5 h-3.5 text-emerald-400" /> Checklist
              </div>
              {checklist.map((item, idx) => (
                <label key={idx} className="flex items-center gap-2 text-xs text-slate-200">
                  <input
                    type="checkbox"
                    checked={item.done}
                    onChange={(e) => setChecklist((prev) => prev.map((it, i) => (i === idx ? { ...it, done: e.target.checked } : it)))}
                  />
                  <span className={item.done ? "line-through text-slate-500" : ""}>{item.text}</span>
                </label>
              ))}
              <div className="flex gap-1.5">
                <input
                  value={newCheck}
                  onChange={(e) => setNewCheck(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && newCheck.trim()) {
                      setChecklist((p) => [...p, { text: newCheck.trim(), done: false }]);
                      setNewCheck("");
                    }
                  }}
                  placeholder="Add checklist item..."
                  className="flex-1 rounded-lg bg-white/5 border border-white/10 px-2.5 py-1 text-xs text-white"
                />
                <button
                  onClick={() => {
                    if (!newCheck.trim()) return;
                    setChecklist((p) => [...p, { text: newCheck.trim(), done: false }]);
                    setNewCheck("");
                  }}
                  className="px-2.5 py-1 rounded-lg bg-white/10 text-xs text-white"
                >
                  Add
                </button>
              </div>
            </div>
            {statusMsg && <div className="text-[11px] text-emerald-300">{statusMsg}</div>}
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center text-slate-400 text-sm gap-2">
            <p>Select a note or create a new one.</p>
            <p className="text-xs text-slate-500">Local SQLite WAL + Auto Google Drive Backup Sync enabled.</p>
          </div>
        )}
      </main>
    </div>
  );
}
