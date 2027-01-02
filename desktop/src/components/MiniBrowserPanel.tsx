import { useEffect, useState } from "react";
import { Bookmark, ExternalLink, Globe, Play, Search, Trash2, X } from "lucide-react";
import { apiV413 } from "../lib/api";

interface Props {
  initialQuery?: string;
  onClose?: () => void;
  compact?: boolean;
}

export function MiniBrowserPanel({ initialQuery = "", onClose, compact = false }: Props) {
  const [query, setQuery] = useState(initialQuery);
  const [tab, setTab] = useState<"results" | "reader" | "notes">("results");
  const [results, setResults] = useState<{ videos: any[]; websites: any[]; demos: any[] }>({ videos: [], websites: [], demos: [] });
  const [reader, setReader] = useState<any>(null);
  const [embedUrl, setEmbedUrl] = useState("");
  const [notes, setNotes] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const runSearch = async (q: string) => {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const res = await apiV413.discoverySearch(q.trim());
      setResults({ videos: res.videos || [], websites: res.websites || [], demos: res.demos || [] });
      setTab("results");
      if (res.videos?.[0]?.embed_url && /video|play|dikhao/i.test(q)) {
        setEmbedUrl(res.videos[0].embed_url);
      }
    } finally {
      setLoading(false);
    }
  };

  const openReader = async (url: string) => {
    setLoading(true);
    try {
      const res = await apiV413.discoveryReader(url);
      setReader(res);
      setTab("reader");
    } finally {
      setLoading(false);
    }
  };

  const loadNotes = async () => {
    try {
      const res = await apiV413.listPinnedNotes();
      setNotes(res.notes || []);
    } catch {}
  };

  useEffect(() => {
    void loadNotes();
    if (initialQuery) void runSearch(initialQuery);
  }, [initialQuery]);

  const openExternal = (url: string) => {
    const desk = (window as any).holiDesktop;
    if (desk?.openExternal) void desk.openExternal(url);
    else window.open(url, "_blank", "noopener");
  };

  return (
    <div className={`liquid-glass flex flex-col border border-white/15 bg-[#090d14]/95 text-white ${compact ? "h-screen w-full" : "rounded-2xl max-h-[540px]"}`}>
      <div className="flex items-center gap-2 px-3 py-2 border-b border-white/10">
        <Globe className="w-4 h-4 text-cyan-400 shrink-0" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void runSearch(query)}
          placeholder="Search videos, articles or web..."
          className="flex-1 bg-white/5 border border-white/10 rounded-lg px-2.5 py-1 text-xs outline-none focus:border-cyan-400"
        />
        <button onClick={() => void runSearch(query)} className="px-2.5 py-1 rounded-lg bg-cyan-500/25 hover:bg-cyan-500/35 text-xs flex items-center gap-1">
          <Search className="w-3.5 h-3.5" /> Go
        </button>
        {onClose && (
          <button onClick={onClose} className="p-1 rounded-lg hover:bg-white/10 text-slate-300" title="Close Mini-Browser">
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      <div className="flex gap-1 px-3 py-1.5 border-b border-white/10 text-xs">
        {(["results", "reader", "notes"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-2.5 py-1 rounded-md capitalize ${tab === t ? "bg-cyan-500/25 text-white" : "text-slate-400 hover:text-white"}`}
          >
            {t}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-2 text-xs">
        {loading && <div className="text-slate-400 animate-pulse">Loading...</div>}
        {embedUrl && tab === "results" && (
          <div className="space-y-1">
            <iframe
              src={embedUrl}
              title="Video preview"
              sandbox="allow-scripts allow-presentation allow-popups"
              className="w-full h-44 rounded-xl border border-white/10 bg-black"
              allowFullScreen
            />
            <button onClick={() => setEmbedUrl("")} className="text-[11px] text-slate-400 hover:text-white">Hide video player</button>
          </div>
        )}
        {tab === "results" && (
          <>
            {[...results.videos, ...results.websites, ...results.demos].map((item, i) => (
              <div key={i} className="p-2.5 rounded-xl bg-white/5 border border-white/10 space-y-1">
                <div className="font-semibold text-white">{item.title}</div>
                <div className="text-slate-400 line-clamp-2">{item.snippet}</div>
                <div className="flex items-center gap-2 pt-1 flex-wrap">
                  {item.embed_url && (
                    <button onClick={() => setEmbedUrl(item.embed_url)} className="px-2 py-0.5 rounded bg-pink-500/25 text-pink-200 flex items-center gap-1">
                      <Play className="w-3 h-3" /> Play Here
                    </button>
                  )}
                  <button onClick={() => void openReader(item.url)} className="px-2 py-0.5 rounded bg-cyan-500/20 text-cyan-200">Reader</button>
                  <button onClick={() => openExternal(item.url)} className="px-2 py-0.5 rounded bg-white/10 text-slate-200 flex items-center gap-1">
                    <ExternalLink className="w-3 h-3" /> Browser
                  </button>
                  <button
                    onClick={async () => {
                      await apiV413.addPinnedNote({ title: item.title, url: item.url, domain: item.domain, category: item.category, snippet: item.snippet });
                      void loadNotes();
                    }}
                    className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-200 flex items-center gap-1"
                  >
                    <Bookmark className="w-3 h-3" /> Pin
                  </button>
                </div>
              </div>
            ))}
            {!loading && results.videos.length === 0 && results.websites.length === 0 && (
              <div className="text-slate-400 py-6 text-center">Search anything or ask Holi: “Show me a video about...”</div>
            )}
          </>
        )}
        {tab === "reader" && (
          <div className="space-y-2">
            {reader?.ok ? (
              <>
                <div className="flex items-center justify-between">
                  <h4 className="font-semibold text-sm">{reader.title}</h4>
                  <button onClick={() => openExternal(reader.url)} className="px-2 py-0.5 rounded bg-white/10 text-slate-200 flex items-center gap-1">
                    <ExternalLink className="w-3 h-3" /> Open
                  </button>
                </div>
                <p className="text-slate-300 leading-relaxed whitespace-pre-wrap">{reader.text}</p>
              </>
            ) : (
              <div className="text-amber-300">{reader?.error || "Click Reader on any search result."}</div>
            )}
          </div>
        )}
        {tab === "notes" && (
          <div className="space-y-2">
            {notes.map((n) => (
              <div key={n.id} className="p-2 rounded-xl bg-white/5 border border-white/10 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="font-medium truncate">{n.title}</div>
                  <div className="text-slate-400 truncate">{n.url}</div>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <button onClick={() => openExternal(n.url)} className="p-1 rounded hover:bg-white/10"><ExternalLink className="w-3.5 h-3.5" /></button>
                  <button onClick={async () => { await apiV413.deletePinnedNote(n.id); void loadNotes(); }} className="p-1 rounded hover:bg-rose-500/20 text-rose-300"><Trash2 className="w-3.5 h-3.5" /></button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
