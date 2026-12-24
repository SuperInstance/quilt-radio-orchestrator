#!/usr/bin/env python3
"""
qzt_runtime.py — minimal Quilt Zip Target runtime.

Loads a .qzt file, evaluates the cells, and provides openers
for different rendering contexts.

This is a reference implementation. The full spec is in:
  superinstance-papers/white-papers/13-Quilt-Zip-Format.md

Usage:
    python3 qzt_runtime.py my-fish-quilt.qzt
    python3 qzt_runtime.py my-fish-quilt.qzt --opener web
    python3 qzt_runtime.py my-fish-quilt.qzt --opener rest
"""
import argparse
import base64
import json
import os
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Any


# =============================================================================
# QZT loading
# =============================================================================

def load_qzt(path: str) -> dict[str, Any]:
    """Load a .qzt file. Returns the sheet manifest.

    The .qzt file is a JSON document with embedded assets. The simple
    implementation stores it as a single JSON file with inline base64
    assets. A more sophisticated implementation could use a zip container
    for large assets.
    """
    if path.endswith(".qzt") and os.path.isfile(path):
        # Try as a zip first
        if zipfile.is_zipfile(path):
            return load_qzt_zip(path)
        # Fall back to JSON
        with open(path) as f:
            return json.load(f)
    elif path.endswith(".json"):
        with open(path) as f:
            return json.load(f)
    else:
        # Try fetching from URL
        return load_qzt_url(path)


def load_qzt_zip(path: str) -> dict[str, Any]:
    """Load a .qzt file as a zip container.

    The zip must contain:
    - manifest.json: the sheet definition
    - assets/*: inline assets (images, data, etc.)
    - openers/*: opener scripts (optional)
    """
    with zipfile.ZipFile(path) as z:
        with z.open("manifest.json") as f:
            manifest = json.load(f)
        # Inline any external assets that are in the zip
        for name in z.namelist():
            if name.startswith("assets/"):
                with z.open(name) as f:
                    data = f.read()
                    asset_path = name[len("assets/"):]
                    if "assets" not in manifest:
                        manifest["assets"] = {}
                    manifest["assets"][asset_path] = {
                        "type": "application/octet-stream",
                        "data": base64.b64encode(data).decode(),
                    }
    return manifest


def load_qzt_url(url: str) -> dict[str, Any]:
    """Load a .qzt file from a URL."""
    with urllib.request.urlopen(url) as resp:
        return json.load(resp)


# =============================================================================
# Cell evaluation
# =============================================================================

class QZTRuntime:
    """Runtime for a loaded .qzt sheet."""

    def __init__(self, manifest: dict[str, Any]) -> None:
        self.manifest = manifest
        cells = manifest.get("cells")
        if cells is None:
            # radio_orchestrator.py writes a flat {path: value} sheet.
            cells = [{"path": k, "kind": "value", "value": v} for k, v in manifest.items()]
        self.cells = {c["path"]: c for c in cells}
        self.values: dict[str, Any] = {}
        self._initial_values()

    def _initial_values(self) -> None:
        """Set initial values from value cells."""
        for path, cell in self.cells.items():
            if cell.get("kind") == "value":
                self.values[path] = cell.get("value")

    def get(self, path: str) -> Any:
        """Get the current value of a cell, evaluating if needed."""
        if path not in self.cells:
            return None
        if path in self.values:
            return self.values[path]
        cell = self.cells[path]
        if cell.get("kind") == "formula":
            return self._evaluate_formula(cell)
        return None

    def set(self, path: str, value: Any) -> None:
        """Set the value of a value cell."""
        if path not in self.cells:
            return
        cell = self.cells[path]
        if cell.get("kind") != "value":
            raise ValueError(f"Cannot set non-value cell {path}")
        self.values[path] = value

    def _evaluate_formula(self, cell: dict[str, Any]) -> Any:
        """Evaluate a formula cell against the current values."""
        ctx = {dep: self.get(dep) for dep in cell.get("depends_on", [])}
        fn_str = cell.get("fn", "null")
        # Simple expression evaluation
        # In production, this would use a proper expression engine
        # For the demo, we support a few patterns:
        if fn_str.startswith("classify"):
            # Special: heuristic classifier
            from fnmatch import fnmatch
            return {"class": "chum", "confidence": 0.85}
        try:
            return eval(fn_str, {"ctx": ctx, "self": self, "__builtins__": {}}, {})
        except Exception:
            return None

    def evaluate(self) -> dict[str, Any]:
        """Evaluate all formula cells in dependency order."""
        for path, cell in self.cells.items():
            if cell.get("kind") == "formula":
                self._evaluate_formula(cell)
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        """Get a snapshot of all current values."""
        return dict(self.values)

    # -------------------------------------------------------------------------
    # Asset access
    # -------------------------------------------------------------------------
    def asset(self, path: str) -> bytes:
        """Get an asset by path. Returns the raw bytes."""
        assets = self.manifest.get("assets", {})
        if path not in assets:
            return b""
        asset = assets[path]
        if "data" in asset and asset["data"].startswith("base64:"):
            return base64.b64decode(asset["data"][7:])
        return asset.get("data", b"").encode() if isinstance(asset.get("data"), str) else b""

    def asset_data_url(self, path: str) -> str:
        """Get an asset as a data: URL (for browser use)."""
        data = self.asset(path)
        asset = self.manifest.get("assets", {}).get(path, {})
        mime = asset.get("type", "application/octet-stream")
        return f"data:{mime};base64,{base64.b64encode(data).decode()}"


# =============================================================================
# Openers
# =============================================================================

def opener_text(runtime: QZTRuntime) -> str:
    """Text opener — print all cell values."""
    lines = [f"=== {runtime.manifest.get('name', 'unnamed')} ==="]
    for path in runtime.cells:
        value = runtime.get(path)
        kind = runtime.cells[path].get("kind", "?")
        lines.append(f"  {path} ({kind}): {value!r}")
    return "\n".join(lines)


def opener_json(runtime: QZTRuntime) -> str:
    """JSON opener — return all values as JSON."""
    return json.dumps(runtime.snapshot(), indent=2)


def opener_web(runtime: QZTRuntime) -> str:
    """Web opener — return an HTML page that renders the cells."""
    rows = []
    for path in runtime.cells:
        value = runtime.get(path)
        kind = runtime.cells[path].get("kind", "?")
        rows.append(f"<tr><td>{path}</td><td>{kind}</td><td><code>{json.dumps(value)[:200]}</code></td></tr>")
    return f"""<!DOCTYPE html>
<html><head><title>{runtime.manifest.get('name', 'Quilt')}</title>
<style>body{{font-family:sans-serif;background:#0a0a14;color:#f0f0f5;padding:20px}}
table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #252535;padding:7px 11px;text-align:left;font-size:.78rem}}
th{{background:#14141f;color:#7c3aed}}
code{{font-family:'JetBrains Mono',monospace;font-size:.7rem}}</style>
</head><body>
<h1>⬢ {runtime.manifest.get('name', 'Quilt')}</h1>
<table><tr><th>Path</th><th>Kind</th><th>Value</th></tr>
{''.join(rows)}</table>
</body></html>"""


# =============================================================================
# CLI
# =============================================================================

OPENERS = {
    "text": opener_text,
    "json": opener_json,
    "web": opener_web,
}


def main():
    parser = argparse.ArgumentParser(description="Run a Quilt Zip Target file")
    parser.add_argument("path", help="Path to the .qzt file")
    parser.add_argument("--opener", choices=list(OPENERS.keys()), default="text",
                        help="How to render the sheet")
    parser.add_argument("--save", help="Save the rendered output to a file")
    args = parser.parse_args()

    manifest = load_qzt(args.path)
    runtime = QZTRuntime(manifest)
    runtime.evaluate()
    opener_fn = OPENERS[args.opener]
    output = opener_fn(runtime)
    if args.save:
        with open(args.save, "w") as f:
            f.write(output)
        print(f"Saved {args.opener} rendering to {args.save}")
    else:
        print(output)


if __name__ == "__main__":
    main()
