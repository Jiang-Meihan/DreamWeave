"""Rebuild the browser distribution using the existing Pyodide runtime."""
import json
import re
import shutil
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
PROJECT_ID = "appgprj_6b1f6a5e669481918901f176ca2c18d5"
WORKER_TRANSPORT = """  const worker = new Worker("./planner-worker.js?v=3");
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
    let body = options?.body;
    if (url === "/api/v1/route-recommendations" && body) {
      const payload = JSON.parse(body);
      // Singapore is UTC+8; only today's actual observations are relevant.
      const now = new Date(Date.now() + 8 * 60 * 60 * 1000);
      const minute = now.getUTCHours() * 60 + now.getUTCMinutes();
      if (payload.visitDate === now.toISOString().slice(0, 10) && minute >= 600 && minute < 1200) {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 5000);
        try {
          const live = await fetch(
            "https://api.themeparks.wiki/v1/entity/f95d7f76-2024-4510-b799-26e122d0e448/live",
            { signal: controller.signal, cache: "no-store" }
          );
          if (live.ok) payload.liveData = await live.json();
        } catch (_) {
          // A failed request falls back to the historical day-type profile.
        } finally {
          clearTimeout(timer);
        }
      }
      body = JSON.stringify(payload);
    }
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      pending.set(id, { resolve, reject });
      worker.postMessage({ id, url, body });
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
    worker.write_text(worker.read_text().replace("./engine.zip", "./engine.zip?v=3"))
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
    # Reuse exactly the same prediction integration as the Flask web API.
    # The browser engine already includes forecast(), without server dependencies.
    app_source = (ROOT / "app.py").read_text(encoding="utf-8")
    prediction = app_source[app_source.index("def build_wait_curve("):
                            app_source.index("def format_route(")]
    with ZipFile(previous / "engine.zip") as old, ZipFile(site / "engine.zip", "w", ZIP_DEFLATED) as new:
        if not set(changed).issubset(old.namelist()):
            raise ValueError(f"Missing planner modules in prior engine: {old.namelist()}")
        for name in old.namelist():
            content = (ROOT / name).read_bytes() if name in changed else old.read(name)
            if name == "engine.py":
                engine = content.decode("utf-8")
                start = engine.index("def build_wait_curve(")
                end = engine.index("def format_route(", start)
                engine = engine[:start] + prediction + engine[end:]
                engine = engine.replace("    read_reference_snapshot,\n    reference_curve,",
                                        "    forecast,\n    normalize_ride,")
                engine = engine.replace("build_wait_curve(park, day_info)",
                                        'build_wait_curve(park, day_info, data.get("liveData"))')
                content = engine.encode("utf-8")
            new.writestr(name, content)

    manifest = output / ".openai/hosting.json"
    manifest.parent.mkdir()
    manifest.write_text(json.dumps({"project_id": PROJECT_ID, "static": {"directory": "dist"}}))


if __name__ == "__main__":
    previous, output = map(Path, sys.argv[1:])
    build(previous, output)
