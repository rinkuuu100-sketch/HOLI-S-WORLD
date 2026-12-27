# Holi (होली) — Unified Windows 64-bit Computer-Use Agent OS

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-0078D6?logo=windows&logoColor=white)](#)
[![License](https://img.shields.io/badge/License-Apache--2.0-success)](LICENSE)
[![Architecture](https://img.shields.io/badge/Architecture-14--Source%20Synthesis-FF6B35)](docs/ARCHITECTURE.md)

**Holi (होली)** एक यूनिफाइड, स्मूथ और लोकल-फर्स्ट **Windows 10/11 (64-bit / x64)** डेस्कटॉप और फुल कंप्यूटर-कंट्रोल एजेंट ("Computer Use Agent OS") है। यह दुनिया के 14 सर्वश्रेष्ठ ओपन-सोर्स computer-use, browser-use, screen-grounding, workflow-replay और desktop-control प्रोजेक्ट्स के **सबसे बेहतरीन आर्किटेक्चरल पैटर्न्स** को एक ही क्लीन सॉफ्टवेयर में जोड़ता है।

> **English Summary:** Holi unifies the strongest patterns from 14 leading open-source computer-use frameworks into one smooth, safety-first **Windows 10/11 x64** desktop application featuring hierarchical DAG planning, Mixture-of-Grounding (UIA + Set-of-Mark + OCR + Browser DOM), Fast/Slow local-edge routing, deterministic zero-LLM workflow replay with SHA-256 receipts, PowerShell/Python execution, MCP tool exposure, and an optional `nut.js` TypeScript bridge.

---

## सभी 14 सोर्सेज का बेस्ट-ऑफ-ऑल कॉम्बिनेशन (Feature Synthesis)

| Source | Holi (होली) में क्या बेस्ट लिया गया |
| :--- | :--- |
| **ByteDance UI-TARS-desktop** | मॉडर्न डेस्कटॉप एजेंट स्टूडियो UI, लाइव स्क्रीनशॉट + एक्शन टाइमलाइन, `Thought → Action` रीजनिंग लूप |
| **Open Interpreter** | नेचुरल लैंग्वेज से **PowerShell / CMD / Python** एग्जीक्यूशन, लाइव स्ट्रीमिंग आउटपुट और रिस्क-बेस्ड सेफ्टी अप्रूवल |
| **Agent S (S2/S3)** | **Manager / Worker / Mixture-of-Grounding (MoG)** प्लानर, प्रोएक्टिव री-प्लानिंग, और **Experience Knowledge Base** |
| **Self-Operating Computer** | क्लीन प्योर-विज़न फॉलबैक लूप (`screenshot → VLM → mouse/keyboard`), नॉर्मलाइज़्ड कोऑर्डिनेट्स (`0–1000`), मल्टी-प्रोवाइडर एडाप्टर |
| **Microsoft UFO (UFO³)** | Windows **UI Automation (UIA)** कंट्रोल-ट्री इंस्पेक्शन, विंडो-स्विचिंग, **DAG टास्क ऑर्केस्ट्रेटर** और MCP इंटीग्रेशन |
| **OpenCUA** | **Trajectory Logger** और **AgentNetBench-स्टाइल Offline Evaluator** (सक्सेस रेट, लेटेंसी, टोकन सेविंग मेट्रिक्स) |
| **OpenGCUA** | यूनिफाइड 5-लेयर जनरलिस्ट एक्शन स्पेस (`GUI` + `Code` + `Browser` + `MCP` + `Remote/Cross-device`) |
| **OpenAdapt** | **Record → Compile → Verify → Replay** इंजन: 0-LLM रीप्ले, प्री-क्लिक एंकर चेक, पोस्ट-राइट रीडबैक और **SHA-256 Receipts** |
| **E2B Open Computer Use** | **Execution Backend / Sandbox स्विचर**: `Live Windows Desktop`, `Safe Dry-Run Sandbox`, और `Remote E2B/HTTP Sandbox` |
| **Mano-P** | **Fast/Slow Dual-System Router**: आसान/दोहराए जाने वाले स्टेप्स लोकल एज मॉडल (Ollama/ONNX/vLLM) पर, कठिन स्टेप्स क्लाउड VLM पर |
| **browser-use** | **DOM-Indexed Browser Agent** (Playwright): न्यूमेरिक इंडेक्स के साथ तेज़ और सटीक वेब नेविगेशन/टाइपिंग |
| **Skyvern** *(Clean-Room Concept Only)* | रेज़िलिएंट मल्टी-स्ट्रैटेजी वेब ऑटोमेशन (सिमेंटिक + विज़ुअल फॉलबैक, स्ट्रक्चर्ड JSON एक्सट्रैक्शन, सेल्फ-हीलिंग रीट्राई) — *कोई AGPL कोड कॉपी नहीं किया गया* |
| **Microsoft OmniParser (V2)** | **Set-of-Mark (SoM)** स्क्रीन ग्राउंडिंग पाइपलाइन (वैकल्पिक OmniParser V2 ONNX/weights प्लगइन + बिल्ट-इन UIA/Contour SoM इंजन) |
| **nut.js** | स्मूथ ईज़्ड माउस मूवमेंट, DPI-अवेयर कोऑर्डिनेट स्केलिंग, Win32 `SendInput` ड्राइवर + वैकल्पिक **Node/TypeScript `nut.js` Bridge** |

---

## सिस्टम आवश्यकताएँ (Windows 10/11 64-bit)

- **OS:** Windows 10 (64-bit, 21H2+) या Windows 11 (64-bit / `x64`)
- **Python:** Python 3.11+ (**64-bit / amd64**)
- **Node.js:** Node.js 20 LTS+ (**64-bit / x64**) — डेस्कटॉप UI और बिल्ड के लिए
- **RAM:** 8 GB न्यूनतम (लोकल Ollama/OmniParser मॉडल्स के लिए 16 GB+ अनुशंसित)
- **GPU (वैकल्पिक):** NVIDIA CUDA x64 (यदि आप लोकल VLM या OmniParser V2 वेट्स चलाना चाहते हैं)

---

## तेज़ शुरुआत (Windows PowerShell)

```powershell
# 1. सेटअप चलाएँ (virtual env, Python deps, React UI build, और Playwright चेक)
powershell -ExecutionPolicy Bypass -File .\Holi-Setup.ps1

# 2. होली (Holi) लॉन्च करें (Double-click Start-Holi.bat या PowerShell से चलाएँ)
.\Start-Holi.ps1
```

> बिना किसी API key के भी आप तुरंत **Offline Demo / Safe Sandbox** मोड में होली का पूरा UI, DAG प्लानर, Set-of-Mark पार्सर, Workflow रिकॉर्ड/रीप्ले और Evaluation बेंचमार्क टेस्ट कर सकते हैं!

---

## Windows 64-bit `.exe` इंस्टॉलर और पोर्टेबल बिल्ड

```powershell
powershell -ExecutionPolicy Bypass -File .\Build-Windows-x64.ps1
```

बिल्ड पूरा होने के बाद आपको `desktop\release\` फ़ोल्डर में ये Windows x64 फाइल्स मिलेंगी:
- `Holi-Setup-1.0.0-x64.exe` (NSIS Windows 64-bit Installer)
- `Holi-Portable-1.0.0-x64.exe` (Portable standalone executable)

---

## सुरक्षा (Safety-First Design)

- **Global Emergency Stop:** टॉप बार में हमेशा उपलब्ध `STOP` बटन और कीबोर्ड शॉर्टकट `Ctrl+Shift+Esc` / `Alt+Shift+Q`
- **Risk Classification:** हर एक्शन को `LOW`, `MEDIUM`, `HIGH`, या `CRITICAL` के रूप में वर्गीकृत किया जाता है
- **Human-in-the-Loop Approval:** खतरनाक PowerShell/CMD कमांड्स, डिलीशन, या महत्वपूर्ण राइट एक्शन से पहले यूज़र की अनुमति
- **Safe Sandbox Mode:** डिफ़ॉल्ट रूप से बिना रिस्क के ड्राई-रन करने के लिए `dry_run_sandbox` मोड
- **Action Receipts:** हर कम्पाइल्ड वर्कफ़्लो राइट पर क्रिप्टोग्राफ़िक `SHA-256` रसीद

---

## लाइसेंस और एट्रिब्यूशन (Licenses)

Holi को **Apache-2.0** लाइसेंस के तहत बनाया गया है। Skyvern (AGPL-3.0) से केवल **clean-room architectural concepts** (रेज़िलिएंट मल्टी-स्ट्रैटेजी वेब ऑटोमेशन और स्ट्रक्चर्ड एक्सट्रैक्शन) लिए गए हैं — कोई भी AGPL कोड कॉपी नहीं किया गया है। पूरी सूची [docs/LICENSES_AND_ATTRIBUTIONS.md](docs/LICENSES_AND_ATTRIBUTIONS.md) में देखें।
