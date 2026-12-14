"""Rebuild the browser distribution using the existing Pyodide runtime."""
import json
import re
import shutil
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "appgprj_6b1f6a5e669481918901f176ca2c18d5"
WORKER_TRANSPORT = """  const worker = new Worker("./planner-worker.js?v=2");
  const pending = new Map();
  let sequence = 0;

  worker.onmessage = ({ data: { id, result, error } }) => {
    const handlers = pending.get(id);
    if (!handlers) return;
    pending.delete(id);
    const message = error || result?.error?.message;
    if (message) {
      handlers.reject(new Error(message));
      return;
    }
    for (const route of result?.routes || []) {
      if (route.status !== "OK" || Number.isInteger(route.zoneReentries)) continue;
      const seen = new Set();
      let previous = null;
      route.zoneReentries = 0;
      for (const stop of route.stops) {
        const zone = projectNodes.get(stop.attractionId)?.zoneId;
        if (!zone || zone === previous) continue;
        if (seen.has(zone)) route.zoneReentries += 1;
        seen.add(zone);
        previous = zone;
      }
    }
    handlers.resolve(result);
  };

  worker.onerror = () => {
    for (const { reject } of pending.values()) reject(new Error("Planner failed to load. Please reload."));
    pending.clear();
  };

  async function requestJson(url, options) {
    if (url === "/api/v1/map") {
      const res = await fetch("./park_map.json");
      if (!res.ok) throw new Error("Park map unavailable.");
      return res.json();
    }
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      pending.set(id, { resolve, reject });
      worker.postMessage({ id, url, body: options?.body });
    });
  }

"""


def build(previous, output):
    output.mkdir()
    site = output / "dist"
    site.mkdir()
    shutil.copytree(previous / "runtime", site / "runtime")
    for filename in (".nojekyll", "planner-worker.js"):
        shutil.copy2(previous / filename, site / filename)
    worker = site / "planner-worker.js"
    worker.write_text(worker.read_text().replace("./engine.zip", "./engine.zip?v=2"))
    shutil.copy2(ROOT / "output/park_map.json", site / "park_map.json")

    static = site / "static"
    static.mkdir()
    for filename in ("logo.png", "uss_park_bg.jpg"):
        shutil.copy2(previous / "static" / filename, static / filename)
    for filename in ("index.html", "planner.js", "map_renderer.js", "style.css"):
        source = (ROOT / "web" / filename).read_text(encoding="utf-8")
        if filename == "planner.js":
            source, count = re.subn(
                r"  async function requestJson\(url, options\) \{.*?(?=  function setRouteLoading)",
                lambda _: WORKER_TRANSPORT, source, flags=re.S
            )
            if count != 1:
                raise ValueError("Could not locate the planner transport")
        target = site if filename == "index.html" else static
        (target / filename).write_text(source.replace('"/static/', '"./static/'), encoding="utf-8")

    changed = ("algorithms/sa_mlp.py", "rules/route_cost.py")
    with ZipFile(previous / "engine.zip") as old, ZipFile(site / "engine.zip", "w", ZIP_DEFLATED) as new:
        if not set(changed).issubset(old.namelist()):
            raise ValueError(f"Missing planner modules in prior engine: {old.namelist()}")
        for name in old.namelist():
            content = (ROOT / name).read_bytes() if name in changed else old.read(name)
            new.writestr(name, content)

    manifest = output / ".openai/hosting.json"
    manifest.parent.mkdir()
    manifest.write_text(json.dumps({"project_id": PROJECT_ID, "static": {"directory": "dist"}}))


if __name__ == "__main__":
    previous, output = map(Path, sys.argv[1:])
    build(previous, output)
