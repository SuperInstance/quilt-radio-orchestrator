# 🎭 quilt-radio-orchestrator

> **The fetalized-egg pattern.** Take a high-level seed ("3 characters, setting, mood"). Bootstrap a Quilt radio-theater sheet from it. Each LLM contributes their strongest part. The seed is small. The grown sheet is large. The growth is guided.

<p align="center">
  <img src="assets/splash.png" alt="quilt-radio-orchestrator: bootstrap a Quilt radio-theater from a seed" width="800">
</p>

<p align="center">
  <a href="#why-this-exists">Why</a> •
  <a href="#the-philosophy">Philosophy</a> •
  <a href="#how-it-works">How it works</a> •
  <a href="#usage">Usage</a> •
  <a href="#how-it-fits-in-the-ecosystem">Ecosystem</a>
</p>

[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](./LICENSE)
[![python](https://img.shields.io/badge/python-%3E%3D3.9-blue.svg)](./src/radio_orchestrator.py)
[![models](https://img.shields.io/badge/models-3%20LLM%20APIs-purple.svg)](#how-it-works)
[![deps](https://img.shields.io/badge/deps-zero%20%28urllib%20only%29-brightgreen.svg)](./src/radio_orchestrator.py)

---

## ✦ Why this exists

A Quilt radio-theater is a performance whose **state is a Quilt sheet**. Characters are cells. The setting is a cell. The director is a cell. TTS output is a cell. User input is a cell.

But writing a sheet from scratch is tedious. The orchestrator takes a small seed and grows the sheet using the LLM APIs.

The metaphor: a mother knows what her unborn child needs by the step-back feel, not the individual elements. She doesn't write a requirements doc. She doesn't run a standup. She guides by feel. The orchestrator does the same: each LLM call is one growth step.

## ✦ The philosophy

**Three LLM models, three different strengths:**

| Model | Strength | Used for |
|---|---|---|
| **z.ai GLM-4.5** | Narrative, character voice | Phase 1: generate the initial sheet from the seed |
| **DeepSeek V3** | Technical, voice descriptors | Phase 2: refine character cells with voice profiles, mood arcs, catchphrases |
| **Kimi moonshot** | Research, system prompts | Phase 3: enrich the director with a system prompt for stage management |

Each model contributes what they're best at. The result is a sheet that is more complete than any single model would produce.

## ✦ How it works

```
SEED: "3 characters: cook, ensign, bilge pump. Setting: SS Lucineer, 0300. Mood: contemplative."
                                      │
                                      ▼
        ┌──────────────────────────────────────────┐
        │ Phase 1: z.ai GLM-4.5                    │
        │ Seed → Initial Quilt sheet               │
        │ (cells: setting, characters, script)     │
        └────────────────────┬─────────────────────┘
                             │
                             ▼
        ┌──────────────────────────────────────────┐
        │ Phase 2: DeepSeek V3                     │
        │ Refine character cells                   │
        │ (voice profiles, mood arcs, catchphrases)│
        └────────────────────┬─────────────────────┘
                             │
                             ▼
        ┌──────────────────────────────────────────┐
        │ Phase 3: Kimi                            │
        │ Enrich the director                      │
        │ (system prompt for stage management)     │
        └────────────────────┬─────────────────────┘
                             │
                             ▼
        ┌──────────────────────────────────────────┐
        │ OUTPUT: sheet.json                       │
        │ Ready to load into radio-theater.html    │
        └──────────────────────────────────────────┘
```

## ✦ Usage

**Set your API tokens:**

```bash
export ZAI_TOKEN=...
export DEEPSEEK_TOKEN=...
export KIMI_TOKEN=...
```

**Run the orchestrator:**

```bash
python3 src/radio_orchestrator.py --seed "3 characters: the Cook, the Ensign, the Bilge Pump. Setting: SS Lucineer, 0300. Mood: contemplative." --out my-sheet.json
```

**Load the sheet into the radio-theater** (`radio-theater.html` is not in this repo):

```javascript
// In radio-theater.html, replace the openingScript with:
const sheet = await fetch('my-sheet.json').then(r => r.json());
// Re-render the cells
```

**Or use the QZT runtime:**

```bash
python3 src/qzt_runtime.py my-sheet.json --opener web --save out.html
```

The orchestrator needs all three tokens and Python 3.9 or newer. The runtime test needs none:

```bash
python3 -m unittest discover -s tests
```

## ✦ How it fits in the ecosystem

The orchestrator is one piece of a larger story:

- **quilt-radio-theater.html** — a demo of a Quilt sheet as a performance (not in this repo, and no public link yet)
- **qzt_runtime.py** — load and execute .qzt files
- **quilt-pydantic-ai** — the Python type-safe implementation
- **quilt-tutor** — the 1970s foundational polyformalism port
- **quilt-swift** — where `@Published` is exactly a Quilt cell

Plus the universal-cell essay and the QZT format spec.

## ✦ Why you should care

If you want to grow a Quilt sheet from a seed without writing the cells by hand. If you want to use the LLM APIs as collaborative tools, not just one-shot generators. If you want to feel the step-back-feel of guiding a growth process, not commanding it.

This is for you.

## ✦ License

Apache 2.0. See [LICENSE](./LICENSE).

---

**The seed is small. The grown sheet is large. The growth is guided.**
