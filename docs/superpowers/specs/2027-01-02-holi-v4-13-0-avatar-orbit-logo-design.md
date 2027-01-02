# Holi v4.13.0 — Avatar, Orbit, Smart Auto-Gaze, Voice Controls & Brand Logo Design

**Date:** 2027-01-02
**Status:** **Approved & In Build (`feat/holi-v4-13-0`)** — all user prompts (`6.1`–`6.25`), 9 approved add-ons (`6.26`, Gaming Mode excluded), and 20 newly approved features (`6.28`) included with clean, organized UI hubs
**Target Platform:** Windows 10/11 (64-bit / x64)
**Target Repo:** `HOLI-S-WORLD` (branch `feat/holi-v4-13-0` from `holi-v4.0.0`, currently `v4.12.1`)
**Reference Repo:** `https://github.com/rinkuuu100-sketch/holi-avatar-and-orbit` (commit `f781b86`)
**Logo Asset:** Attached `photo-20270102-124225-xnlbpy.png` (`990 × 1024` RGBA PNG)

---

## 1. Intent & Why

`HOLI-S-WORLD` v4.12.1 ships the Windows x64 Electron desktop app, Python/FastAPI backend, live voice session, and a 1,634-line floating companion overlay. Meanwhile, `holi-avatar-and-orbit` upgrades Holi's floating avatar, orbit visualization, facial expressions, jhumka earring physics, customization controls, camera face/eye tracking, voice commands, sentiment analysis, and in-app discovery mini-browser.

The user requested:
1. Full native upgrade of `HOLI-S-WORLD` with `holi-avatar-and-orbit` (**Option 1**).
2. Integration of the attached Holi portrait logo across the app and Windows x64 packaging.
3. **Voice controls** (Hindi, Hinglish, English) to open/close the Mini-Browser and turn Eye Tracking (plus Cursor Gaze / Auto-Switch) ON/OFF.
4. **Smart Auto-Switch Gaze mode (`auto`)**: keep the webcam ON/warm while automatically switching Holi's gaze to follow the Windows desktop cursor whenever the user moves the mouse, and automatically shifting back to camera eye-tracking / live vision on the user when the mouse stops moving.
5. **Zero-permission auto-camera for visual questions**: whenever the user asks a visual question (*"main kaisa dikh raha hoon?"*, *"मैं कैसा दिख रहा हूं"*, *"mere haath mein kya hai?"*, *"ye dekhkar batao kya hai?"*, *"how do I look?"*, etc.), automatically activate the camera (without requiring manual toolbar toggle or permission popup), capture a settled frame, and analyze it via `/api/vision/identify`.
6. **Smart default main camera selection (HP Victus Ryzen 5 — HP Wide Vision HD Camera)**: auto-select the built-in primary laptop camera (`HP Wide Vision` / `Wide Vision` / `Integrated` / `HD Camera`) by default instead of virtual, IR/Hello, or phone-link cameras.
7. **Speaker gender detection & respectful grammatical addressing**: identify whether the active speaker is male or female from voice acoustics + spoken grammar cues (while keeping Holi's own first-person persona strictly feminine), addressing men in masculine Hindi/Hinglish (`"कैसे हो / कर रहे हो / गए हो"`) and women in feminine Hindi/Hinglish (`"कैसी हो / कर रही हो / गई हो"`), with neutral fallback when uncertain and manual/voice override.
8. **Advanced Long-Term Memory (15-capability local-first engine)**: persistent personal, episodic, semantic, preference, people/relationship (with privacy controls), cross-session context, intelligent hybrid retrieval, importance/usefulness prioritization, consolidation/dedupe, time-aware/chronological history, source/confidence tracking, edit/forget/delete with revisions, recurring topic/pattern detection, cross-conversation memory linking, and strict anti-hallucination guardrails.
9. **Google Drive Memory Backup & Sync**: keep SQLite as primary local store while safely syncing snapshots (`sqlite3.backup()` + portable JSON + SHA-256 manifest + rolling 10 snapshots) to Google Drive for Desktop or a user-chosen backup folder to eliminate data loss.
10. **Emotional Intelligence (11-capability probabilistic empathy engine)**: contextual mood estimation across `frustrated / excited / sad / confused / curious / stressed / happy / calm / tired / neutral`, patterns & triggers over time, voice prosody cues when supported, adaptive tone, practical-solution vs just-listening detection, emotionally significant memory tagging, sarcasm/humor nuance, zero repetitive generic motivation clichés, and strictly probabilistic inference (never claiming certainty).
11. **Advanced Reasoning & Autonomous Intelligence (11-capability upgrade on existing orchestrator)**: branching multi-step DAG planning, recursive complex-goal decomposition, task prioritization & intelligent multi-tool orchestration, autonomous execution of *approved* tasks, self-evaluation/error detection/recovery/self-correction, explicit result verification, persistent cross-session task checkpoints & interruption resume, alternative-approach replanning on failure, bounded multi-agent subtask delegation (with desktop cursor lock for GUI steps), and strict `proposed | attempted | completed_unverified | completed_verified | failed | interrupted` action-status honesty.
12. **Context Awareness (10-capability privacy-minimized broker)**: local time/date, ongoing tasks, foreground app/window metadata, registered project/file context, user-defined routines, local calendar/schedule (`.ics` import ready), opt-in-only location (OFF by default), ongoing conversation/goal linking, and strict per-source privacy toggles + sensitive-window redaction.
13. **Natural Conversational Intelligence (10-capability layer)**: adaptive turn-taking, instant barge-in interruption handling, smooth continuation & follow-ups, context-aware pauses/speaking pace, consistent voice & style, natural Hindi/Hinglish/English lock, incomplete-sentence & ongoing-subject tracking, anti-repetition, humor/ambiguity/indirect-intent handling, and seamless `listen | discuss | explain | act` mode switching.
14. **Personality & Relationship Continuity (7-capability cross-model persona)**: persistent core traits & tunable sliders, preferred communication style learning, personal boundaries & quiet hours, shared-experience continuity (synced with LTM), contextual humor/curiosity/initiative, unified `build_unified_persona_block()` across all AI models, and **user-approved-only** personality evolution proposals.
15. **Personal Assistant & Digital-Life Management (`assistant.py`)**: calendar/task/project management, smart reminders with Electron toast, draft-only email assistance (approval required to send), dry-run-first file organizer with undo receipts, cited research briefs, PKM notes, workflow/MCP automation, meeting prep & follow-up tracking, goal tracking & daily planning, and user-approved recurring routines.
16. **Learning & Personalization Engine (`learning_engine.py`)**: preference & recurring-workflow discovery, learning from corrections, successful-solution & repeated-mistake tracking, strategy improvement feedback to planner/router, reusable skills with reliability scoring, versioned user-approved learned rules, and **no unrestricted self-modification of critical application code**.
17. **Strict approval gate**: explain clearly what will change and how it will work, and **do not start building** until the user explicitly says `"Let's start build"`.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
1. **Upgrade version to `v4.13.0`** across `backend/holi/__init__.py`, `desktop/package.json`, `desktop/src/App.tsx`, and version references.
2. **Integrate the new Holi logo & Windows x64 icon set** across the Windows `.exe` / NSIS installer / uninstaller / portable build, desktop & Start Menu shortcuts, Electron `BrowserWindow` icon, HTML favicon, and top header brand mark in `App.tsx`.
3. **Upgrade the floating companion overlay** from 1,634 lines to the 3,564-line WebGL rig from `holi-avatar-and-orbit`, including the 3 new PNG assets (`holi-companion-clean.png`, `holi-jhumka-left.png`, `holi-jhumka-right.png`), jhumka gravity-pendulum physics, hair sway, bindi styles, visemes/lip-sync timeline, context mood, cursor/eye gaze tracking, Avatar/Orbit customization hooks, and toolbar buttons for Mini-Browser and Gaze modes.
4. **Keep Electron IPC fully functional** by guarding the overlay's web `postMessage` fallback (`if (!window.holiOverlay)`) and wiring all new IPC channels cleanly through `overlay-preload.cjs`, `preload.cjs`, and `main.cjs`.
5. **Implement Global Windows Cursor Tracking + Smart Auto-Switch Gaze (`off | cursor | eye | auto`)**:
   - Poll `screen.getCursorScreenPoint()` in `desktop/electron/main.cjs` (~30 Hz) only while `gazeMode` is `"cursor"` or `"auto"`.
   - In `"auto"` mode, keep the webcam **warm and running** (no stop/start flicker or repeated permission prompts). Moving the mouse past a small jitter deadband (`> 3 px`) immediately switches active gaze to the desktop cursor (`activeSource = "cursor"`). Once the mouse stays idle for `2.5 s` (configurable constant/setting), gaze smoothly shifts back to camera eye-tracking / live vision (`activeSource = "eye"`).
   - Expose clear visual feedback on the overlay dock & main toolbar showing the active source (`Auto · Cursor` vs `Auto · Eye`).
6. **Add Automatic Camera Activation (No Permission Prompt) & HP Victus Main Camera Default**:
   - Electron `main.cjs` silently auto-grants `"media"` / `"videoCapture"` / `"audioCapture"` for Holi's own local renderer origin (zero repeated permission popups inside the app; Windows OS camera privacy setting still governs OS-level access).
   - Visual-question intent detection (Hindi, Hinglish, English) triggers an **on-demand camera snapshot** even when `gazeMode === "off"`: auto-starts the default camera, waits ~`450 ms` for auto-exposure to settle (avoiding black first frames), sends the frame + the user's exact question to `POST /api/vision/identify`, and gracefully auto-releases the camera after `8 s` idle **only if** the user had not turned on `eye` or `auto` mode.
   - Smart default camera picker (`pickDefaultCameraDevice`) prioritizes **`HP Wide Vision` / `Wide Vision` / `Integrated` / `Built-in` / `HD Camera`** (targeting the user's **HP Victus Ryzen 5** main camera), deprioritizing `OBS`, `Virtual`, `DroidCam`, `Iriun`, `Snap`, `Phone Link`, `IR` / `Infrared` / `Windows Hello` / `Depth` cameras, and re-checking labels right after the first stream opens so virtual/IR cameras are never accidentally picked on Windows.
7. **Add Voice Speaker Gender Detection & Grammatical Addressing (3-Layer Pipeline)**:
   - Layer 1: Gemini Live native audio + explicit second-person gender rule in `session.py` (Holi stays feminine; neutral when uncertain).
   - Layer 2: Lightweight NumPy `SpeakerGenderEstimator` ($F_0$ pitch, `voice/security.py`).
   - Layer 3: `Auto | Male | Female` UI/voice override (spoken self-ID always wins).
8. **Add Advanced Long-Term Memory Engine (`backend/holi/core/long_term_memory.py` + `drive_sync.py`)**: all 15 capabilities locally in SQLite WAL (zero external vector DB, zero forced quota drain) + safe Google Drive Backup & Sync.
9. **Add Emotional Intelligence Engine (`backend/holi/core/emotional_intelligence.py` + unified `sentiment.py` + `VoiceProsodyAnalyzer`)**: all 11 probabilistic empathy capabilities.
10. **Upgrade Autonomous Reasoning & Orchestration (`backend/holi/agents/` + `StudioView`)**: branching DAGs, recursive decomposition, approval-gated autonomy, `evaluator.py`, persistent `run_checkpoints` & resume, `subagents.py` bounded concurrency, and honest action lifecycle states.
11. **Add Context Awareness Privacy Broker (`backend/holi/core/context_awareness.py`)**: all 10 capabilities with strict data minimization, sensitive-window redaction, routines, local calendar/`.ics`, and opt-in-only location (OFF by default).
12. **Add Natural Conversational Intelligence (`backend/holi/core/conversation_state.py` + `live/session.py` + frontend audio barge-in)**: all 10 turn-taking, interruption, subject tracking, anti-repetition, pacing, Hindi/Hinglish/English, and mode-switching capabilities.
13. **Add Personality & Relationship Continuity (`backend/holi/core/personality.py`)**: all 7 cross-model persona, boundary, shared-experience, and user-approved-only evolution capabilities.
14. **Add Personal Assistant & Digital-Life Management (`backend/holi/core/assistant.py`)**: tasks, projects, reminders, draft-only email help, dry-run file organizer with undo, research briefs, PKM, meeting prep/follow-ups, goals, daily plan, and user-approved routines.
15. **Add Learning & Personalization Engine (`backend/holi/core/learning_engine.py`)**: recurring workflow discovery, correction learning, solution/mistake memory, strategy scoring, reusable skills with reliability metrics, versioned user-approved rules, and hard prohibition on unrestricted self-modification of source code.
16. **Add Voice Controls for Mini-Browser, Gaze Toolbar, Memory, Reminders & Persona** (Hindi / Hinglish / English).
17. **Port the 4 React components & 3 utility modules** into `desktop/src/` on React 18 / Tailwind 3 / Vite 6 / TypeScript 5.7, preserve all existing `HOLI-S-WORLD` views (enhancing `Voice`, `Studio`, `Memory`, `Flows`, and `Settings`, plus adding a clean `Assistant` hub or sub-view), keep everything inside the single Python FastAPI backend, and preserve Windows x64 `.exe` packaging.

### Non-Goals
- Upgrading React 18 / Tailwind 3 / Vite 6 / TypeScript 5.7 to React 19 / Tailwind 4 / Vite 8 / TypeScript 7.
- Adding a Node.js/Express runtime (`server.ts`) inside the Windows desktop app.
- Replacing existing `BrowserView`, `GroundingView`, `WorkflowsView`, `CodeView`, `McpView`, `IssueLogView`, or removing existing Agent S playbook records inside `MemoryView`.
- Bypassing `SafetyGate` approval for `MEDIUM/HIGH/CRITICAL` actions, sending emails automatically without explicit user confirmation, or organizing system folders outside user-selected paths.
- Unrestricted self-modification of critical application code (`backend/holi/**`, `desktop/**`, build configs, `SafetyGate`).
- Silently polling GPS/IP location, scanning private files outside registered project roots, or sending redacted window titles (banking/incognito/password managers) to cloud LLMs.
- Silently altering Holi's core personality traits or activating learned rules/routines without explicit user approval.
- Changing Gemini Live's audio/video transport protocol in `backend/holi/live/session.py` (only targeted updates for unified persona/gender/LTM/EI/context/conversational-state prompts, lightweight acoustic cues, and clean barge-in turn truncation).
- Adding heavy local ML / PyTorch / vector database servers / external multi-agent daemon frameworks / neural speech-emotion models.

### Anti-Goals (Failure even if code compiles)
- Overwriting Electron's `window.holiOverlay` inside `overlay.html`.
- Hardcoding relative `fetch("/api/...")` calls inside ported React components (breaks under Electron `file://`).
- Allowing `/api/discovery/reader` to access loopback, link-local, RFC1918 private, multicast, or non-`http(s)` targets (SSRF risk).
- Rendering untrusted third-party sites inside a permissive `<iframe sandbox="allow-scripts allow-same-origin">` inside Electron's main renderer.
- Breaking existing `holi:pick-vrm` / `holi:save-vrm` / `holi:load-vrm` / `holi:clear-vrm` IPC methods.
- Hijacking existing PC-control voice commands (`"open youtube"`, `"search ..."`) away from the user's real Windows browser.
- Letting `/api/sentiment/analyze` drain the 5 RPM / 20 RPD Gemini Live rate limiter.
- Stopping and restarting the webcam hardware every time the user grabs or releases the mouse in `auto` mode.
- Claiming certainty about emotions, claiming unverified/proposed/attempted actions are "Done!", fabricating memories, leaking restricted/private context to cloud prompts, silently sending emails, or mutating application source files via the learning engine.
- Introducing Unix-only paths/commands or non-x64 dependencies in user-facing scripts, packaging, or backend code.

---

## 3. Constraints

- **Target OS & Arch:** Strictly Windows 10/11 (64-bit / `x64` / `win32-x64`).
- **Frontend Stack:** Electron `^33.2.0`, React `^18.3.1`, React DOM `^18.3.1`, Tailwind CSS `^3.4.16`, Vite `^6.0.3`, TypeScript `^5.7.2`, `lucide-react` `^0.468.0`, `@pixiv/three-vrm` `^3.7.0`, `three` `^0.188.0`.
- **Backend Stack:** Python 3.11+ (CI uses Python 3.12 x64), FastAPI, Pydantic v2, `uvicorn`, `websockets`, `httpx`, `google-genai>=3.11.0`, `pillow>=10.3.0`, `numpy>=1.26.0`, SQLite WAL storage.
- **No Unnecessary New Packages:** Zero new third-party pip or npm packages required (`pillow` generates `.ico`; `httpx` + `google-genai` power discovery, vision, and sentiment).
- **Default Branch:** `holi-v4.0.0`.
- **API Keys:** All Gemini-backed endpoints read `ctx.config_store.config.providers.cloud_api_key` (which falls back to `GEMINI_API_KEY`) and return clean structured responses when unconfigured.
- **Electron Media Permissions:** `main.cjs` allows `"media"`, `"videoCapture"`, `"audioCapture"`, and `"clipboard-read"`.

---

## 4. Approaches Considered

| Approach | Summary | Trade-offs | Decision |
| :--- | :--- | :--- | :--- |
| **1. Full Native Upgrade (v4.13.0)** | Keep `HOLI-S-WORLD`'s Electron + React 18 / Tailwind 3 + Python FastAPI stack; upgrade overlay, assets, logo/icons, IPC, global/auto gaze, voice UI controls, port all 4 React components + 3 utils, add `sentiment.py`, and port discovery/notes/vision + LTM/Drive/EI/Autonomy/Context/Conversation/Personality natively in Python + SQLite. | Most integration work, but preserves one clean Windows x64 `.exe` backend with every requested capability unified. | **Selected by user** |
| **2. Avatar, Orbit & Overlay Only** | Upgrade overlay/assets/IPC/customizers/tracker/sentiment only. | Smaller change, but omits Mini-Browser, discovery, notes, vision identify, and the new intelligence modules. | Not selected |
| **3. Replace Shell with `holi-avatar-and-orbit`** | Swap onto Express `server.ts` + React 19 + Tailwind 4 + Vite 8 + TypeScript 7. | Drops Electron overlay, Python FastAPI backend, Windows x64 `.exe` packaging, and existing Holi OS tabs. | Rejected |

---

## 5. Resolved Architecture Decisions (from Builder Check + User Feedback)

| Topic | Decision | Source |
| :--- | :--- | :--- |
| **Companion & Mini-Browser placement** | Keep `overlay.html` strictly inside `overlayWindow` (no duplicate WebGL preview inside `PrismHomeView`). Add a lightweight frameless **`overlayBrowserWindow`** anchored beside `overlayWindow` (reusing `MiniBrowserPanel` via `#mini-browser`, instant `show()`/`hide()`), so the overlay browser pops up right next to the avatar **even when `mainWindow` is hidden in the background**. | Updated with **user requirement** |
| **Cursor Gaze & Auto-Switch** | **Global Windows cursor tracking** in `main.cjs` via `screen.getCursorScreenPoint()`, plus a new **`auto`** mode alongside `off \| cursor \| eye` that keeps the webcam warm and auto-switches between cursor (`> 3 px` movement) and camera eye-tracking / live vision (`2.5 s` mouse idle). | **Explicitly requested by user** |
| **Voice command precedence** | Natural **show/watch/preview** requests (*"ye wali video dikhao"*, *"show me a video about..."*, *"article dikhana"*) **auto-open the floating overlay Mini-Browser**, search via `discovery.py`, and load the best match directly — no need to say *"open mini browser"*. Explicit external requests (*"Chrome kholo"*, *"Edge mein kholo"*, *"open in external browser"*) still launch the user's real Windows browser. | Updated with **user requirement** |
| **`MiniBrowserPanel` "Live" view** | Safe **Reader preview + YouTube embeds + "Open in system browser"** button instead of an unrestricted third-party `<iframe sandbox="allow-scripts allow-same-origin">` inside Electron `file://`. | Default proposed & carried forward |
| **Webcam frames during Gemini Live** | Leave `backend/holi/live/session.py` streaming internals unchanged; visual questions (*"how do I look?"*, *"what's in my hand?"*, *"what is this?"*) always trigger on-demand camera snapshot + `POST /api/vision/identify` so webcam capture never collides with desktop screen sharing. | Updated with **user requirement** |
| **Auto-camera & default HP Victus camera** | Silently auto-grant local renderer `media`/`videoCapture` permissions in `main.cjs`. Visual questions automatically open the camera even when `gazeMode === "off"`, wait ~`450 ms` for exposure, call `/api/vision/identify`, and auto-release after `8 s` idle (only if `eye`/`auto` mode wasn't enabled). Smart default picker prioritizes **`HP Wide Vision` / `Wide Vision` / `Integrated` / `HD Camera`**. | **Explicitly requested by user** |
| **Speaker gender detection & addressing** | 3-layer approach: (1) targeted system-instruction rule in `backend/holi/live/session.py` (Holi stays strictly feminine; addresses men in masculine and women in feminine Hindi/Hinglish, neutral when uncertain), (2) lightweight NumPy $F_0$ pitch estimator (`SpeakerGenderEstimator` in `backend/holi/voice/security.py`, rolling smoothing, `unknown` in `155–175 Hz` overlap), and (3) `Auto \| Male \| Female` UI/voice override (spoken self-ID always wins). | **Explicitly requested by user** |
| **Advanced Long-Term Memory + Drive Sync** | Local-first SQLite WAL engine (`long_term_memory.py`, 15 capabilities) + safe `drive_sync.py` (`sqlite3.backup()` + JSON + SHA-256 + rolling 10 snapshots to Google Drive for Desktop / custom folder). | **Explicitly requested by user** |
| **Emotional Intelligence** | Unified probabilistic 10-state taxonomy (`excited, happy, calm, neutral, frustrated, sad, confused, curious, stressed, tired`) in `emotional_intelligence.py` + `sentiment.py` + NumPy `VoiceProsodyAnalyzer`; `listen \| solve \| balanced` support mode; sarcasm/humor nuance; trigger tracking (`ei_observations` synced to Drive); anti-cliché rules; never claims certainty. | **Explicitly requested by user** |
| **Advanced Reasoning & Autonomy** | Upgrades existing `HierarchicalPlanner` + `HoliOrchestrator` with branching DAGs, recursive decomposition, priority/tool scheduler, approval-gated autonomy, `evaluator.py`, persistent SQLite `run_checkpoints` & idempotent resume, `subagents.py` bounded concurrency (desktop lock for GUI steps), and strict `proposed \| attempted \| completed_unverified \| completed_verified \| failed \| interrupted` honesty. | **Explicitly requested by user** |
| **Context, Conversation & Personality** | Privacy-minimized `context_awareness.py` (opt-in location OFF by default, sensitive-window redaction, routines, local calendar/`.ics`), `conversation_state.py` (turn-taking, barge-in, subject tracking, pacing, mode switching, anti-repetition), and `personality.py` (unified cross-model persona block, boundaries, user-approved-only trait proposals). | **Explicitly requested by user** |
| **Sentiment trigger & rate limiter** | Automatic live mood, EI, context broker, conversation tracker, and personality run locally (zero quota); `POST /api/sentiment/analyze` (deep Gemini analysis) runs on-demand and does **not** consume `ctx.rate_limiter`'s 5 RPM / 20 RPD Gemini Live quota. | Builder call (can be changed later if requested) |

---

## 6. Detailed Component Design

### 6.1 Brand Logo & Windows Icon Set
- Source: attached `photo-20270102-124225-xnlbpy.png` (`990 × 1024` RGBA PNG).
- Generate square, unclipped assets via Pillow:
  - `desktop/electron/assets/holi-logo.png` (`512 × 512` RGBA PNG)
  - `desktop/electron/assets/holi-icon.ico` (`16, 24, 32, 48, 64, 128, 256` multi-size Windows icon)
  - `desktop/public/holi-logo.png` (`256 × 256` RGBA PNG)
- Wire in:
  - `desktop/index.html`: favicon `./holi-logo.png`
  - `desktop/src/App.tsx`: rounded logo image beside `Holi / होली` in the sticky header (`./holi-logo.png`)
  - `desktop/electron/main.cjs`: `icon` on `mainWindow` and `overlayWindow`
  - `desktop/electron-builder.yml`: `win.icon`, `nsis.installerIcon`, `nsis.uninstallerIcon`, `nsis.installerHeaderIcon`

### 6.2 Upgraded Companion Overlay & Assets
- Copy `holi-companion-clean.png`, `holi-jhumka-left.png`, and `holi-jhumka-right.png` into `desktop/electron/assets/`. (The 5 existing base files are byte-for-byte identical.)
- Replace `desktop/electron/overlay.html` with `holi-avatar-and-orbit`'s 3,564-line overlay, with these targeted Electron updates:
  - Guard lines 529–589 (`postMessage` web bridge) with `if (!window.holiOverlay) { ... }`.
  - Add an **Auto-Switch Gaze** toolbar button (`btn-gaze-auto`) or smart state indicator beside `btn-gaze-cursor` and `btn-gaze-eye`, reflecting `off | cursor | eye | auto` and displaying subtle active-source feedback (`cursor` vs `eye`).
  - Smoothly damp/interpolate look-target transitions so switching between mouse cursor and camera eye-tracking feels organic with zero snap.

### 6.3 Electron IPC & Global / Auto-Switch Cursor Tracker (`main.cjs`, `preload.cjs`, `overlay-preload.cjs`)
- **`overlay-preload.cjs`**: keep all existing methods (including `pickVrm`, `saveVrm`, `loadVrm`, `clearVrm`) and add:
  - `onExpression`, `onSpeakText`, `onStopSpeak`, `onHairSway`, `onCustomize`, `onOrbitCustomize`, `onLookTarget`, `onContextMood`, `notifyExpression`.
- **`preload.cjs`**: extend `window.holiDesktop` with:
  - `sendOverlayExpression`, `sendOverlaySpeakText`, `sendOverlayStopSpeak`, `sendOverlayHairSway`, `sendOverlayCustomize`, `sendOverlayOrbitCustomize`, `sendOverlayLookTarget`, `sendOverlayContextMood`, `onDetectedExpression`, `setGazeMode(mode)` (`"off" | "cursor" | "eye" | "auto"`), `onGazeState(cb)` (reports `{ mode, activeSource, idleMs }`), `openExternal(url)` (`http(s)`-only via `shell.openExternal`).
- **`main.cjs`**:
  - Relay all new main ↔ overlay IPC channels safely.
  - Relay `"holi:overlay-action"` for `open-main`, `open-settings`, `hide-overlay`, `toggle-voice`, `toggle-captions`, `toggle-browser`, `toggle-gaze-cursor`, `toggle-gaze-eye`, `toggle-gaze-auto`, `mode:orbit`, `mode:companion`, `caption-lang:*` (opening/focusing `mainWindow` when `toggle-browser` is clicked).
  - Add a **Global Cursor Gaze Watcher** (`setInterval` at `~33 ms` / 30 Hz, active **only** when `gazeMode === "cursor"` or `gazeMode === "auto"`):
    - Reads `screen.getCursorScreenPoint()` and `overlayWindow.getBounds()`.
    - Computes normalized look target `(x, y)` clamped to `[-1, 1]` relative to the overlay center.
    - Tracks `lastCursorPos` and `lastMoveAt`; movement `> 3 px` updates `lastMoveAt` and marks `cursorActive = true`.
    - In `"cursor"` mode: always sends cursor look target to `overlayWindow`.
    - In `"auto"` mode:
      - While `Date.now() - lastMoveAt < autoGazeIdleMs` (default `2500 ms`): `activeSource = "cursor"`, pushes cursor look target directly to `overlayWindow`.
      - Once idle `>= 2500 ms`: `activeSource = "eye"`, stops overwriting `overlayWindow` look target so `CameraFaceTracker`'s already-warm webcam feed drives Holi's gaze and live vision seamlessly!
      - Emits `holi:gaze-state` to both `mainWindow` and `overlayWindow` only when `activeSource` or `mode` changes (no spam).
    - Cleans up the interval on `will-quit`, overlay close, or switching to `"off"` / `"eye"`.
  - Auto-grant `"media"`, `"videoCapture"`, `"audioCapture"`, and `"clipboard-read"` permissions via `setPermissionCheckHandler` and `setPermissionRequestHandler` strictly for Holi's own renderer (`file://` or `HOLI_DEV_URL` / `127.0.0.1:8765`), so visual questions never show an in-app camera permission prompt.

### 6.4 Frontend Components, Voice Controls & Integration (`desktop/src/`)
- Port into `desktop/src/utils/`:
  - `expressionEngine.ts`
  - `livePcm.ts` (fix TS 5.7 typed array return annotation if needed)
  - `voiceCommands.ts` — extend with **Hindi / Hinglish / English** intents for:
    - `open_mini_browser` / `close_mini_browser`
    - `eye_tracking_on` / `eye_tracking_off`
    - `cursor_gaze_on` / `cursor_gaze_off`
    - `auto_gaze_on` / `auto_gaze_off`
    - `identify_object` / `visual_look` (broadened to catch appearance/self-look like *"main kaisa dikh raha hoon"*, *"मैं कैसा दिख रहा हूं"*, *"how do I look"*, held objects like *"mere haath mein kya hai"*, and general *"ye dekhkar batao kya hai"*, *"look at this"*, *"camera se dekho"*)
    - `set_speaker_gender` (`"male" | "female" | "auto"` — e.g., *"main ladka hoon"*, *"मैं पुरुष हूँ"*, *"main ladki hoon"*, *"मैं महिला हूँ"*, *"auto speaker gender"*)
    - `memory_remember` / `memory_recall` / `memory_forget` (e.g., *"ये याद रखो कि..."*, *"remember that..."*, *"तुम्हें मेरे बारे में क्या याद है?"*, *"what do you remember about..."*, *"ये भूल जाओ कि..."*, *"forget that..."*)
- Port into `desktop/src/components/`:
  - `AvatarCustomizer.tsx` (`localStorage`: `holi_avatar_custom_v1`)
  - `OrbitCustomizer.tsx` (`localStorage`: `holi_orbit_custom_v1`)
  - `CameraFaceTracker.tsx`:
    - **`pickDefaultCameraDevice(devices)`**: when no user-pinned `deviceId` exists in `localStorage`, scores video input devices to strongly prefer **`HP Wide Vision`** / **`Wide Vision`** / **`Integrated`** / **`Built-in`** / **`Internal`** / **`HD Camera`** (defaulting to the **HP Victus Ryzen 5** built-in main camera), and strongly deprioritizes `OBS`, `Virtual`, `DroidCam`, `Iriun`, `Snap`, `ManyCam`, `Phone Link`, `IR`, `Infrared`, `Windows Hello`, `Depth`. Requests HD wide resolution (`1280×720` ideal) with graceful fallback. Re-enumerates after the first auto-granted stream opens (since Windows Chromium may hide labels before permission is granted) and switches over if the initial track wasn't the preferred primary camera.
    - Supports `active` (keeps webcam stream warm when `gazeMode === "eye" || gazeMode === "auto"` OR during a temporary visual-question pulse).
    - Supports `gazeOutputEnabled` (only pushes camera `lookTarget` to overlay when `gazeMode === "eye"`, OR `gazeMode === "auto" && activeSource === "eye"`).
    - Exposes on-demand `captureAndIdentify(question)` that automatically opens the default camera even if `gazeMode === "off"`, waits ~`450 ms` for video frame & exposure to settle (never black frames), captures a JPEG, calls `api.visionIdentify({ imageBase64, question, lang })`, and releases the camera after `8 s` idle **only if** the user had not manually enabled `eye` or `auto` mode.
  - `MiniBrowserPanel.tsx`:
    - Discovery search results (`Videos`, `Websites`, `Demos`), Reader preview (`GET /api/discovery/reader`), safe YouTube embed view, "Open in system browser" button (`holiDesktop.openExternal`), and Pinned Notes synced through `desktop/src/lib/api.ts`.
    - Triggered by toolbar button, `Ctrl+L`, overlay Browser icon, or voice command.
- Extend `desktop/src/lib/api.ts` with typed helpers for `discoverySearch`, `discoveryReader`, `listNotes`, `addNote`, `deleteNote`, `visionIdentify`, `analyzeSentiment`, `setSpeakerGenderOverride`, and the full `/api/ltm/*` memory API.
- Mount collapsible **Companion Studio** drawers (Avatar, Orbit, Camera/Gaze with 4-way `Off | Cursor | Eye | Auto` switcher + live active-source badge + camera device selector showing auto-picked HP Wide Vision default, **Speaker Gender pill/override** `Auto | Male | Female`, Mood/Hair Sway, and Mini-Browser toggle) inside `PrismHomeView.tsx` (`Voice` tab).
- Upgrade **`MemoryView`** (`desktop/src/views/ToolsViews.tsx` or a new `LongTermMemoryPanel.tsx` mounted inside `MemoryView`) with clean sub-tabs:
  - **Memories** (filter by `Personal / Episodic / Semantic / Preference`, search, importance/confidence badges, source badge, date/event time, linked-memory chips, Edit / Pin / Forget / Delete + Revision history)
  - **People & Privacy** (add/edit important people & relationships, `normal | private | sensitive | never_share`, prompt-inclusion toggle)
  - **Timeline** (chronological episodic & valid-range fact history)
  - **Patterns** (recurring topics, frequency, linked sessions, Consolidation/Duplicate Merge button)
  - **Playbooks** (existing Agent S workflow playbooks preserved unchanged)
- Listen to `ui_control` and `speaker_gender` WebSocket events in `App.tsx` so backend-matched voice/live commands (`open_mini_browser`, `close_mini_browser`, `set_gaze_mode`, `visual_look`, `set_speaker_gender`) execute immediately in the UI and update Electron's `overlayWindow`.
- Bump version strings from `4.12.1` → `4.13.0`.

### 6.5 Python FastAPI Backend Ports & Speaker Gender (`backend/holi/`)
- **`backend/holi/voice/security.py`**: add zero-dependency **`SpeakerGenderEstimator`** using autocorrelation fundamental frequency ($F_0$) over voiced 16 kHz PCM frames (`75–155 Hz` → `"male"`, `175–300 Hz` → `"female"`, `155–175 Hz` / noisy / short clips → `"unknown"`, rolling smoothing window, returns `{ gender, f0_hz, confidence, source }`).
- **`backend/holi/live/session.py`** (targeted edits only — streaming transport untouched):
  - Extend `HOLI_LIVE_SYSTEM_INSTRUCTION` with:
    1. **SECOND-PERSON SPEAKER GENDER RULE** (Holi stays strictly feminine; addresses men in masculine and women in feminine Hindi/Hinglish, neutral when uncertain; spoken self-ID always wins).
    2. **GROUNDED MEMORY & ANTI-FABRICATION RULE**: only treat memories inside the injected `[VERIFIED LONG-TERM MEMORY]` block as known facts; respect dates & confidence labels; NEVER invent names, dates, events, or relationships; if unsure or absent, say honestly *"मुझे ठीक से याद नहीं है"* / *"I don't remember clearly"*.
  - Feed incoming 16 kHz user PCM speech segments into `SpeakerGenderEstimator`, emit `speaker_gender` events on `ctx.event_bus`, and inject a subtle context cue when detected gender flips with high confidence (and override is `"auto"`).
  - Pass active speaker gender override + **privacy-filtered verified LTM context block** (`ltm.build_prompt_context(...)`) into `build_live_interaction_payload`.
- **`backend/holi/core/config.py`**: add `speaker_gender_override: Literal["auto", "male", "female"] = "auto"` and `ltm_cloud_share_private: bool = False` (strict privacy default: never send `private`/`sensitive`/`never_share` memories to cloud LLMs).
- **`backend/holi/core/sentiment.py`**: adapted from `holi_sentiment.py` (Gemini + offline neutral fallback, strict JSON schema parsing, debounce/cache, env override `HOLI_SENTIMENT_MODEL`). Called on-demand by `POST /api/sentiment/analyze` without touching `ctx.rate_limiter`.
- **`backend/holi/control/discovery.py`**: ported from `services/discoveryEngine.ts` using `httpx.AsyncClient` + stdlib HTML parsing + optional Gemini ranking + strict DNS/IP SSRF blocking on `fetch_safe_reader_preview`.
- **`backend/holi/core/storage.py`**: add `pinned_notes` table (`id`, `title`, `url UNIQUE`, `domain`, `category`, `snippet`, `created_at`) and CRUD methods (`list_notes`, `add_note` with sync to `memories`, `delete_note`), sharing the same WAL SQLite connection/path with `LongTermMemoryStore`.
- **`backend/holi/control/pc_actions.py`**: add direct Hindi/Hinglish/English command patterns & `LIVE_PC_TOOL_DECLARATIONS` entries for:
  - `control_mini_browser(action="open"|"close")`
  - `set_gaze_mode(mode="off"|"cursor"|"eye"|"auto")`
  - `visual_camera_look(question="...")`
  - `set_speaker_gender(gender="auto"|"male"|"female")`
  - `remember_memory(content, memory_type, importance, event_time)`
  - `recall_memories(query, memory_type)`
  - `forget_memory(query_or_id, hard_delete=False)`
  *(General `"open youtube"` / `"search ..."` external browser actions remain untouched.)*
- **`backend/holi/api/main.py`**: add endpoints for discovery, reader, notes, vision identify (accepting optional `speaker_gender` hint), sentiment analyze, voice gender override, and `/api/ltm/*` (listed below).
- Verify `packaging/holi-backend.spec` captures all new Python modules cleanly.

### 6.6 Advanced Long-Term Memory Engine (`backend/holi/core/long_term_memory.py`)

**SQLite WAL Tables (inside `%APPDATA%\Holi\holi.db`, zero external DB server):**
- `ltm_memories`:
  - `id`, `memory_type` (`personal | episodic | semantic | preference | relationship`), `title`, `content`, `evidence_quote` (verbatim source backing), `session_id`
  - Structured fields (nullable): `subject`, `predicate`, `object_val`, `pref_key`, `pref_value`
  - Time awareness: `created_at`, `updated_at`, `event_time`, `valid_from`, `valid_until`
  - Priority & utility: `importance` (`0..1`), `usefulness_score` (`0..1`), `access_count`, `reinforcement_count`, `pinned`, `last_accessed_at`, `last_confirmed_at`
  - Trust & anti-hallucination: `source_type` (`user_explicit | user_correction | conversation_inferred | vision_verified | system_imported`), `source_ref`, `confidence` (`0..1`), `verification_status` (`verified | unverified | disputed | superseded`)
  - Privacy & lifecycle: `privacy_level` (`normal | private | sensitive | never_share`), `include_in_prompts`, `forgotten` (`0|1` tombstone), `superseded_by`
  - Indexed by `ltm_memories_fts` (SQLite FTS5 `unicode61` virtual table for Devanagari + English fast search, with automatic fallback to pure-Python Unicode token BM25 if an environment lacks FTS5).
- `ltm_entities`: important people & relationships (`id`, `name`, `aliases_json`, `relationship`, `notes`, `gender_pronoun`, `privacy_level`, `include_in_prompts`, `created_at`, `updated_at`).
- `ltm_links`: cross-conversation knowledge graph edges (`id`, `from_id`, `to_id`, `relation`: `same_person | same_topic | follows | supports | contradicts | supersedes | related`, `weight`, `created_at`).
- `ltm_topics`: recurring topics & patterns (`id`, `topic_key UNIQUE`, `label`, `count`, `session_ids_json`, `first_seen_at`, `last_seen_at`).
- `ltm_revisions`: edit/correction/consolidation audit history (`id`, `memory_id`, `action`: `create | edit | merge | supersede | dispute | forget | restore`, `before_json`, `after_json`, `reason`, `created_at`).

**Key Engine Guarantees & Mechanics:**
- **Hybrid Retrieval (`retrieve(query, limit, include_private=False, types=None)`)**: ranks candidate non-forgotten memories using weighted blend of: lexical FTS5/BM25 score + entity/topic overlap + `importance` + `confidence` + `usefulness_score` + exponential recency decay (pinned memories get boost; `superseded` / `disputed` / `unverified` filtered out of prompt injection by default).
- **Privacy Filter**: when building cloud LLM prompt context (`build_prompt_context`), memories marked `never_share`, `sensitive`, `private` (unless `ltm_cloud_share_private` is explicitly on), or linked to a restricted entity are **strictly excluded**.
- **Consolidation & Dedupe (`add_memory` & `consolidate()`)**:
  - Rejects exact duplicates of `forgotten=1` tombstones so Holi does not re-learn something the user asked her to forget!
  - Normalizes Hindi/Hinglish/English text and detects near-duplicates (token-Jaccard ≥ `0.78` or `SequenceMatcher` ≥ `0.85` within compatible type). Merges corroborating evidence, increments `reinforcement_count`, raises confidence gently (bounded), records `merge` revision, and keeps a single crisp record.
  - Detects **conflicts** on identical `(subject, predicate)` or `pref_key` with different values: if new entry is `user_explicit` / `user_correction`, marks old entry `superseded` (keeping `valid_until` and linking `supersedes`); if both are inferred, marks `disputed` and links `contradicts` instead of silently blending.
- **Cross-Conversation Linking & Recurring Patterns**:
  - Automatically extracts/matches known entity names, topic tokens, and temporal neighbors across distinct `session_id`s to insert `ltm_links` edges (`same_person`, `same_topic`, `follows`).
  - Updates `ltm_topics` on every episode/memory/turn to surface recurring habits, projects, interests, and routines.
- **Zero-Quota Core**: all 15 capabilities run 100% locally in Python + SQLite with **zero Gemini API calls** (no `5 RPM / 20 RPD` quota consumed). An optional manual `POST /api/ltm/consolidate` supports deterministic merging immediately.

**FastAPI Endpoints (`/api/ltm/*`):**
- `GET /api/ltm/memories` (search/filter by `q`, `type`, `status`, `include_forgotten`, `include_private`)
- `POST /api/ltm/memories` (create with dedupe/conflict/linking)
- `PATCH /api/ltm/memories/{memory_id}` (edit/correct, logs revision, sets `user_correction`, `confidence=1.0`, `verified`)
- `POST /api/ltm/memories/{memory_id}/forget` (tombstone suppress or restore)
- `DELETE /api/ltm/memories/{memory_id}` (hard delete + purge links & FTS)
- `GET /api/ltm/memories/{memory_id}/related` (1–2 hop graph neighbors)
- `GET /api/ltm/memories/{memory_id}/revisions` (audit history)
- `POST /api/ltm/retrieve` (ranked context preview for a query)
- `GET /api/ltm/timeline` (chronological episodic & fact history with `from`/`to` range)
- `GET /api/ltm/patterns` (recurring topics, counts, linked sessions)
- `POST /api/ltm/consolidate` (run duplicate scan & merge report)
- `GET /api/ltm/entities`, `POST /api/ltm/entities`, `PATCH /api/ltm/entities/{entity_id}`, `DELETE /api/ltm/entities/{entity_id}` (important people & privacy controls)

### 6.7 Google Drive Memory Backup & Sync (`backend/holi/core/drive_sync.py`)
- **Primary strategy (zero OAuth friction, works offline-first on Windows 10/11 x64):** sync safe snapshots to the user's **Google Drive for Desktop** folder (e.g. `G:\My Drive\Holi-Memory-Backup\` or `%USERPROFILE%\Google Drive\Holi-Memory-Backup\`, auto-detected when present) or **any custom folder** picked via Electron's native folder dialog (`holi:pick-backup-dir`).
  - Uses a clean `DriveSyncBackend` interface so an optional direct Google Drive API (`OAuth 2.0` `drive.file`) backend can be plugged in later if a user does not install Google Drive for Desktop.
- **Safe, corruption-free snapshots (NEVER raw-copy an active WAL `.db` file):**
  1. `holi-ltm-snapshot.db` — generated via Python `sqlite3.Connection.backup()` (atomic, WAL-safe, standalone SQLite database) written to a temp file first and swapped atomically.
  2. `holi-ltm-backup.json` — human-readable portable export of `ltm_memories`, `ltm_entities`, `ltm_links`, `ltm_topics`, `ltm_revisions`, `pinned_notes`, `memories` (Agent S playbooks), and `conversation_history.json` turns — **API keys / `config.json` secrets are NEVER exported to Drive**.
  3. `manifest.json` — timestamp, schema version (`v4.13.0`), record counts, and **SHA-256 checksums** for both files.
  4. Rolling versioned snapshots under `snapshots\` (retains the latest `10` snapshots for recovery against accidental deletion or bad edits).
- **Triggers & Zero Data Loss:**
  - Config fields in `HoliConfig`: `drive_sync_enabled: bool = True`, `drive_sync_folder: str = ""` (empty = auto-detect Google Drive for Desktop folder on Windows), `drive_sync_interval_minutes: int = 15`, `drive_sync_include_never_share: bool = False`.
  - Debounced auto-backup (`60 s` after any LTM write or pinned-note change), periodic timer (`15 min`), clean backup on graceful app shutdown, plus manual **"Sync Now"** and **"Restore from Backup"** buttons in `MemoryView` → **`Backup & Sync`** (and `SettingsView`).
  - **Safe Restore (`merge` or `replace`)**: verifies SHA-256 checksum before reading, automatically takes a local **pre-restore safety snapshot** (`%APPDATA%\Holi\backups\pre-restore-*.db`), and supports non-destructive **merge** (default) or full **replace** (with confirmation).
  - **Privacy note**: `never_share` memories are excluded from Drive JSON export by default (with a clear toggle if the user wants 100% full backup inside their private Google Drive, and note that `cloud_api_key` is always excluded). LLM prompt privacy filters remain separate and strict.
- **FastAPI Endpoints:**
  - `GET /api/ltm/sync/status` (auto-detected Drive folder, active folder, last sync time, last SHA-256, snapshot count, last error)
  - `POST /api/ltm/sync/now` (run immediate backup & return manifest)
  - `GET /api/ltm/sync/snapshots` (list available Drive snapshots + checksum status)
  - `POST /api/ltm/sync/restore` (`snapshot_name`, `mode="merge"|"replace"`)
  - `POST /api/ltm/sync/config` (update folder, enabled flag, interval, `never_share` toggle)
- **Electron IPC:** `holi:pick-backup-dir` in `main.cjs` / `preload.cjs` opens native Windows folder picker (`dialog.showOpenDialog({ properties: ["openDirectory", "createDirectory"] })`).

### 6.8 Emotional Intelligence Engine (`backend/holi/core/emotional_intelligence.py` + `sentiment.py` + `VoiceProsodyAnalyzer`)
- **Unified 10-state probabilistic taxonomy** (shared across `emotional_intelligence.py`, `sentiment.py`, and frontend `expressionEngine.ts`):
  `excited`, `happy`, `calm`, `neutral`, `frustrated`, `sad`, `confused`, `curious`, `stressed`, `tired`.
- **SQLite WAL table `ei_observations`** (inside `holi.db`, synced via `drive_sync.py`):
  `id`, `session_id`, `mood_label`, `probs_json` (probability distribution), `confidence` (`0..1`), `valence`, `energy`, `support_mode` (`listen | solve | balanced`), `nuance_flags_json` (`sarcasm | humor | indirect | venting`), `trigger_tags_json`, `source` (`text_heuristic | voice_prosody | gemini_context | blended`), `user_corrected_label`, `created_at`.
- **All 11 guarantees:**
  1. **Contextual mood estimation** over the last 3–5 turns + time-of-day (not isolated keywords).
  2. **Patterns over time** (`GET /api/ei/patterns` hourly/daily/weekly distribution & shifts).
  3. **Full emotion detection** (`frustrated`, `excited`, `sad`, `confused`, `curious`, `stressed`, `happy`, `calm`, `tired`, `neutral`).
  4. **Voice prosody cues** (`VoiceProsodyAnalyzer` in `backend/holi/voice/security.py`, pure NumPy): RMS energy contour, $F_0$ variance/slope, speaking-rate proxy, pause ratio — returns `supported: false` on short/silent/noisy frames; always probabilistic.
  5. **Context-aware empathy & adaptive tone** (gentle/concise when sad/stressed, structured/calm when frustrated, upbeat when excited, patient when confused, collaborative when curious).
  6. **`listen | solve | balanced` support mode**: detects venting (*"bas sun lo"*, *"just venting"*, overwhelmed with no question) → warm brief acknowledgment + 1 gentle question (no unsolicited fix-it lecture); actionable request → direct practical steps; ambiguous → ask once.
  7. **Emotionally significant memories**: auto-proposes/records high-salience episodic milestones (`importance >= 0.75`) in `LongTermMemoryStore` while honoring all privacy levels (`private | sensitive | never_share`).
  8. **Recurring emotional triggers**: correlates `ei_observations` with topic/project/person/time-window tags (presented probabilistically, never diagnostically).
  9. **Sarcasm, humor & nuance**: contrast markers (*"great, broken again"*, *"wah kya baat hai 🤦"*, `/s`, `haha`, `lol`, `😂`, ellipses after errors) prevent misclassifying sarcasm as `"happy"` or lecturing jokes.
  10. **Anti-cliché rule**: explicit prompt rule + rolling phrase checker banning repetitive generic platitudes (*"stay positive!"*, *"you got this!"*, *"everything happens for a reason"*, *"सब ठीक हो जाएगा, हिम्मत मत हारो"*).
  11. **Strictly probabilistic**: stores probabilities/confidence + `uncertainty_note`; prompt forbids declaring emotions as certainty (uses tentative phrasing like *"lag raha hai..."* / *"sounds like..."*), and `POST /api/ei/feedback` lets the user correct any estimate.
- **FastAPI Endpoints:** `GET /api/ei/state`, `POST /api/ei/analyze`, `GET /api/ei/patterns`, `POST /api/ei/feedback`.

### 6.9 Advanced Reasoning & Autonomous Intelligence (`backend/holi/agents/`)
Builds directly on Holi's existing `HierarchicalPlanner`, `HoliOrchestrator`, `SafetyGate`, `BackgroundTaskTracker`, `HoliStorage`, and `IssueTaskLogStore`:
- **Upgrade `backend/holi/core/models.py`**:
  - Explicit `ActionLifecycleStatus`: **`proposed` | `attempted` | `completed_unverified` | `completed_verified` | `failed` | `interrupted` | `skipped`**.
  - Extend `PlanNode` with: `priority` (`1..100`), `agent_role` (`planner | researcher | coder | verifier | browser_worker | gui_worker`), `verification_spec` (`exit_zero | file_exists | contains_text | json_schema | sha256_receipt | post_state_check`), `fallback_strategy`, `max_retries`, `attempt_history`, `replan_reason`, `evidence`, and `action_status`.
- **Upgraded `HierarchicalPlanner` (`backend/holi/agents/planner.py`)**:
  - True **branching DAGs** (parallelizable `depends_on` lists, not just linear chains!) and **recursive decomposition** of complex multi-part goals (`<= 12` concrete subtasks with done-criteria and modality).
  - Priority scheduling + intelligent tool selection across `CODE | GUI_UIA | GUI_SOM | BROWSER | DISCOVERY | WORKFLOW | MCP | LTM`.
- **New `SelfEvaluator` & `RecoveryPlanner` (`backend/holi/agents/evaluator.py`)**:
  - Evaluates every completed step against its `verification_spec` before marking `completed_verified`.
  - Classifies errors (`timeout | permission | missing_tool | grounding_miss | network | bad_output`), retries transient failures with backoff, logs unresolved errors into `IssueTaskLogStore`.
  - Generates concrete **alternate approaches** on failure (e.g., `BROWSER` DOM miss → `GUI_SOM` visual click; blocked PowerShell command → read-only Python probe; failed cloud API → offline fallback) bounded by `max_replans` so loops never run forever.
- **New `SubAgentCoordinator` (`backend/holi/agents/subagents.py`)**:
  - Runs independent DAG nodes concurrently via `asyncio.gather` bounded by a semaphore (max `3` concurrent subtasks), with an **exclusive desktop cursor lock** so GUI/mouse actions never collide!
- **Cross-Session Checkpoints & Interruption Resume (`backend/holi/core/storage.py` + `orchestrator.py`)**:
  - Add SQLite `run_checkpoints` table (`run_id`, `node_id`, `state_json`, `updated_at`), synced via `drive_sync.py`.
  - On restart/crash, unfinished runs appear as `interrupted` with exact `last_completed_node_id` and artifacts.
  - `POST /api/runs/{run_id}/resume` rehydrates from checkpoint, **skips already-`completed_verified` nodes** (idempotent resume), preserves approval gates (`proposed` → `approved` → autonomous execution of approved subtasks without nagging on harmless sub-steps), and supports `pause`, `resume`, `cancel`, `retry_node`, and `GET /api/runs/interrupted`.
- **Honest Status Reporting Rule (`live/session.py` + `StudioView`)**:
  - Distinct UI badges and voice phrasing for `proposed`, `attempted`, `completed_unverified`, `completed_verified`, `failed`, and `interrupted`. Holi **never** says *"मैंने कर दिया"* / *"Done!"* unless status is `completed_verified`!

### 6.10 Context Awareness & Privacy Broker (`backend/holi/core/context_awareness.py`)
- **All 10 capabilities with strict data minimization:**
  1. **Time & date awareness**: local Windows timezone (`Asia/Kolkata` / system tz), date, day of week, part of day, relative elapsed time.
  2. **Ongoing tasks**: pulls live/paused/interrupted runs (`HoliStorage`) + `BackgroundTaskTracker` active items.
  3. **Active app & window context**: reuses `WindowsUIAInspector` foreground title/app name (**metadata only**, no background screenshots).
  4. **Relevant file & project context**: user-registered workspace/project roots (`registered_projects` table/config) + recently referenced files (**never** scans the full drive!).
  5. **User-defined routines**: SQLite `routines` table (`id`, `name`, `days_json`, `start_time`, `end_time`, `action_hint`, `enabled`).
  6. **Calendar & schedule integration**: local SQLite `calendar_events` table (`id`, `title`, `start_at`, `end_at`, `notes`, `source="local"|"ics_import"`) + read-only `.ics` file importer (`POST /api/context/calendar/import-ics`), with clean adapter seam for future Google Calendar OAuth.
  7. **Location awareness (explicit opt-in ONLY)**: `location_enabled: bool = False`, manual city/region string; **zero** silent GPS or IP geolocation lookups.
  8. **Ongoing conversation & goal continuity**: joins `ConversationMemoryStore` + active run goals + verified LTM items.
  9. **Connecting current request with past info**: queries `ltm.retrieve()` + recent EI state.
  10. **Strict privacy broker & minimization**: per-source toggles in `HoliConfig` (`ctx_share_time=True`, `ctx_share_tasks=True`, `ctx_share_active_window=True`, `ctx_share_projects=True`, `ctx_share_routines=True`, `ctx_share_calendar=True`, `ctx_share_location=False`), sensitive-window blocklist/redaction (`incognito`, `inprivate`, `1password`, `bitwarden`, `keepass`, `netbanking`, `password`, `otp`, `upi`, customizable), and hard token budget so **only minimum necessary context** reaches any LLM.
- **FastAPI Endpoints:** `GET /api/context/snapshot`, `GET/POST/DELETE /api/context/routines`, `GET/POST/DELETE /api/context/calendar`, `POST /api/context/calendar/import-ics`, `GET/POST /api/context/privacy`, `GET/POST/DELETE /api/context/projects`.

### 6.11 Natural Conversational Intelligence (`backend/holi/core/conversation_state.py` + `live/session.py` + Frontend Audio)
- **All 10 capabilities:**
  1. **Adaptive turn-taking**: configurable `vad_silence_ms` / end-of-turn patience in `HoliConfig` (avoids cutting the user off mid-pause).
  2. **Clean interruption (barge-in) handling**: user speech/cancel immediately aborts active audio playback queue in frontend, emits `holi:overlay-stop-speak`, cancels pending TTS, and marks truncated assistant turn `[interrupted]` so Holi continues smoothly without repeating the whole paragraph.
  3. **Smooth continuation & contextual follow-ups**: tracks active topic stack + open question so turns flow naturally across pauses or restarts.
  4. **Natural pauses & adaptive speaking speed**: computes pacing hint (`slow_gentle | balanced | crisp_fast`) from EI state + task mode (e.g., slower/clearer when explaining code or comforting; brisk for quick tool actions), passed as instruction cue and TTS rate override where supported.
  5. **Consistent voice & style**: persists selected voice, register (`aap | tum`), and conciseness preference across restarts.
  6. **Hindi, Hinglish & English mastery**: strict language-lock per turn (natural idiomatic Devanagari or Romanized Hinglish — never awkward literal translation).
  7. **Incomplete sentences & ongoing subject tracking**: `ConversationStateTracker` maintains `active_subject`, `last_entities`, `last_urls_or_files`, and `pending_referent` so *"uska price?"*, *"aur next?"*, *"woh wala kholo"* resolve cleanly!
  8. **Anti-repetition**: stores last `12` assistant sentence openers/key phrases and injects an instruction cue avoiding recycled greetings, disclaimers, or advice.
  9. **Humor, ambiguity & indirect communication**: handles playful banter, asks **one** crisp clarifying question on genuine ambiguity, and infers practical intent behind indirect comments without overreacting.
  10. **Seamless mode switching (`listen | discuss | explain | act`)**: detects per-turn intent and transitions naturally between listening, brainstorming, step-by-step explaining, and executing PC/UI actions.

### 6.12 Personality & Relationship Continuity (`backend/holi/core/personality.py`)
- **Persistent profile (`personality_profile` table in `holi.db`, synced to Google Drive):**
  - **Immutable core identity anchors**: Holi (female Hindi/Hinglish/English AI companion), honest, grounded, non-sycophantic, privacy-respecting.
  - **Tunable style sliders (`0..1`)**: `warmth`, `humor`, `curiosity`, `directness`, `initiative`, plus `formality` (`"aap" | "tum"`), `default_brevity` (`"short" | "balanced" | "detailed"`).
  - **Personal boundaries & quiet hours**: explicit user-controlled `boundaries` list (avoided topics, nickname bans, `"no jokes in focus mode"`, quiet hours `start`/`end`) injected into every prompt.
  - **Shared-experience continuity**: surfaces important shared milestones linked from `ltm_memories` (honors `forget`/`delete` and privacy levels immediately).
  - **Contextual humor, curiosity & appropriate initiative**: enabled only when current EI state + boundaries permit.
  - **Unified cross-model persona block (`build_unified_persona_block()`)**: single source of truth prepended across Gemini Live (`live/session.py`), `UnifiedLLMClient` (`core/llm.py` — Gemini/OpenAI/Anthropic/Ollama), `/api/vision/identify`, and `sentiment.py`, guaranteeing the **same Holi** across every model!
  - **User-approved-only evolution**: `personality_proposals` table logs suggested tweaks learned from repeated preferences (e.g., *"You often ask for concise Hindi answers — tighten default brevity?"*). Nothing mutates core sliders/traits until the user explicitly approves via UI or voice (`GET /api/personality`, `PATCH /api/personality`, `GET /api/personality/proposals`, `POST /api/personality/proposals/{id}/approve|reject`).

### 6.13 Personal Assistant & Digital-Life Management (`backend/holi/core/assistant.py`)
Reuses existing `calendar_events`, `routines`, `registered_projects` (`6.10`), `workflows/engine.py`, `discovery.py`, `long_term_memory.py`, `mcp/server.py`, and Electron desktop notifications:
1. **Calendar, task & project management**: SQLite `pa_tasks` (`id`, `title`, `project_id`, `priority`, `status: todo|in_progress|blocked|done`, `due_at`, `notes`) + `pa_projects` (linked to `registered_projects` roots) + `calendar_events`.
2. **Smart reminders**: SQLite `pa_reminders` (`id`, `title`, `trigger_at`, `context_tag`, `status: pending|fired|snoozed|done`, `repeat_rule`) with lightweight background scheduler emitting WebSocket events + native Electron `Notification` toasts (snooze/complete).
3. **Email assistance (draft-only by default)**: clean `EmailAdapter` seam supporting pasted email text or `.eml` files offline (IMAP/Gmail OAuth pluggable later); summarizes threads, extracts action items & follow-ups, drafts replies — **never sends automatically without explicit user approval**.
4. **File organization (dry-run-first + undo receipt)**: `POST /api/assistant/files/plan` previews moves by type/date/project strictly inside a user-selected directory (blocks Windows system paths); `POST /api/assistant/files/apply` executes approved moves and writes a `SHA-256` undo manifest (`POST /api/assistant/files/undo`).
5. **Research assistance**: combines `discovery.py` + `long_term_memory.py` + optional Gemini synthesis into structured cited research briefs (`summary`, `key_points`, `sources`, saveable to PKM).
6. **Personal knowledge management (PKM)**: unifies `pinned_notes`, `ltm_memories`, and research briefs (`pa_knowledge_items` searchable + tagged + synced via `drive_sync.py`).
7. **Workflow automation & app integrations**: connects straight to existing `workflows/engine.py` (0-LLM replay + SHA-256 receipts), `mcp/server.py`, and Windows app launchers.
8. **Meeting preparation & follow-up tracking**: pre-meeting briefs built from calendar event + linked project/notes/people (`ltm_entities`), plus `pa_followups` tracking pending action items & due reminders.
9. **Goal tracking & daily planning**: `pa_goals` (target date, milestones, progress %) + `GET /api/assistant/daily-plan` combining today's calendar, due tasks, reminders, active goals, and approved routines.
10. **User-approved recurring routines**: `routines` table enforces `approved: bool = False` — suggested routines stay inactive until the user approves them.
- **FastAPI Endpoints:** `/api/assistant/tasks`, `/api/assistant/projects`, `/api/assistant/reminders`, `/api/assistant/email/draft`, `/api/assistant/files/plan|apply|undo`, `/api/assistant/research`, `/api/assistant/knowledge`, `/api/assistant/meetings/prep`, `/api/assistant/followups`, `/api/assistant/goals`, `/api/assistant/daily-plan`.

### 6.14 Learning & Personalization Engine (`backend/holi/core/learning_engine.py`)
1. **Preference & recurring-workflow discovery**: detects repeated tool/workflow chains across `runs` and proposes candidates to compile into `workflows/engine.py`.
2. **Correction learning & better suggestions**: logs `user_correction` signals (LTM edits, EI corrections, gender overrides, edited drafts/plans) in `learned_signals` so suggestions adapt immediately.
3. **Successful solutions & repeated-mistake detection**: SQLite `solution_patterns` tracks `(problem_signature, strategy, tool, successes, failures, last_seen)` cross-referenced with `IssueTaskLogStore` and `evaluator.py` so Holi avoids repeating strategies that already failed.
4. **Strategy improvement feedback**: supplies historical success/latency scores to `planner.py` / `router.py` modality & tool selection.
5. **Reusable skills & reliability scoring**: `learned_skills` links compiled repeatable workflows with live `runs`, `verified_passes`, `failures`, `reliability_score`, `avg_latency_ms`, `last_verified_at`; skills below threshold are flagged `needs_review`.
6. **Versioned, user-approved learned rules**: `learned_rules` (`rule_key`, `version`, `rule_text`, `scope`, `status: proposed|approved|disabled|superseded`, `evidence_count`, `approved_at`) with full rollback (`GET /api/learning/rules`, `POST /api/learning/rules/{id}/approve|disable|rollback`).
7. **Hard Safety Boundary — NO unrestricted self-modification of critical code**: the Learning Engine writes **only** declarative SQLite data rows and compiled workflow JSON specs inside `%APPDATA%\Holi\`. It **never** modifies `backend/holi/**`, `desktop/**`, build configs, or `SafetyGate` code, and never installs executable code automatically.
- **FastAPI Endpoints:** `GET /api/learning/suggestions`, `GET /api/learning/patterns`, `GET /api/learning/skills`, `POST /api/learning/skills/{id}/evaluate`, `GET /api/learning/rules`, `POST /api/learning/rules/{id}/approve|disable|rollback`.

### 6.15 Persistent Custom Instructions (Manual Settings UI + Voice Dictation)
- **Storage:** `custom_instructions: str = ""` (plain text, up to `8000` chars) persisted in `HoliConfig` (`%APPDATA%\Holi\config.json`) AND mirrored safely into SQLite (`holi.db` → `user_instructions` table, synced to Google Drive via `drive_sync.py` — **zero API keys ever exported**).
- **Automatic Universal Injection:** `build_unified_persona_block()` in `personality.py` appends the saved `[USER CUSTOM INSTRUCTIONS]` block **for all future AI responses** across:
  - Gemini Live (`backend/holi/live/session.py`)
  - `UnifiedLLMClient` (`backend/holi/core/llm.py` — Gemini, OpenAI, Anthropic, Ollama)
  - `/api/vision/identify`
  - `sentiment.py` (when relevant)
  - Existing prompt logic, `SafetyGate`, gender rules, and anti-hallucination guardrails remain intact and take precedence over conflicting unsafe instructions.
- **Voice Dictation & Management:** Hindi/Hinglish/English commands (*"ये इंस्ट्रक्शन सेव करो कि..."*, *"मेरे इंस्ट्रक्शन जोड़ो..."*, *"add custom instruction..."*, *"save instruction..."*, *"show my custom instructions"*, *"clear custom instructions"*) append/save/show/clear immediately via `POST/GET /api/settings/custom-instructions` (or `PATCH /api/settings`).
- **Settings UI (`SettingsView`):** dedicated plain-text **`Custom Instructions`** card with character count, Save, Append, Clear, and live status badge.
  - **Styling Honesty Note:** `HOLI-S-WORLD` currently uses the **Liquid Glass** theme system (`aurora`, `crystal`, `mercury`, `prism_sync`, `sunset`, `emerald`, `midnight` — **not** Swiss Red & White). The `Custom Instructions` section will strictly inherit and preserve the existing `liquid-glass` styling and all existing settings without altering the app's theme.

### 6.16 Speaker Verification (Voice ID) & Active Speaker Identity (`backend/holi/voice/security.py` + `live/session.py`)
Upgrades Holi's **existing** `OwnerSpeakerVerifier` (already wired into `live/session.py:458-490`) into a hardened, zero-friction, background **Voice ID Gate + Owner vs Guest Identity System**:
- **Enrolled Owner Profile & Background Voice ID:**
  - `owner_name`, `owner_instructions`, 3–5 natural speech enrollment samples (Hindi, Hinglish, or English — zero rigid passphrase!) producing an L2-normalized local voiceprint (built-in NumPy Log-Mel Cepstral + delta embedding out-of-the-box, with optional drop-in **ECAPA-TDNN ONNX** model support).
  - Works silently across the room while typing or looking away — zero PINs, popups, or camera needed.
- **3 Real Gaps Fixed in `live/session.py`:**
  1. **Wake-Word Requires Voice ID (Blocks TV / YouTube / Friends Saying `"Holly"`):** today line 458 sets `awake_until = now + 18.0` *before* checking the speaker. Now the wake event is held pending until `OwnerSpeakerVerifier` verifies the voice (~`300 ms` local check); non-owner `"Holly"` hits from TV, YouTube, podcasts, or bystanders immediately cancel wake and are **dropped locally**.
  2. **Clean Silence-Based Buffer Reset + `400 ms` Pre-Roll Ring Buffer:** today `speaker_buf` retains mixed rolling audio across pauses (allowing a friend speaking right after the owner to briefly spoof verification). Now `speaker_buf` clears after `> 600 ms` non-speech so each speaker is scored cleanly, and a `400 ms` pre-roll buffer replays the owner's first syllable once verified so natural speech isn't clipped!
  3. **Acoustic Echo Guard + Saved-Quota Telemetry:** suppresses wake/triggers while Holi is outputting audio, and tracks `blocked_audio_seconds` & `saved_cloud_turns` (displayed in `Settings` / `Voice` UI so you see the exact Gemini API quota saved by local filtering before anything hits the cloud!).
- **Two-Policy Mode (`owner_only` vs `allow_guest_basic` toggle):**
  - **`owner_only` (default strict gate):** any audio that fails Voice ID is dropped **100% locally** before reaching Gemini Live / STT (saves cloud quota & blocks bystanders from opening apps, reading notes, or running PC actions).
  - **`allow_guest_basic` (optional Guest Mode toggle):** lets guests use safe basic chat while enforcing a **hard Owner Privacy & Security Barrier**:
    - Excludes owner's `private`, `sensitive`, and `never_share` LTM memories, calendar details, locked/owner notes, and files from prompts.
    - Blocks opening apps, reading notes, or running desktop/PC actions for non-owner speakers.
    - Runs `SpeakerGenderEstimator` independently for the guest's voice.
    - Emits `speaker_identity` WebSocket event (`Owner: <name>` vs `Guest Speaker`) and injects `[ACTIVE SPEAKER: Guest]` into Gemini Live.
- **Optional Known Speakers Table (`known_speakers` in SQLite):** enroll family/friends (`id`, `name`, `relationship`, `gender_hint`, `voiceprint_json`, `custom_instructions`, `is_owner`, `privacy_tier`).
- **Manual / Voice Override & Honesty:** user can switch identity manually (`owner mode` / `guest mode` / badge toggle). Laptop-mic voiceprint matching strongly filters accidental triggers, TV/YouTube, and bystanders, while high-risk destructive actions stay doubly gated by `SafetyGate` approval (never treated as cryptographic auth).
- **FastAPI Endpoints:** `GET /api/voice/identity`, `POST /api/voice/owner-profile` (`owner_name`, `owner_instructions`, `threshold`, `policy: "owner_only"|"allow_guest_basic"`), `GET /api/voice/stats` (rejected audio seconds & saved turns), `GET/POST/DELETE /api/voice/speakers`.

### 6.17 Custom Hand Gesture Recognition & Action Mapping (`CameraFaceTracker.tsx` + `gestureEngine.ts`)
- **Single-Camera Local Engine (zero API quota, reuses HP Wide Vision stream):**
  - Uses `@mediapipe/tasks-vision` (`GestureRecognizer` WASM + small offline `.task` model bundled in `desktop/public/models/` — Windows x64 Electron-safe, zero native MSVC compile needed) running locally in the same `CameraFaceTracker` webcam stream whenever `Gesture Control` is enabled.
  - Strictly optional CPU budget: completely paused when Gesture Control is OFF (`0%` extra CPU).
- **Supported Gestures (Out-of-the-Box):**
  - Static hand gestures: `open_palm` (✋), `closed_fist` (✊), `thumb_up` (👍), `thumb_down` (👎), `victory` (✌️), `pointing_up` (☝️), `i_love_you` (🤟).
  - Dynamic landmark motion gestures: `wave_hand` (👋), `swipe_left` (👈), `swipe_right` (👉).
- **Customizable `Gesture → Action` Settings (`SettingsView` + `Camera` drawer, persisted in `HoliConfig.gesture_mappings` & `localStorage`):**
  - Editable starter map (each gesture can be enabled/disabled or reassigned):
    - `open_palm` → Stop speaking / mute mic
    - `thumb_up` → Approve pending safe action / Yes
    - `thumb_down` → Cancel / Dismiss
    - `victory` → Toggle Mini-Browser
    - `pointing_up` → Trigger Auto-Camera Visual Look
    - `closed_fist` → Emergency Pause / Stop task
    - `wave_hand` → Wake / Greet Holi
    - `swipe_left` / `swipe_right` → Previous / Next tab or scroll
  - Supports **custom quick command binding** per gesture (high-risk commands still respect `SafetyGate` approval!).
- **Anti-False-Trigger Guardrails:**
  - Configurable **confidence threshold** (default `0.75`), **continuous hold duration** (default `650 ms`), and **cooldown timer** (default `2000 ms`).
  - Live overlay feedback ring (`Hold 👍 ...` → `✓ Triggered`) before firing so accidental hand movement near the face never misfires.
- **FastAPI / Config:** `gesture_enabled: bool = False` (or user-enabled default), `gesture_hold_ms: int = 650`, `gesture_cooldown_ms: int = 2000`, `gesture_mappings: list[dict]`.

### 6.18 Acoustic Sound Trigger Detection — Finger Snap & Clap (`backend/holi/voice/security.py`)
- **Zero-dependency Local NumPy DSP Engine (`AcousticTriggerDetector`):**
  - Runs on the existing 16 kHz mono mic stream (near-zero CPU, zero API quota, zero extra pip packages; completely skipped when disabled).
  - **Adaptive Noise Floor + Onset Detection:** measures sudden RMS attack spikes relative to rolling ambient background noise (handles HP Victus fan/room noise cleanly).
  - **Spectral Discrimination (Snap vs Clap vs Noise):**
    - **`snap` (Finger Snap):** ultra-short sharp impulse (`~10–60 ms` decay) with energy concentrated in high frequencies (`~2–6.5 kHz`).
    - **`clap` (Hand Clap):** broader broadband impulse (`~40–180 ms` decay) spanning mid-high frequencies (`~0.8–4 kHz`) with wider spectral spread than a snap.
    - **Rejects false spikes:** ignores low-frequency desk thumps (`< 600 Hz` dominant) and sustained speech/coughs (`> 220 ms` envelope).
  - **Pattern Grouping:** detects `single_snap`, `double_snap`, `single_clap`, `double_clap`, and optional `triple_clap` using a `180–650 ms` pairing window.
- **Anti-False-Trigger Guardrails:**
  - Configurable **sensitivity** slider (`0..1`), **cooldown timer** (default `1200 ms`), **double-only mode** option for noisy rooms, and **echo guard** (suppressed while Holi is actively outputting TTS/audio so speaker sound never triggers actions).
  - Emits `sound_trigger` WebSocket event (`{ trigger, confidence, peak_hz, decay_ms }`) with live **Test / Calibration meter** in Settings.
- **Customizable `Sound → Action` Mapping (`HoliConfig.sound_triggers_enabled`, `sound_trigger_sensitivity`, `sound_trigger_mappings`):**
  - Starter defaults (all editable/disableable + custom quick-command option; high-risk actions still respect `SafetyGate` approval):
    - `single_snap` (🫰) → Toggle Mic Mute / Stop Speaking
    - `double_snap` (🫰🫰) → Auto-Camera Visual Look
    - `single_clap` (👏) → Toggle Mini-Browser (or Pause/Resume)
    - `double_clap` (👏👏) → Wake / Summon Holi Overlay & Listen
    - `triple_clap` (optional) → Emergency Pause / Hide Overlay
- **FastAPI / Voice Config:** `GET/POST /api/voice/sound-triggers` (settings + test status).

### 6.19 Voice-Controlled Smart Screenshot (`backend/holi/grounding/capture.py` + `pc_actions.py`)
Reuses existing `capture_screen_with_rect()`, `get_primary_monitor_rect()`, `get_virtual_desktop_rect()`, `WindowsUIAInspector`, and `OmniSetOfMarkParser` — upgraded from `ms-screenclip:` only into full voice-driven Windows x64 capture:
- **Capture Scopes (Hindi / Hinglish / English voice + live tool `take_screenshot`):**
  1. **`fullscreen` / `all_monitors`:** captures the primary monitor or full multi-monitor desktop (`"take a screenshot"`, `"full screen screenshot lo"`, `"पूरे स्क्रीन का स्क्रीनशॉट लो"`, `"all monitors screenshot"`).
  2. **`active_window`:** captures the exact DPI-scaled bounds of the currently focused window via Win32 `GetForegroundWindow` + `DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS)` so shadows/borders stay crisp (`"screenshot this window"`, `"is window ka screenshot lo"`).
  3. **`window` (specific app/window):** matches open window titles via `WindowsUIAInspector` (e.g., *"Chrome ka screenshot lo"*, *"VS Code ka screenshot lo"*, *"WhatsApp ka screenshot lo"*); attempts background `PrintWindow` or bounds crop cleanly.
  4. **`interface` / `region` (particular UI panel/area):** uses `WindowsUIAInspector` + `OmniSetOfMarkParser` to find the named pane/control inside an app (e.g., *"chat area ka screenshot lo"*, *"sidebar ka screenshot lo"*, *"screenshot the settings panel"*) and crops strictly to its DPI-accurate bounding box.
  5. **`interactive`:** launches Windows Snipping Tool (`ms-screenclip:`) when the user explicitly asks to drag/select an area manually.
- **Output, Privacy & Instant Actions:**
  - Saves timestamped PNGs to `%USERPROFILE%\Pictures\Holi Screenshots\` (configurable `HoliConfig.screenshot_dir`).
  - Auto-copies the captured image to the **Windows clipboard** (toggleable, ready for instant `Ctrl+V`).
  - Temporarily hides Holi's own floating overlay during capture (`hide_overlay_during_capture=True` default) so the avatar never covers the screenshot.
  - Shows preview thumbnail in Captions/Toast with **Copy**, **Open Folder**, **Analyze with Vision**, and **Pin to Notes**.
- **FastAPI Endpoints:** `POST /api/capture/screenshot`, `GET /api/capture/screenshots`.

### 6.20 Samsung Notes-Style Notepad (`HoliNotesPanel.tsx` + `backend/holi/core/notes_store.py`)
- **Overlay Toolbar Button + Voice Show/Hide:**
  - Dedicated **Notes button (`btn-notes`)** right on the floating companion overlay toolbar (relays `toggle-notes` via `holi:overlay-action` & `ui_control`).
  - Hindi / Hinglish / English voice commands: *"नोटपैड खोलो"*, *"मेरा नोटपैड दिखाओ"*, *"open notepad"*, *"notes open karo"*, *"नोटपैड बंद करो"*, *"notes hata do"*, *"close notepad"*, *"नया नोट बनाओ..."*, *"नोट ढूँढो..."* (plus `Ctrl+Shift+N` shortcut).
- **Full Samsung Notes-Style Features:**
  - **Unlimited nested folders & sub-folders** (`note_folders` with `parent_id`, color, icon, sort order, breadcrumb navigation, drag/move notes across folders, **Trash / Recycle Bin** with 30-day restore).
  - **Rich editor:** titles, H1/H2/H3 headings, bold/italic/underline/strikethrough, bullet & numbered lists, **interactive checklists**, text color & highlighter, code blocks, quotes, and **page templates** (blank, lined, grid, daily planner, meeting notes).
  - **Attachments & ink:** inline image/screenshot paste (`Ctrl+V` or direct insert from Voice Smart Screenshot), **voice-to-text dictation**, **freehand drawing / sketch `<canvas>`** (pen, highlighter, eraser, undo — saved as PNG), and **voice memo audio clips**.
  - **Organization & privacy:** **Pin to top**, **Favorites**, color-coded **tags**, **optional Note Lock** (local PIN/password hash; locked notes are excluded from cloud LLM prompts!), instant **FTS5 `unicode61` search** (Devanagari + English), **Grid / List view**, sort options, and **Export** (`.md`, `.txt`, HTML/PDF print).
  - **Optional Holi AI actions (user-clicked only):** Summarize, Clean up grammar, Extract tasks → Assistant, Pin to Long-Term Memory.
- **Local SQLite WAL + Google Drive Sync:**
  - Tables inside `%APPDATA%\Holi\holi.db`: `note_folders`, `rich_notes` (+ FTS5 index), `note_attachments` (files stored in `%APPDATA%\Holi\note_attachments\`).
  - Synced automatically by **`drive_sync.py`** (`holi-ltm-snapshot.db` + `holi-notes-backup.json` + `note_attachments\` mirror + SHA-256 manifest + rolling 10 snapshots).
- **FastAPI Endpoints:** `/api/notepad/folders`, `/api/notepad/notes`, `/api/notepad/notes/{id}/restore`, `/api/notepad/search`, `/api/notepad/attachments`, `/api/notepad/export`.
- **Smart Voice Filing, Targeting & Safe Edit (`manage_note` Live Tool):**
  - Tool signature: `manage_note(action="create"|"append"|"prepend"|"insert_under_section"|"add_checklist"|"move"|"replace", content, folder_path, title, section_heading, create_missing_folder, tags)`.
  - **Nested Folder Resolution:** fuzzy-matches paths like `"Work/Projects/Holi"` or *"Personal के अंदर Health में"*; creates missing folder only when requested (or asks once before creating so notes never land in the wrong spot).
  - **Title & Section Placement:** appends/prepends into an existing note by exact/fuzzy title, inserts under a specific heading (`"Tasks"`), adds interactive checklist items (*"Shopping List में दूध जोड़ दो"*), creates a new titled note in the chosen folder, or moves an existing note to another folder/sub-folder.
  - **Ambiguity Check:** if multiple notes match a title across different folders, asks **one** quick clarifying question (*"Work/Notes या Personal/Notes?"*) instead of overwriting the wrong note.
  - **Verified Save + Undo:** passes through `action_verifier.py` (reads back `{ note_id, folder_path, title, char_count }` from SQLite before saying *"सेव हो गया!"*) and saves a pre-edit revision so *"undo कर दो"* restores immediately.

### 6.21 Reorganized Settings Hub & Close-to-Background Companion (`SettingsView` + `main.cjs`)
- **Reorganized `SettingsView` (replacing the current 800-line single flat scroll with mismatched borders):**
  - Clean **left category sidebar** (collapses to pill tabs on narrow widths) + top **instant search bar** + uniform `liquid-glass` cards + **sticky bottom Save/Unsaved bar**.
  - **7 clear categories:**
    1. **`General & Appearance`** — UI language (`HI/EN`), Glass theme picker, **Close-to-Background toggle** (`Keep Companion Alive on Close`, default `true`), Screenshot folder & clipboard/overlay-hide toggles.
    2. **`AI & Models`** — Provider, API key (masked + Test), Cloud/Live model, Voice & language lock, Turn-taking `vad_silence_ms`, Rate limits (`RPM/RPD`), collapsible Local Ollama.
    3. **`Custom Instructions & Persona`** — Plain-text `Custom Instructions` (`Save / Append / Clear`), Personality sliders (`warmth`, `humor`, `curiosity`, `directness`, `initiative`, `aap/tum`), boundaries, quiet hours, pending personality proposals.
    4. **`Voice, Identity & Audio Triggers`** — Owner Voice Profile (`owner_name`, `owner_instructions`, enrollment), Speaker Gender (`Auto | Male | Female`), `Sound Trigger (Snap/Clap) → Action` table + sensitivity + live mic test meter, Global mute hotkey.
    5. **`Camera, Gaze & Gestures`** — Default camera picker (`HP Wide Vision HD Camera`), Gaze mode (`Off | Cursor | Eye | Auto`), mouse-idle cooldown (`2.5 s`), `Gesture → Action` table (confidence, hold, cooldown).
    6. **`Privacy, Context & Backup`** — Per-source Context Awareness toggles (`Time`, `Tasks`, `Window`, `Projects`, `Routines`, `Calendar`, opt-in `Location` OFF default), sensitive-window redaction blocklist, Routines approval toggles, Local Calendar/`.ics` import, Google Drive Backup folder & sync status.
    7. **`System & Updates`** — Execution backend / SafetyGate, External install toggle, Auto-update check, Diagnostics & Reset.
- **Close Main Window → Keep Floating Companion Overlay Alive (`desktop/electron/main.cjs`):**
  - Today closing `mainWindow` kills `overlayWindow` and calls `app.quit()`. With `keep_overlay_alive_on_close = true` (default):
    - `mainWindow.on("close")` calls `ev.preventDefault(); mainWindow.hide()` unless `isQuitting === true` (real exit via Tray → `Quit Holi` or `Ctrl+Q` / OS shutdown).
    - `mainWindow` sets `backgroundThrottling: false` so voice, reminders, Drive sync, gaze, gestures, and Snap/Clap keep running reliably in the background with **zero taskbar clutter**.
    - The **floating companion overlay (`overlayWindow`) stays visible on screen** and unaffected.
    - Clicking **Expand** on the overlay toolbar (or double-clicking the **System Tray icon**) brings `mainWindow` right back.
  - **Windows System Tray (`Tray` using `holi-icon.ico`):**
    - Menu: `Open Holi Studio`, `Show / Hide Companion Overlay`, `Toggle Mic Mute`, `Quick Screenshot`, `Open Notepad`, `Quit Holi` (the clean shutdown path that closes overlay & stops the Python backend).

### 6.22 Unified Full-App Voice Control Registry (`pc_actions.py` + `App.tsx`)
Stops Holi from ever falsely saying *"I can't do that"* for controls she owns — every tab, toolbar button, drawer, theme, overlay option, customizer, and non-secret setting becomes voice-controllable through one unified registry:
- **3 Catch-All Gemini Live Tools (in `LIVE_PC_TOOL_DECLARATIONS` + `parse_direct_voice_command`):**
  1. `control_app_ui(action, target, value)` — covers:
     - **Navigation:** open any main tab (`voice`, `studio`, `grounding`, `workflows`, `code`, `browser`, `memory`, `assistant`, `logs`, `mcp`, `previews`, `settings`) or sub-tab (`Memory → Backup & Sync`, `Settings → Camera & Gestures`, etc.).
     - **Window & Tray:** show/hide main window to background, minimize, maximize, pin/unpin always-on-top, show/hide floating companion overlay.
     - **Overlay Toolbar:** Orbit/Companion mode, scale %, position/monitor, show/hide dock or studio panel, captions ON/OFF, caption language (`hi | en | hinglish`), mic mute/unmute.
     - **Tools & Drawers:** Mini-Browser, Samsung Notes Notepad (open/close/create/search), Screenshot (all scopes), Camera/Gaze (`off | cursor | eye | auto`), Gesture Control ON/OFF, Sound Triggers (Snap/Clap) ON/OFF, Drive Sync Now, Memory Consolidate.
     - **Interface & Appearance:** switch Glass Theme (`aurora`, `crystal`, `mercury`, `prism_sync`, `sunset`, `emerald`, `midnight`), switch UI Language (`hi | en`).
  2. `update_app_setting(key, value)` — safely updates any allowlisted non-secret field in `HoliConfig` (validation + instant sync to backend & UI; **never** accepts API keys/secrets).
  3. `customize_companion(target="avatar"|"orbit", patch={...})` — edits colors, bindi style, jhumka swing, hair sway, orbit shape, glow, scale, and expressions directly by voice.
- **Tool-First System Prompt Rule (`live/session.py`):**
  - Explicitly tells Holi she owns and controls Holi's entire interface, toolbar, settings, and companion via these tools — execute immediately instead of refusing.
  - Only ask confirmation or refuse for: (a) API keys/secrets, (b) destructive/high-risk PC actions gated by `SafetyGate` (file deletion, registry/admin changes, sending emails, payments), or (c) capabilities genuinely outside the app.
- **Truthful Execution Ack Loop (`ui_control` → `ui_control_ack`):**
  - Backend sends `ui_control` with `request_id`; frontend dispatcher `executeUiControlAction()` runs the real React/Electron action and emits `ui_control_ack` (`{ request_id, ok, detail }`). Holi only confirms *"Done!"* when `ok === true`, and reports the real reason if something fails.

### 6.23 Autonomous Floating Overlay Mini-Browser (`overlayBrowserWindow` in `main.cjs`)
- **Compact Always-On-Top Pop-Over Anchored Beside the Avatar:**
  - Lightweight frameless `BrowserWindow` (`overlayBrowserWindow`, rounded `liquid-glass`, resizable, skips taskbar) anchored neatly beside `overlayWindow` (auto-flips left/right to stay inside the active Windows work area!).
  - Reuses the exact same `MiniBrowserPanel` React component (`#mini-browser`) using `show()` / `hide()` for instant zero-flicker open/close — **never forces the giant main Studio window to pop up when `mainWindow` is hidden in the background!**
- **Zero-Friction Auto-Open & Load (No need to say "open mini browser"):**
  - Natural Hindi/Hinglish/English intents like *"ye wali video dikhao"*, *"mujhe <topic> ki video dekhni hai, dikhana"*, *"show me a video about..."*, *"ye article padhao / dikhao"* automatically trigger:
    1. `discovery.py` search (`POST /api/discovery/search`),
    2. Show `overlayBrowserWindow` beside Holi's avatar,
    3. Load the top matching **YouTube embed** (for video requests) or **safe Reader preview** (for articles/websites) immediately!
  - Explicit external browser requests (*"Chrome kholo"*, *"Edge mein kholo"*, *"open in external browser"*) still launch the user's real Windows browser.
- **Smart Auto-Close / Dismiss:**
  - Closes/hides immediately on voice (*"band karo"*, *"hata do"*, *"close it"*, *"video band karo"*, *"hide browser"*), toolbar button, `Esc` / `X`, or optional **idle auto-hide** timer (only when no video is playing / user toggles it ON).
  - Keeps `overlay.html`'s Browser button synced (glowing cyan while `overlayBrowserWindow` is visible).

### 6.24 Strict Post-Action Verification Gate — Zero Fake "Done!" (`backend/holi/control/action_verifier.py`)
Fixes the real root causes spotted in `backend/holi/control/pc_actions.py` (`887-933`, `1013-1038`) where tools return `ok: True` immediately after firing (or even when `simulated: True`) without checking Windows state:
- **Mandatory Tool Truth Contract** (every `pc_actions.py` tool response):
  - `{ ok, verified, simulated, status: "completed_verified" | "completed_unverified" | "simulated" | "failed" | "blocked", evidence, error }`
- **Real Post-Action Verifiers per Action:**
  - `open_app`: polls `psutil` + `WindowsUIAInspector` window list (up to `~3.5 s`) → `completed_verified` only when the matching process/window actually appears (`evidence: { pid, window_title }`).
  - `open_url` / `search_web`: verifies a browser window came forward or title/tab changed; otherwise honestly marks `completed_unverified`.
  - `position_window` / `window_control`: reads back real window rect via Win32 `GetWindowRect` / `DwmGetWindowAttribute` and confirms position/maximize/minimize actually changed.
  - `copy_current_url` / `copy_selection` / `paste_text`: compares Windows clipboard before/after to prove the text actually changed or matched.
  - `click_element` / `type_text`: verifies post-action UIA/SoM delta (focus change, text readback, or active window change).
  - `run_powershell` / file actions: requires real `exit_code == 0` plus `Path.exists()` / file size / SHA-256 check when writing files.
  - `control_app_ui` / `update_app_setting` / `customize_companion`: waits briefly for real frontend **`ui_control_ack`**.
- **Sandbox / Dry-Run Honesty Fix:** `simulated: True` now returns `status: "simulated"` and `verified: False` (never disguised as a real `"Done!"`).
- **One Alternate-Method Retry + Honest Failure Badges:** retries once via a fallback method when safe (e.g., Start Menu → direct executable lookup), otherwise emits amber/red `Unverified` / `Failed` badge in Captions/Studio and auto-logs to `IssueTaskLogStore`.
- **Hard Anti-Fake-Done Prompt Rule (`live/session.py`):** Holi may **NEVER** say *"हो गया!"*, *"खुल गया!"*, or *"Done!"* unless the tool actually returned **`status == "completed_verified"` AND `verified == true`** with evidence (or clearly labels simulated dry-runs, unverified attempts, and failures!).

### 6.25 Wispr Flow-Style Smart Voice Dictation (`backend/holi/voice/dictation.py`)
- **Works in ANY Windows App (Voice + Hotkey + Overlay Pill):**
  - Trigger via voice (*"टाइपिंग शुरू करो"*, *"डिक्टेशन ऑन करो"*, *"start dictation"*, *"रोको / हो गया"*), configurable global hotkey (`Ctrl+Alt+Space`), or the Companion Overlay / Notepad button.
  - Inserts polished text directly at the **active Windows cursor** (WhatsApp, Chrome, VS Code, Word, Notepad, Holi Notes) via existing Unicode `type_text` / clipboard-restore paste, verified via `action_verifier.py`.
- **Pause-Aware Streaming Buffer:**
  - Keeps the same sentence open during natural breath/thinking pauses (`~900–1400 ms`), commits cleanly on longer pause (`~2.2 s`) or stop command, showing a minimal floating pill (`Listening…` → `Polishing…` → `Inserted`).
- **Two-Stage Filler, Disfluency & Stutter Cleanup (Hindi + Hinglish + English):**
  - **Stage 1 — Instant Offline Cleaner (0 ms, zero API quota):**
    - Strips fillers: `हम्म`, `अम्म`, `उं`, `हां हां`, `वो क्या बोलते हैं`, repeated `मतलब`, `um`, `uh`, `hmm`, `erm`, filler `like`, `you know`.
    - Collapses stutters & false starts (*"मैं मैं कल कल जाऊंगा"* → *"मैं कल जाऊंगा"*).
    - Resolves inline self-corrections (*"कल 5 बजे, नहीं नहीं 6 बजे मिलना है"* → *"कल 6 बजे मिलना है"*).
    - Converts spoken punctuation/layout (*"पूर्ण विराम / full stop"*, *"कॉमा / comma"*, *"नई लाइन / new line"*, *"नया पैराग्राफ / new paragraph"*, *"प्रश्न चिह्न / question mark"*).
  - **Stage 2 — Optional Smart AI Polish (Gemini / Local Ollama):**
    - Smooths punctuation, capitalization, and sentence flow while **strictly locking the user's meaning, tone, and language (never auto-translating)**.
    - Adapts lightly to active window context (respecting privacy toggles): crisp in email/docs, casual clean in WhatsApp, exact casing in VS Code.
    - Auto-falls back to Stage 1 offline cleaner if offline or no API key (never drops spoken text).
- **Personal Dictionary & Undo:** custom spellings list (names, brand terms, `"Antigravity"`), Raw-vs-Polished preview, and 1-click/voice Undo (*"लास्ट डिक्टेशन undo करो"*).
- **FastAPI Endpoints:** `POST /api/dictation/polish`, `GET/POST /api/dictation/dictionary`, plus `start_dictation` / `stop_dictation` in `pc_actions.py`.

### 6.26 Approved Daily-Life & Reliability Add-Ons (9 Items — Gaming Mode Excluded)
*(Note: **Gaming & Battery Saver Mode** was explicitly excluded per user request.)*
1. **Smart Clipboard History & Quick AI Actions (`clipboard_store.py`):** searchable local SQLite history of recent copied text/links/code/images (`Ctrl+Shift+V` & voice), auto-skipping password managers/OTP-like secrets; actions for summarize, explain in Hindi/Hinglish, and paste.
2. **Offline Voice Fallback (Zero-Install First):** Level 1 uses **Windows built-in SAPI/OneCore TTS** + local direct command parser (`pc_actions.py`) + optional Windows Speech Pack (no separate software install!). Level 2 (strictly optional, user-triggered download inside Settings) supports `faster-whisper` STT + `Piper` TTS models for high-accuracy offline Hindi/Hinglish.
3. **Fullscreen & Screen-Share Auto-Hide:** detects fullscreen media/presentations or Zoom/Meet/Teams sharing windows (`WindowsUIAInspector` / Win32 rect check) and automatically shrinks/hides `overlayWindow` so nothing blocks slides or leaks during screen shares.
4. **Auto-Start with Windows + Backend Watchdog:** optional Windows startup toggle (`HKCU\...\Run` / Electron `setLoginItemSettings`) launching quietly into System Tray + Companion Overlay, plus a lightweight health-check watchdog in `main.cjs` that automatically restarts `holi-backend.exe` on crash.
5. **Live Screen Translate & Error Explainer (`OCR + Hotkey/Voice`):** hotkey or *"ye error samjhao"* captures selection/active error popup, extracts text via local OCR / Vision fallback, and explains it in simple Hindi/Hinglish right beside the avatar.
6. **Live Meeting / Lecture Notes (Mic + WASAPI Loopback):** captures mic + optional system loopback audio (Windows x64) → rolling bilingual transcript → 1-click **Summary + Decisions + Action Items** saved directly into the Samsung Notes-style Notepad (`notes_store.py`).
7. **Focus / Pomodoro & Break Companion:** *"45 minute focus session lagao"* → silences non-urgent popups, tracks time on the active registered project, and gives a gentle stretch/hydration reminder after completion.
8. **Smart Mic/Headset Switcher & Health Monitor:** quick/voice switching between built-in mic, Bluetooth earbuds, and USB headset, plus alerts when Windows mutes the mic, disconnects the active BT device, or clips audio (which degrades Voice ID & Snap/Clap).
9. **First-Run Onboarding Wizard + 1-Click "Holi Doctor":** guided 2-minute Windows setup (API key check, HP Wide Vision camera check, 3 quick Voice ID samples, Google Drive folder pick, Snap/Clap calibration) plus a **Holi Doctor** diagnostics panel in Settings that verifies backend, SQLite, Drive folder, mic, camera, and overlay IPC in one click.

### 6.27 Unified UI Touchpoints
- **`Voice` (`PrismHomeView`)**: Companion Studio drawers (Avatar, Orbit, Camera/Gaze `Off | Cursor | Eye | Auto` + HP Wide Vision default + Gesture Control toggle & live indicator, Sound Trigger badge `Snap/Clap ON/OFF`, Speaker Identity pill `Owner / Guest` + Speaker Gender `Auto | Male | Female`, Mood/EI pill showing probabilistic label & `listen/solve` mode, Conversation Mode pill `listen | discuss | explain | act`, Mini-Browser toggle, Notepad toggle, Screenshot preview actions).
- **`Studio` (`StudioView`)**: Branching DAG view with distinct **`Proposed` / `Attempted` / `Verified` / `Unverified` / `Failed` / `Interrupted`** badges, Sub-agent lane indicator, Alternate-approach history, Approve-Plan / Pause / Resume / Retry buttons.
- **`Memory` (`MemoryView`)**: Sub-tabs — **`Memories`**, **`People & Privacy`**, **`Timeline`**, **`Patterns`**, **`Backup & Sync`** (Google Drive), **`Emotional Insights`** (EI patterns, triggers, feedback corrections), **`Playbooks`** (existing Agent S playbooks).
- **`Notes` (`HoliNotesPanel`)**: Overlay-triggered Samsung Notes-style notepad drawer/panel with nested folder tree, Trash, rich editor, drawing pad, checklists, voice memos, attachments, lock, and Drive sync status pill.
- **`Assistant` (`AssistantView`, new compact tab or hub)**: **`Daily Plan`**, **`Tasks & Goals`**, **`Reminders`**, **`Calendar & Meetings`**, **`Follow-ups`**, **`Research & PKM`**, **`Email Drafts`**, **`File Organizer`** (dry-run preview + Undo).
- **`Flows` (`WorkflowsView`)**: Add **`Skills & Reliability`** + **`Learned Rules (Versioned)`** approval/rollback section alongside existing compiled workflows & receipts.
- **`Settings` (`SettingsView`)**: Reorganized into **8 searchable, collapsible Liquid Glass categories** (clear section cards, On/Off toggle switches, brief 1-line helper descriptions, per-category search filter, and sticky Save bar) so nothing feels crowded or confusing.

### 6.28 Newly Approved 20 Power Features & Organized UI Architecture (`backend/holi/core/power_suite.py` + `desktop/src/views/PowerHubView.tsx`)
All 20 newly requested features are organized cleanly under a single **Power Hub (`Tools & Hub`)** with clean tabs (never cluttering the main header or Settings scroll) and simple On/Off toggles in Settings:
1. **Encrypted Local Vault (`vault_store`)**: AES-256-GCM passphrase-protected store (PBKDF2-HMAC-SHA256) for sensitive IDs/notes; strictly excluded from LLM prompts and plaintext exports.
2. **Quick Spotlight Command Bar (`Alt+Space`)**: instant modal/bar searching apps, notes, memories, commands, tabs, macros, and settings.
3. **Local Wi-Fi Mobile Companion (`QR Connect`)**: opt-in LAN-only token-authenticated mobile web control page (send notes, view reminders, trigger safe actions — disabled by default).
4. **Offline PDF / Document Q&A (`doc_qa`)**: drag/upload `.txt`/`.md`/`.pdf`/`.docx` (stdlib/optional `pypdf` fallback) → local chunking + BM25 page-cited answers with zero quota burn.
5. **Smart Audio Ducking**: configurable ducking level (`%`) when Holi speaks (Windows Core Audio / pycaw helper hook with graceful dry-run status).
6. **Smart Window Workspace Profiles**: named layouts (*Coding*, *Study*, *Focus*) launching/arranging Windows apps & bounds via `pc_actions`.
7. **Voice Macros / Chained Routines**: single trigger phrase runs ordered safe actions/UI commands with verification & dry-run preview.
8. **Downloads Folder Watchdog & Safety Check**: scans user-selected Downloads folder, computes SHA-256, flags risky executables/archives, and suggests folder organization.
9. **Read-Aloud Reader (`0.75x–2.0x`)**: speed-controlled speech playback panel for notes, articles, or pasted text using Web Speech / Windows SAPI fallback.
10. **End-of-Day Recap & Tomorrow Plan**: aggregates completed tasks, notes created, reminders, pending items, and top-3 priorities for tomorrow.
11. **Battery, Thermal & Disk Cleanup Monitor (Non-Gaming)**: inspects system memory/CPU/disk/battery (via `psutil`), lists large temp/duplicate files (dry-run preview first, explicit confirm to clean).
12. **Web Page Change & Price Tracker**: tracks user-added public `http(s)` URLs (SSRF-protected!) with content hash/price regex diff and alert history.
13. **Code & Terminal Error Watcher (Opt-in)**: analyzes pasted/watched error logs from VS Code/PowerShell and suggests concrete root-cause fixes.
14. **Habit, Hydration & 20-20-20 Eye-Care Coach**: tracks daily habits, streaks, water/eye-break timers with gentle optional reminders.
15. **Expense & Bill Receipt Tracker**: parses bill text/OCR into structured local ledger (`date`, `vendor`, `amount`, `category`) with monthly summary & CSV export.
16. **Presentation & Teleprompter Mode**: clean translucent floating teleprompter window/modal with WPM speed, font size, mirror toggle, and pause/resume.
17. **Bilingual Vocabulary & Pronunciation Coach**: Hindi/English word deck, example sentences, mastery tracking, and quick practice drills.
18. **Passphrase-Encrypted Drive Backup**: optional AES-256-GCM encrypted backup bundle (`.holibak`) before writing to Google Drive folder (with SHA-256 check).
19. **Custom Voice Aliases & Shortcut Cheatsheet**: map short custom phrases (*"raashan"* → open Shopping List note) + printable/searchable sheet of all hotkeys, gestures, and sound triggers.
20. **Central Undo Time-Machine Panel**: unified chronological log of reversible changes across Notes, Settings, Rules, Vault metadata, File Organizer, and Macros with 1-click rollback.

---

## 7. Verification Plan
1. **Backend tests (`pytest`)**: existing `backend/tests/test_holi.py` plus new tests for:
   - `voice/security.py`: `SpeakerGenderEstimator` (120 Hz male / 220 Hz female / 165 Hz unknown / smoothing / switch), `VoiceProsodyAnalyzer` (energy/variance/rate/unsupported short clip), upgraded `OwnerSpeakerVerifier` **Owner vs Guest** switching + smoothing, and **`AcousticTriggerDetector`** (synthetic short 3.5 kHz snap impulse, broader 1.5 kHz clap burst, double-clap pairing, low-freq desk bump rejection, sustained speech rejection, echo-guard suppression, cooldown)
   - `live/session.py`: `build_live_interaction_payload` includes unified persona block, **`[USER CUSTOM INSTRUCTIONS]`**, `[ACTIVE SPEAKER]` identity cue + **guest privacy exclusion**, second-person speaker gender rule, grounded verified LTM block, EI adaptive empathy + anti-cliché rule, anti-hallucination rule, **full-app tool-first rule**, and honest action-status rule
   - `core/long_term_memory.py`: all 15 capabilities (persistence, episodic/semantic/preference, cross-session retrieval, privacy exclusion, priority ranking, dedupe merge, conflict/`superseded`, source/confidence gates, revision history, `forget` tombstone, hard delete, recurring topics, cross-session links)
   - `core/notes_store.py`: unlimited nested folders/sub-folders CRUD, move note, checklists/templates/tags, locked-note prompt exclusion, Trash 30-day restore, FTS5 search (Hindi + English), attachment save/delete, Markdown/TXT export, and Drive backup sync inclusion
   - `core/drive_sync.py`: safe SQLite `.backup()`, API keys excluded, `never_share` toggle, `custom_instructions` & rich notes/attachments safely backed up, SHA-256 verification, corrupt-backup rejection, rolling 10 snapshots, pre-restore snapshot, `merge` vs `replace`
   - `core/emotional_intelligence.py` + `sentiment.py`: 10-state probabilistic taxonomy, sarcasm contrast detection, `listen | solve | balanced` mode, recurring trigger correlation, anti-cliché filter, no-certainty guarantee, no-key fallback
   - `agents/` (`planner.py`, `orchestrator.py`, `evaluator.py`, `subagents.py`): branching DAG decomposition, priority ordering, approval gate, self-eval verification (`completed_verified` vs `attempted`/`failed`), alternate-approach replanning with `max_replans` cap, SQLite `run_checkpoints` idempotent resume after simulated interruption, bounded concurrency + GUI cursor lock
   - `core/context_awareness.py`: time/date, sensitive-window redaction (`incognito`/`password`/`banking`), location strictly OFF by default, registered-project scoping, routines CRUD + approval gate, local calendar + `.ics` parser, token budget cap
   - `core/conversation_state.py`: active-subject referent tracking, anti-repetition phrase detection, interruption truncation marker, mode transitions (`listen | discuss | explain | act`)
   - `core/personality.py`: cross-model `build_unified_persona_block()` (injecting `custom_instructions` cleanly into all adapters), boundaries enforcement, user-approved-only proposal queue (no silent mutation)
   - `core/assistant.py`: tasks/projects/goals/daily-plan CRUD, reminders trigger & snooze, draft-only email guard, file-organizer dry-run + system-path rejection + SHA-256 undo, meeting prep brief + follow-ups, PKM sync
   - `core/learning_engine.py`: recurring workflow candidate discovery, correction signals, solution/mistake fingerprinting, reliability scoring & `needs_review` flag, versioned rule approve/disable/rollback, and proof that zero source files are modified
   - `grounding/capture.py`: DPI-scaled region/window crop accuracy, filename sanitization, synthetic fallback capture in headless test env, and `fullscreen`/`active_window`/`window`/`interface` routing
   - `discovery.py`, `storage.py` (pinned notes + checkpoints + `known_speakers` + `user_instructions`), `pc_actions.py` (unified `control_app_ui`, `update_app_setting` secret blocklist, `customize_companion`, plus Hindi/Hinglish/English voice commands ensuring `"open youtube"` still opens Windows browser)
   - FastAPI routes across `/api/notepad/*`, `/api/capture/*`, `/api/discovery/*`, `/api/notes`, `/api/vision/identify`, `/api/sentiment/analyze`, `/api/voice/*`, `/api/settings/custom-instructions`, `/api/ltm/*`, `/api/ltm/sync/*`, `/api/ei/*`, `/api/context/*`, `/api/personality/*`, `/api/assistant/*`, `/api/learning/*`, `/api/runs/interrupted`
2. **Frontend checks**: `npx tsc --noEmit` and `npm run build` (Vite + `build:vrm`) inside `desktop/`, plus unit checks for `pickDefaultCameraDevice` (HP Wide Vision beating OBS/Virtual/IR/Phone Link), `gestureEngine.ts` (hold duration, cooldown, wave/swipe motion & action dispatch), and `voiceCommands.ts` Hindi/Hinglish/English intents.
3. **Static Electron & Asset checks**:
   - Confirm `holi-icon.ico` contains multi-size entries (`16`–`256`), `holi-logo.png`, `holi-companion-clean.png`, `holi-jhumka-left.png`, `holi-jhumka-right.png` are present and valid.
   - Confirm `overlay.html` guards `window.holiOverlay` and does not overwrite Electron's `contextBridge` object.
   - Confirm `main.cjs` hides `mainWindow` on close (keeping `overlayWindow` alive) and only exits cleanly via Tray `Quit Holi` / `isQuitting`.
   - Confirm `desktop/electron-builder.yml` points to valid icon and asset paths.
   - Confirm no raw `fetch("/api/...")` remains in ported components.
4. **Windows x64 `.exe` packaging**: runs on Windows via `.github/workflows/build-windows-x64.yml` (or locally via `.\Build-Windows-x64.ps1`).

---

## 8. Phased Implementation Plan (starts ONLY after "Let's start build")
- **Phase A — Core Backend Intelligence & Persistence:** `long_term_memory.py`, `notes_store.py`, `drive_sync.py` (incl. notes & attachments), `emotional_intelligence.py`, `sentiment.py`, `context_awareness.py`, `conversation_state.py`, `personality.py` (+ `custom_instructions`), `assistant.py`, `learning_engine.py`, `voice/security.py` (gender + prosody + Owner vs Guest identity + Snap/Clap acoustic detector), `grounding/capture.py`, `discovery.py`, `storage.py`, `pc_actions.py`, `agents/` (`planner.py`, `evaluator.py`, `subagents.py`, `orchestrator.py`), `live/session.py`, `api/main.py` + full `pytest` suite.
- **Phase B — Logo, Overlay, System Tray & Electron Native Integration:** Pillow-generated `holi-logo.png` & multi-size `holi-icon.ico`, `electron-builder.yml`, 3 new companion PNGs, upgraded 3,564-line `overlay.html` (Electron-safe guard + Auto Gaze button + Notes button), `overlay-preload.cjs`, `preload.cjs`, `main.cjs` (all IPC channels, global cursor watcher + `auto` switch, local media auto-grant, **`keep_overlay_alive_on_close` hide-to-background + `Tray` menu**, `backgroundThrottling: false`, `holi:pick-backup-dir`, `holi:open-external`, reminder toast notifications).
- **Phase C — Frontend Studio, Reorganized Settings, Intelligence/Assistant/Notes UI & Verification:** Port 4 React components + 3 utils (React 18 / Tailwind 3 / `api.ts`) + `@mediapipe/tasks-vision` offline gesture model, add `HoliNotesPanel` (Samsung Notes-style) & `AssistantView`, **redesign `SettingsView` into 7 searchable Liquid Glass categories**, upgrade `PrismHomeView`, `StudioView`, `MemoryView`, `WorkflowsView`, `App.tsx`, version bump to `4.13.0`, run `tsc --noEmit`, `npm run build`, static checks, and `pytest`.

### Left to the Builder
- Exact visual layout/polish of the drawers/sub-tabs (matching existing `liquid-glass` styling), Tailwind 3 utility equivalents, and any `lucide-react` `0.468.0` icon substitutions.
- Exact tuning constants (`autoGazeIdleMs=2500`, temp camera release `8000`, gesture hold `650ms` / cooldown `2000ms` / confidence `0.75`, sound trigger cooldown `1200ms` / pairing window `180–650ms`, Drive sync debounce `60s`, snapshot retention `10`, `max_concurrent_subagents=3`, `max_replans=2`, LTM/EI/learning weights & pitch/speaker-similarity thresholds — verified by unit tests).
- Exact Gemini model fallback ordering for `vision/identify`, `sentiment.py`, research synthesis, and optional discovery ranking (`google-genai>=3.11.0`).
- Exact git feature branch name against `holi-v4.0.0` (do not push directly to `holi-v4.0.0` without asking).


