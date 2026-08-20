#!/usr/bin/env python3
"""
daw_orchestrator.py — DAW-style multi-track orchestrator for Quilt radio-theater.

A higher-level version of radio_orchestrator.py that treats the show
as a multi-track timeline:
- Each character is a track
- Time is the x-axis
- Events are notes on the track
- The transport (play/pause/stop/loop) drives the timeline
- A mixer controls per-track volume
- An arrangement view shows the whole performance

This is the "side view" of the cell graph (see the three-views essay).
The same cell graph can also be opened as a "top view" (spreadsheet)
or "front view" (dashboard).

The orchestration uses the LLM APIs to:
- Generate the initial track layout from a seed
- Fill in events for each track
- Add transitions and overlaps between tracks

Usage:
    python3 daw_orchestrator.py --seed "3 characters..." --out show.json
"""
import argparse
import json
import os
import sys
from typing import Any


# =============================================================================
# API clients (same as radio_orchestrator.py)
# =============================================================================

def call_zai(prompt: str, system: str = "", max_tokens: int = 6000) -> str:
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


def call_deepseek(prompt: str, system: str = "", max_tokens: int = 6000) -> str:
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


# =============================================================================
# DAW data structure
# =============================================================================

# A "DAW show" is a Quilt sheet plus a timeline:
# {
#   "format": "quilt-daw/1.0",
#   "name": "...",
#   "bpm": 80,                  # the "tempo" of the show
#   "tracks": [
#     {
#       "name": "The Cook",
#       "character": "cook",
#       "volume": 0.8,
#       "pan": 0.0,             # -1 left, 0 center, +1 right
#       "events": [
#         { "time": 0, "duration": 3.2, "type": "line",
#           "text": "The coffee is wrong tonight." }
#       ]
#     },
#     ...
#   ],
#   "cells": { ... }            # the underlying Quilt sheet
# }


# =============================================================================
# Seed → DAW show
# =============================================================================

DAW_SEED_TEMPLATE = """
Build a Quilt DAW-style radio-theater show from this seed:

{seed}

Output a JSON object with this structure:
- name: the show's name
- bpm: the tempo (e.g. 60-100 for contemplative shows)
- tracks: array of tracks, one per character, with:
  - name: character name
  - character: short id (cook, ensign, bilge, etc.)
  - voice: voice descriptor
  - volume: 0.0 to 1.0
  - pan: -1.0 to 1.0
  - events: array of {{time: seconds, duration: seconds, type: "line", text: "..."}}
- cells: the underlying Quilt cells (stage.setting, char.X.name, etc.)

Make 2-3 characters and 6-10 events. Spread the events across the
timeline so they interleave (character A talks, then B, then A again).

Output ONLY the JSON. No commentary. No markdown fences.
"""


def bootstrap_daw_show(seed: str) -> dict[str, Any]:
    """Use z.ai to convert a seed into a DAW show."""
    print(f"  [daw] seed: {seed[:80]}{'...' if len(seed) > 80 else ''}")
    prompt = DAW_SEED_TEMPLATE.format(seed=seed)
    raw = call_zai(prompt, system="You are a DAW show generator. Output valid JSON only.", max_tokens=8000)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"  [daw] z.ai returned invalid JSON: {e}")
        return build_minimal_daw_show(seed)


def build_minimal_daw_show(seed: str) -> dict[str, Any]:
    """Fallback DAW show from the seed."""
    return {
        "name": "Untitled show",
        "bpm": 80,
        "tracks": [],
        "cells": {"stage.setting": seed},
    }


# =============================================================================
# Refinement
# =============================================================================

def refine_events_with_deepseek(show: dict[str, Any]) -> dict[str, Any]:
    """Use DeepSeek to add transitions and overlaps between tracks."""
    prompt = f"""Take this DAW show and improve it:
- Add transition events (where one character hands off to another)
- Add overlapping events (where two characters speak at once, e.g. for emphasis)
- Vary the durations (some lines are short, some are long)
- Make sure the events feel like a real conversation (no character speaks twice in a row without the others)

Show:
{json.dumps(show, indent=2)[:6000]}

Output the improved show as JSON. Add new events, don't remove existing ones.
"""
    raw = call_deepseek(prompt, system="You are a DAW show director.", max_tokens=8000)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print("  [daw] DeepSeek refinement failed; keeping original")
        return show


# =============================================================================
# Output formats
# =============================================================================

def show_to_qzt(show: dict[str, Any]) -> dict[str, Any]:
    """Convert a DAW show into a .qzt-compatible sheet."""
    cells = []
    # Add track-level cells
    for i, track in enumerate(show.get("tracks", [])):
        cells.append({"path": f"track.{track['character']}.name", "kind": "value", "value": track["name"]})
        cells.append({"path": f"track.{track['character']}.voice", "kind": "value", "value": track.get("voice", "")})
        cells.append({"path": f"track.{track['character']}.volume", "kind": "value", "value": track.get("volume", 0.8)})
        cells.append({"path": f"track.{track['character']}.pan", "kind": "value", "value": track.get("pan", 0.0)})
        # Events as a list cell
        cells.append({
            "path": f"track.{track['character']}.events",
            "kind": "value",
            "value": track.get("events", []),
        })
    # The show's own cells might be a list (from z.ai) or might be missing
    show_cells = show.get("cells", [])
    if isinstance(show_cells, dict):
        # Convert dict to list
        show_cells_list = [{"path": k, "kind": "value", "value": v} for k, v in show_cells.items()]
    elif isinstance(show_cells, list):
        show_cells_list = show_cells
    else:
        show_cells_list = []
    return {
        "format": "quilt-z/1.0",
        "name": show.get("name", "Untitled show"),
        "bpm": show.get("bpm", 80),
        "cells": cells + show_cells_list,
        "tracks": show.get("tracks", []),  # also include the track timeline
    }


# =============================================================================
# Main
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Bootstrap a Quilt DAW show from a seed")
    parser.add_argument("--seed", required=True, help="The high-level description of the show")
    parser.add_argument("--out", default="show.json", help="Where to save the show")
    parser.add_argument("--rounds", type=int, default=1, help="How many refinement rounds")
    parser.add_argument("--qzt", action="store_true", help="Output as .qzt (Quilt Zip Target)")
    args = parser.parse_args()

    for key in ("ZAI_TOKEN", "DEEPSEEK_TOKEN"):
        if key not in os.environ:
            print(f"  [daw] ERROR: {key} not in environment")
            sys.exit(1)

    print("=" * 60)
    print("  Quilt DAW Orchestrator")
    print("=" * 60)
    print()

    print("Phase 1: z.ai generates the initial DAW show")
    show = bootstrap_daw_show(args.seed)
    print(f"  -> {len(show.get('tracks', []))} tracks, "
          f"{sum(len(t.get('events', [])) for t in show.get('tracks', []))} events")

    for i in range(args.rounds):
        print(f"Phase 2.{i+1}: DeepSeek refines events")
        show = refine_events_with_deepseek(show)
        print(f"  -> {len(show.get('tracks', []))} tracks, "
              f"{sum(len(t.get('events', [])) for t in show.get('tracks', []))} events")

    if args.qzt:
        out = show_to_qzt(show)
        ext = ".qzt"
    else:
        out = show
        ext = ".json"

    out_path = args.out if args.out.endswith(ext) else args.out + ext
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print()
    print(f"Saved to {out_path}")
    print()
    print("Next steps:")
    print(f"  1. Open three-view-studio.html in a browser")
    print(f"  2. Load the show as a side view (DAW-style timeline)")
    print(f"  3. Or load it as a top view (spreadsheet) or front view (dashboard)")


if __name__ == "__main__":
    main()
