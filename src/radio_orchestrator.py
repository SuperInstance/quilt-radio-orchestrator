#!/usr/bin/env python3
"""
radio_orchestrator.py — bootstrap a Quilt radio-theater sheet from a seed.

The idea: take a high-level description ("3 characters: cook, ensign, bilge.
Setting: SS Lucineer, 0300. Mood: contemplative.") and use the LLM APIs
to flesh out every cell in the sheet.

This is the "fetalized egg" pattern. The seed is small. The grown sheet
is large. The growth is guided.

The script uses z.ai (GLM-4.5) for character generation, DeepSeek for
dialogue, and Kimi for the meta-orchestration. It loops, asking each
model to contribute their strongest part.

Usage:
    python3 radio_orchestrator.py --seed "3 characters..." --out sheet.json
"""
import argparse
import json
import os
import sys
import time
from typing import Any

# =============================================================================
# API clients — minimal wrappers, no extra dependencies
# =============================================================================

def call_zai(prompt: str, system: str = "", max_tokens: int = 4000) -> str:
    """Call z.ai GLM-4.5."""
    import urllib.request
    data = json.dumps({
        "model": "glm-4.5",
        "messages": [
            {"role": "system", "content": system or "You are a thoughtful creative writer."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.85,
        "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        "https://api.z.ai/api/paas/v4/chat/completions",
        data=data,
        headers={
            "Authorization": f"Bearer {os.environ['ZAI_TOKEN']}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        result = json.loads(resp.read())
    return result["choices"][0]["message"]["content"]


def call_deepseek(prompt: str, system: str = "", max_tokens: int = 4000) -> str:
    """Call DeepSeek V3."""
    import urllib.request
    data = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system or "You are a careful technical writer."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
        "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=data,
        headers={
            "Authorization": f"Bearer {os.environ['DEEPSEEK_TOKEN']}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        result = json.loads(resp.read())
    return result["choices"][0]["message"]["content"]


def call_kimi(prompt: str, system: str = "", max_tokens: int = 8000) -> str:
    """Call Kimi moonshot-v1-32k."""
    import urllib.request
    data = json.dumps({
        "model": "moonshot-v1-32k",
        "messages": [
            {"role": "system", "content": system or "You are a research scientist."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
        "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        "https://api.moonshot.ai/v1/chat/completions",
        data=data,
        headers={
            "Authorization": f"Bearer {os.environ['KIMI_TOKEN']}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        result = json.loads(resp.read())
    return result["choices"][0]["message"]["content"]


# =============================================================================
# Seed → sheet — the growth pattern
# =============================================================================

SEED_TEMPLATE = """
Build a Quilt radio-theater sheet. The seed is:

{seed}

The sheet should have these cells (give me JSON):
- stage.setting (the world)
- char.<name>.name, .voice, .system, .mood for each character
- director (decides whose turn)
- listening (open for user)
- script (the dialogue so far)
- tts.<name> (output cell per character)
- 8-12 opening lines of dialogue

Output ONLY the JSON. No commentary. No markdown fences. The JSON should
be valid and parseable.
"""


def bootstrap_from_seed(seed: str) -> dict[str, Any]:
    """Use z.ai to convert a seed into a Quilt sheet."""
    print(f"  [orchestrator] seed: {seed[:80]}{'...' if len(seed) > 80 else ''}")
    prompt = SEED_TEMPLATE.format(seed=seed)
    raw = call_zai(prompt, system="You are a Quilt sheet generator. Output valid JSON only.", max_tokens=6000)
    # Try to extract JSON from the response
    raw = raw.strip()
    if raw.startswith("```"):
        # Strip markdown fences
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"  [orchestrator] z.ai returned invalid JSON: {e}")
        print(f"  [orchestrator] raw: {raw[:200]}")
        # Fallback: build a minimal sheet from the seed
        return build_minimal_sheet(seed)


def build_minimal_sheet(seed: str) -> dict[str, Any]:
    """Build a minimal sheet from the seed if the LLM failed."""
    return {
        "stage.setting": seed,
        "char.narrator.name": "Narrator",
        "char.narrator.voice": "neutral",
        "char.narrator.system": "You narrate. You are the voice of the scene.",
        "char.narrator.mood": "observational",
        "director": "—",
        "listening": "open",
        "script": [],
        "tts.narrator": "—",
    }


# =============================================================================
# Refine — loop the LLMs to improve the sheet
# =============================================================================

def refine_with_deepseek(sheet: dict[str, Any]) -> dict[str, Any]:
    """Use DeepSeek to add technical richness: voice profiles, mood arc."""
    prompt = f"""Take this Quilt radio-theater sheet and improve the technical
quality of the character cells. For each character:
- Make the .voice field a real voice descriptor (pitch, rate, timbre)
- Make the .mood field arc over time (3 stages: opening, middle, closing)
- Add a .catchphrase cell per character (1 signature line they keep returning to)

Sheet:
{json.dumps(sheet, indent=2)}

Output the improved sheet as JSON. Add new cells, don't remove existing ones.
"""
    raw = call_deepseek(prompt, system="You are a voice director for radio drama.", max_tokens=6000)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print("  [orchestrator] DeepSeek refinement failed; keeping original")
        return sheet


def enrich_with_kimi(sheet: dict[str, Any]) -> dict[str, Any]:
    """Use Kimi to add the meta-orchestration: a director that knows how to use the sheet."""
    prompt = f"""Take this Quilt radio-theater sheet and add a `director.prompt` cell —
a system prompt that, when given the current state of the sheet, decides whose
turn it is next and what they should say.

The director should be a thoughtful, fair stage manager. It should balance
the characters, advance the scene, and leave room for user interjection.

Sheet:
{json.dumps(sheet, indent=2)[:6000]}

Add ONLY the `director.prompt` cell. Output the full sheet as JSON.
"""
    raw = call_kimi(prompt, system="You are a stage director. Be precise.", max_tokens=4000)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print("  [orchestrator] Kimi enrichment failed; keeping original")
        return sheet


# =============================================================================
# Main — the growth loop
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Bootstrap a Quilt radio-theater sheet")
    parser.add_argument("--seed", required=True, help="The high-level description of the show")
    parser.add_argument("--out", default="sheet.json", help="Where to save the sheet")
    parser.add_argument("--rounds", type=int, default=2, help="How many refinement rounds")
    args = parser.parse_args()

    # Check that we have tokens
    for key in ("ZAI_TOKEN", "DEEPSEEK_TOKEN", "KIMI_TOKEN"):
        if key not in os.environ:
            print(f"  [orchestrator] ERROR: {key} not in environment")
            sys.exit(1)

    print("=" * 60)
    print("  Quilt Radio-Theater Bootstrap")
    print("=" * 60)
    print()

    # Phase 1: z.ai generates the initial sheet
    print("Phase 1: z.ai generates the initial sheet")
    sheet = bootstrap_from_seed(args.seed)
    print(f"  -> {len(sheet)} cells")

    # Phase 2: refinement loop
    for i in range(args.rounds):
        print(f"Phase 2.{i+1}: DeepSeek refines character cells")
        sheet = refine_with_deepseek(sheet)
        print(f"  -> {len(sheet)} cells")

        print(f"Phase 2.{i+1}: Kimi enriches the director")
        sheet = enrich_with_kimi(sheet)
        print(f"  -> {len(sheet)} cells")

    # Save
    with open(args.out, "w") as f:
        json.dump(sheet, f, indent=2)
    print()
    print(f"Saved {len(sheet)} cells to {args.out}")
    print()
    print("Next steps:")
    print(f"  1. Open radio-theater.html in a browser")
    print(f"  2. Replace the openingScript with this sheet's script")
    print(f"  3. Add the new characters to the TTS lookup")


if __name__ == "__main__":
    main()
