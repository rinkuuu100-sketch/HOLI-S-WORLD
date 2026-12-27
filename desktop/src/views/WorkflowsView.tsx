import React, { useState } from "react";
import { Award, CheckCircle2, Loader2, Play, ShieldCheck, Trash2, Zap } from "lucide-react";
import { Badge, modalityTone } from "../components/Badge";
import type { ActionReceipt, CompiledWorkflow, EvalResult } from "../types/holi";

interface Props {
  workflows: CompiledWorkflow[];
  receipts: ActionReceipt[];
  evals: EvalResult[];
  onReplay: (wfId: string, backend: string) => Promise<any>;
  onDelete: (wfId: string) => Promise<void>;
  onRunEval: () => Promise<void>;
}

export function WorkflowsView({ workflows, receipts, evals, onReplay, onDelete, onRunEval }: Props) {
  const [replayOut, setReplayOut] = useState<any | null>(null);
  const [busyEval, setBusyEval] = useState(false);
  const [busyWf, setBusyWf] = useState<string | null>(null);

  const handleReplay = async (wfId: string) => {
    setBusyWf(wfId);
    try {
      const res = await onReplay(wfId, "dry_run_sandbox");
      setReplayOut(res);
    } finally {
      setBusyWf(null);
    }
  };

  const handleEval = async () => {
    setBusyEval(true);
    try {
      await onRunEval();
    } finally {
      setBusyEval(false);
    }
  };

  const latestEval = evals[0];

  return (
    <div className="space-y-5">
      {/* Compiled Workflows (OpenAdapt) */}
      <div className="glass-panel rounded-2xl p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white">Compiled Workflows (OpenAdapt Zero-LLM Replay)</h2>
            <p className="text-xs text-slate-400">
              Deterministic workflows with pre-click anchor checks, readback verification, and SHA-256 receipts.
            </p>
          </div>
          <Badge tone="emerald">
            <Zap className="h-3 w-3" /> 0 LLM Calls on Replay
          </Badge>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {workflows.map((wf) => (
            <div key={wf.id} className="rounded-xl border border-slate-800 bg-[#0F131F] p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-white">{wf.name}</h3>
                  <p className="mt-1 text-xs text-slate-400">{wf.description}</p>
                </div>
                <Badge tone="cyan">{wf.verified_runs} verified</Badge>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {wf.steps.map((s) => (
                  <Badge key={s.step_index} tone={modalityTone(s.modality)}>
                    {s.step_index + 1}. {s.target_label}
                  </Badge>
                ))}
              </div>
              <div className="mt-4 flex items-center justify-between">
                <span className="font-mono text-[10px] text-slate-500">{wf.id}</span>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => onDelete(wf.id)}
                    className="rounded-lg border border-slate-700 p-1.5 text-slate-400 hover:border-rose-500/40 hover:text-rose-300"
                    title="Delete workflow"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={() => handleReplay(wf.id)}
                    disabled={busyWf === wf.id}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 px-3 py-1.5 text-xs font-medium text-emerald-200 ring-1 ring-emerald-500/40 hover:bg-emerald-500/30"
                  >
                    {busyWf === wf.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
                    Replay (0 LLM)
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>

        {replayOut && (
          <div className="mt-4 rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-3">
            <div className="mb-1 flex items-center justify-between text-xs font-semibold text-emerald-200">
              <span>Replay finished: {replayOut.workflow_name} (LLM calls: {replayOut.llm_calls})</span>
              <span>{replayOut.latency_ms} ms</span>
            </div>
            <div className="space-y-1 font-mono text-[11px] text-slate-300">
              {replayOut.steps.map((s: any) => (
                <div key={s.step_index} className="flex items-center justify-between">
                  <span>#{s.step_index + 1} {s.target_label} ({s.status})</span>
                  <span className="text-emerald-400">{s.receipt_hash.slice(0, 18)}...</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Offline Benchmark (OpenCUA AgentNetBench style) */}
      <div className="glass-panel rounded-2xl p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-white">
              <Award className="h-4 w-4 text-orange-400" />
              Offline Evaluator (OpenCUA AgentNetBench Style)
            </h2>
            <p className="text-xs text-slate-400">
              Score SoM grounding, resilient browser selectors, safety classification, and receipt determinism.
            </p>
          </div>
          <button
            onClick={handleEval}
            disabled={busyEval}
            className="holi-gradient-bg inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold text-white"
          >
            {busyEval ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            Run CoreBench
          </button>
        </div>

        {latestEval ? (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border border-slate-800 bg-[#0F131F] p-3">
                <div className="text-[11px] text-slate-400">Action Accuracy</div>
                <div className="mt-1 text-xl font-bold text-emerald-300">{latestEval.action_accuracy}%</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-[#0F131F] p-3">
                <div className="text-[11px] text-slate-400">Grounding Hit Rate</div>
                <div className="mt-1 text-xl font-bold text-pink-300">{latestEval.grounding_hit_rate}%</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-[#0F131F] p-3">
                <div className="text-[11px] text-slate-400">Tasks Passed</div>
                <div className="mt-1 text-xl font-bold text-cyan-300">{latestEval.passed_tasks}/{latestEval.total_tasks}</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-[#0F131F] p-3">
                <div className="text-[11px] text-slate-400">Avg Latency</div>
                <div className="mt-1 text-xl font-bold text-orange-300">{latestEval.avg_latency_ms}ms</div>
              </div>
            </div>
            <div className="space-y-2">
              {latestEval.details.map((d, i) => (
                <div key={i} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-[#0C101A] px-3 py-2 text-xs">
                  <div>
                    <div className="flex items-center gap-2 font-medium text-slate-100">
                      <CheckCircle2 className={`h-3.5 w-3.5 ${d.passed ? "text-emerald-400" : "text-rose-400"}`} />
                      {d.task}
                      <Badge tone="violet">{d.source_inspo}</Badge>
                    </div>
                    <p className="mt-0.5 text-[11px] text-slate-400">{d.note}</p>
                  </div>
                  <Badge tone={d.passed ? "emerald" : "red"}>{d.score}%</Badge>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <p className="text-xs text-slate-500">Click "Run CoreBench" to execute offline accuracy benchmarks.</p>
        )}
      </div>

      {/* Receipts */}
      <div className="glass-panel rounded-2xl p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          SHA-256 Action Receipts ({receipts.length})
        </h3>
        <div className="max-h-56 space-y-1.5 overflow-y-auto pr-1 font-mono text-[11px]">
          {receipts.length === 0 ? (
            <p className="text-slate-500">Replay a workflow above to generate cryptographic write receipts.</p>
          ) : (
            receipts.map((r) => (
              <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#0C101A] px-3 py-2">
                <span className="text-slate-300">
                  {r.action_type} • anchor:{r.anchor_verified ? "OK" : "FAIL"} • {r.status}
                </span>
                <span className="text-emerald-400">{r.sha256_hash.slice(0, 28)}...</span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
