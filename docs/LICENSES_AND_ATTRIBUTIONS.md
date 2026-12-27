# Licenses & Attributions

**Holi (होली)** is distributed under the **Apache License 2.0**.

Holi is a **clean-room architectural synthesis** that combines best-in-class design patterns from the following 14 open-source projects without embedding incompatible copyleft source code:

| # | Project | Repository | Upstream License | Integration Method in Holi |
| :- | :--- | :--- | :--- | :--- |
| 1 | ByteDance UI-TARS-desktop *(archived)* | https://github.com/bytedance/UI-TARS-desktop | Apache-2.0 | Architectural pattern: Desktop Studio UI, local/remote operator interface, Thought→Action loop |
| 2 | Open Interpreter | https://github.com/openinterpreter/openinterpreter | Apache-2.0 | Architectural pattern: Natural-language code execution (PowerShell/CMD/Python) with safety tiers |
| 3 | Agent S (S2/S3) | https://github.com/simular-ai/Agent-S | Apache-2.0 | Architectural pattern: Manager/Worker hierarchy, Mixture-of-Grounding, Experience Memory |
| 4 | Self-Operating Computer | https://github.com/OthersideAI/self-operating-computer | MIT | Architectural pattern: Pure-vision fallback loop & normalized coordinate action schema |
| 5 | Microsoft UFO (UFO³) | https://github.com/microsoft/UFO | MIT | Architectural pattern: Windows UIA dual-agent inspection, DAG orchestration, MCP augmentation |
| 6 | OpenCUA | https://github.com/xlang-ai/OpenCUA | MIT | Architectural pattern: Trajectory logging schema & AgentNetBench-style offline evaluator |
| 7 | OpenGCUA | https://github.com/Tongyi-MAI/OpenGCUA | Apache-2.0 | Architectural pattern: 5-layer generalist action space (GUI + Code + Browser + MCP + Remote) |
| 8 | OpenAdapt | https://github.com/OpenAdaptAI/OpenAdapt | MIT | Architectural pattern: Record→Compile→Verify→Replay workflows, anchor checks, write receipts |
| 9 | E2B Open Computer Use | https://github.com/e2b-dev/open-computer-use | Apache-2.0 | Architectural pattern: Live / Sandbox / Remote E2B execution backend abstraction |
| 10 | Mano-P | https://github.com/Mininglamp-AI/Mano-P | Apache-2.0 | Architectural pattern: Fast/Slow dual-system edge-first routing (local VLA + cloud VLM) |
| 11 | browser-use | https://github.com/browser-use/browser-use | MIT | Architectural pattern: DOM-indexed browser automation via Playwright |
| 12 | **Skyvern** | https://github.com/Skyvern-AI/skyvern | **AGPL-3.0** | **Clean-room concept ONLY** — resilient multi-strategy selectors, retries, structured extraction. **NO AGPL-3.0 code is copied, linked, or redistributed.** |
| 13 | Microsoft OmniParser (V2) | https://github.com/microsoft/OmniParser | CC-BY-4.0 (code/models) | Optional external plugin adapter for OmniParser V2 + built-in independent SoM annotator |
| 14 | nut.js | https://github.com/nut-tree/nut.js | Apache-2.0 / MIT | Architectural pattern: Programmatic smoothed desktop control + optional TypeScript bridge (`bridges/nut-bridge`) |

## License Compliance Notes

- **Skyvern (AGPL-3.0):** Intentionally excluded from code copying or runtime dependency bundling so Holi remains strictly **Apache-2.0**. If you choose to connect an external self-hosted Skyvern service over HTTP, that service runs independently under its own license.
- **OmniParser V2 (CC-BY-4.0):** Optional model weights are not bundled inside Holi. Users who download and point Holi at official OmniParser V2 weights must comply with Microsoft's CC-BY-4.0 attribution terms.
- **Windows x64 Dependencies:** All Python and Node.js dependencies are selected for Windows 10/11 64-bit (`win_amd64` / `win32-x64`) compatibility.
