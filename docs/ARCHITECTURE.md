# Holi (होली) — Architecture & 14-Source Synthesis

Target Platform: **Windows 10/11 (64-bit / x64)**

```mermaid
flowchart TD
    UI["Holi Desktop Studio (Electron win32-x64 + React + Vite + TS)"]
    API["FastAPI + WebSocket Core (backend/holi/api)"]
    ORCH["Orchestrator & Safety Gate (holi/agents/orchestrator.py)"]
    PLAN["Manager + UFO3 DAG Planner (holi/agents/planner.py)"]
    ROUTER["Mano-P Fast/Slow + OpenGCUA 5-Layer Router (holi/agents/router.py)"]
    WORKER["Thought->Action Worker (holi/agents/worker.py)"]
    MEM["Agent-S Experience Memory + SQLite FTS (holi/agents/memory.py)"]

    subgraph MOG["Mixture of Grounding (holi/grounding)"]
        UIA["Windows UIA Tree (UFO3)"]
        SOM["Set-of-Mark Parser (OmniParser V2 Plug-in + Built-in)"]
        OCR["OCR Text Span Grounder"]
        CAP["DPI-Aware Screen Capture"]
    end

    subgraph CTRL["Unified Control & Execution (holi/control)"]
        DRV["Win32 SendInput + Eased Mouse (nut.js style)"]
        NUT["Optional TS nut.js Bridge (bridges/nut-bridge)"]
        CODE["PowerShell / CMD / Python Runner (Open Interpreter)"]
        WEB["Playwright DOM-Indexed + Resilient Web Engine (browser-use / Skyvern concept)"]
        SBX["Execution Backend Switcher: Live | Sandbox | E2B"]
    end

    subgraph WF["Workflows, Receipts & Eval (holi/workflows)"]
        REC["Demo & Trajectory Recorder (OpenAdapt / OpenCUA)"]
        COMP["Deterministic Zero-LLM Compiler"]
        REP["Verified Replayer + SHA-256 Receipts"]
        EVAL["Offline Evaluator (AgentNetBench style)"]
    end

    MCP["MCP Server Manifest & Tool Bridge (holi/mcp)"]

    UI <-->|"REST + WebSocket"| API
    API --> ORCH
    ORCH --> PLAN
    ORCH --> ROUTER
    ROUTER --> WORKER
    WORKER <--> MEM
    WORKER --> MOG
    WORKER --> CTRL
    CTRL --> SBX
    DRV -.->|"Optional JSON-RPC"| NUT
    ORCH --> WF
    COMP --> MCP
    MOG --> MCP
```

## Module-by-Module Mapping

1. **`backend/holi/core/`**
   - `config.py`: Pydantic settings persisted to `%APPDATA%\Holi\config.json` on Windows x64 (with `HOLI_DATA_DIR` override).
   - `safety.py`: Risk classifier (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), kill-switch token, approval queue, protected command patterns.
   - `llm.py`: Multi-provider VLM/LLM router (Gemini, OpenAI, Anthropic, Local Ollama / OpenAI-compatible edge server, plus built-in Offline Demo brain so every feature works without API keys).
   - `storage.py`: SQLite WAL database (`runs`, `steps`, `trajectories`, `workflows`, `receipts`, `memories`, `eval_results`).
   - `events.py`: Thread-safe async EventBus broadcasting live agent events to Electron over WebSocket.

2. **`backend/holi/grounding/`**
   - `capture.py`: DPI-aware capture (`SetProcessDpiAwarenessContext` on Windows x64), `mss` fast frames, synthetic test-frame generator for Sandbox mode, `[0..1000]` normalized ↔ physical pixel mapping.
   - `windows_uia.py`: Microsoft UFO³-inspired Win32 UI Automation inspector (`pywinauto` / `uiautomation` on Windows x64, structured window list & control bounding boxes).
   - `som_parser.py`: OmniParser V2-compatible Set-of-Mark pipeline. Supports optional local OmniParser V2 detector/captioner endpoint or weights directory, plus a zero-dependency built-in PIL/NumPy/edge-contour + UIA annotator that draws crisp numbered badges and produces an element table out of the box.
   - `ocr_grounder.py`: Optional `rapidocr_onnxruntime` / `pytesseract` integration for text-span grounding.

3. **`backend/holi/control/`**
   - `desktop_driver.py`: Native Windows x64 `ctypes` `SendInput` driver with smooth ease-in-out bezier mouse curves (`nut.js` inspiration), hotkey parsing, clipboard read/write, and optional JSON-RPC handoff to `bridges/nut-bridge`.
   - `code_runner.py`: Open Interpreter-style executor for PowerShell (`pwsh.exe` / `powershell.exe`), `cmd.exe`, and Python (`sys.executable`) with real-time streaming stdout/stderr, timeout guards, and risk analysis.
   - `browser_agent.py`: `browser-use`-inspired Playwright DOM element indexer (`[1] <button> Sign in`, `[2] <input> Email`) plus clean-room resilient multi-strategy navigation/form extraction (semantic label → role/ARIA → CSS/text → vision fallback, retry policies, schema validation).
   - `sandbox.py`: E2B Open Computer Use-inspired backend selector supporting `dry_run_sandbox`, `local_windows`, and `remote_e2b` (configurable REST endpoint).

4. **`backend/holi/agents/`**
   - `planner.py`: Hierarchical Manager + UFO³ DAG task graph builder with proactive step status tracking and replanning on failure.
   - `router.py`: Mano-P Fast/Slow dual-system router + OpenGCUA 5-layer modality selector (`CODE`, `GUI_UIA`, `GUI_SOM`, `BROWSER`, `WORKFLOW`, `MCP`).
   - `worker.py`: UI-TARS-1.5 `Thought → Action` executor that queries Mixture-of-Grounding, checks Safety Gate, dispatches control actions, and verifies post-action state.
   - `memory.py`: Agent S episodic experience store (high-level task plans & low-level app playbooks indexed via SQLite).
   - `orchestrator.py`: Lifecycle controller supporting Start, Pause, Resume, Approve/Deny, Step-through, and Emergency Kill.

5. **`backend/holi/workflows/`**
   - `recorder.py`: OpenAdapt + OpenCUA trajectory recorder capturing actions, bounding boxes, surface fingerprints, and pre-click anchor text.
   - `compiler.py`: Compiles recorded trajectories into deterministic, parameterized JSON workflow specs runnable with **zero LLM calls**.
   - `replayer.py`: Replays workflows with pre-write context anchor verification, post-write readback verification, and cryptographic **SHA-256 action receipts**.
   - `evaluator.py`: AgentNetBench-inspired offline evaluator comparing predicted trajectories against ground-truth specs (accuracy, grounding IoU/hit-rate, latency, LLM call reduction).

6. **`backend/holi/mcp/`**
   - `server.py`: Exposes built-in Holi tools (`holi_parse_screen`, `holi_run_code`, `holi_click_element`, `holi_browser_inspect`) and every compiled workflow as MCP-compatible JSON-RPC 2.0 tool manifests.

7. **`desktop/` (Electron win32-x64 + React 18 + Vite + TypeScript + Tailwind)**
   - Modern obsidian studio aesthetic with subtle Holi prism accents (saffron `#FF7A18`, magenta `#EC4899`, cyan `#06B6D4`, emerald `#10B981`), full Hindi (`हिन्दी`) / English bilingual UI toggle, smooth micro-interactions, and Windows x64 NSIS + Portable build config.
