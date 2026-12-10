(() => {
  const byId = (id) => document.getElementById(id);
  const form = byId("plan-form");
  const submit = byId("submit");
  const modes = byId("modes");
  const projectNames = new Map();
  let mapData;
  let response;

  async function requestJson(url, options) {
    const res = await fetch(url, options);
    const result = await res.json();
    if (!res.ok) throw new Error(result.error?.message || "请求失败，请重试。");
    return result;
  }

  function render(mode) {
    const route = response?.routes.find((item) => item.mode === mode);
    const closed = new Set(response?.closedAttractionIds || []);
    const missing = (response?.warnings || []).filter((w) => w.code === "MUST_PLAY_CLOSED");
    const summary = byId("summary");
    summary.textContent = "";
    for (const btn of modes.querySelectorAll("button")) {
      btn.setAttribute("aria-pressed", String(btn.dataset.mode === mode));
    }
    if (missing.length) {
      summary.textContent = "模拟停运的必玩项目：" + missing.map((w) => projectNames.get(w.attractionId)).join("、");
    } else if (route?.status === "NO_FEASIBLE_ROUTE") {
      summary.textContent = "当前条件下没有可行路线。";
    } else if (route?.status === "SEARCH_FAILED") {
      summary.textContent = "本次搜索未找到路线。可延长游玩时间或调整必玩项目。";
    } else if (route?.status === "OK") {
      summary.textContent = `${route.attractionIds.length} 个项目 · 共 ${route.totalMinutes} 分钟`;
    }
    const stops = route?.stops || [];
    window.ParkMapRenderer.renderParkMap(byId("map"), { mapData, stops, closedIds: closed, accentColor: "#086962" });
    const list = byId("stops");
    list.replaceChildren();
    for (const stop of stops) {
      const item = document.createElement("li");
      const name = document.createElement("strong");
      name.textContent = projectNames.get(stop.attractionId) || stop.attractionId;
      const times = document.createElement("div");
      times.className = "muted";
      times.textContent = `${stop.arrivalTime} 到达 · ${stop.departureTime} 离开 · 步行 ${stop.walkMinutes} / 等待 ${stop.waitMinutes} / 体验 ${stop.rideMinutes} / 休息 ${stop.restMinutes} 分钟`;
      item.append(name, times);
      list.append(item);
    }
  }

  byId("theme").addEventListener("change", (event) => {
    const ip = event.target.value;
    for (const item of byId("attractions").children) item.hidden = !!ip && item.dataset.ip !== ip;
  });

  modes.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-mode]");
    if (btn && response) render(btn.dataset.mode);
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const ids = [...form.querySelectorAll('input[name="attraction"]:checked')].map((item) => item.value);
    if (!ids.length) {
      byId("feedback").textContent = "请至少选择一个必玩项目。";
      return;
    }
    submit.disabled = true;
    byId("feedback").textContent = "正在计算路线…";
    try {
      response = await requestJson("/api/v1/route-recommendations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dayType: byId("day").value, startTime: byId("start").value,
          endTime: byId("end").value, mustPlayIds: ids, simulateClosure: byId("closure").checked })
      });
      modes.hidden = false;
      render("relaxed");
      byId("feedback").textContent = "";
    } catch (error) {
      response = null;
      modes.hidden = true;
      render();
      byId("feedback").textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });

  async function load() {
    try {
      mapData = await requestJson("/api/v1/map");
      for (const ip of mapData.ipCategories || []) {
        byId("theme").add(new Option(ip.nameZh || ip.nameEn || ip.ipId, ip.ipId));
      }
      for (const node of mapData.nodes) {
        if (!["ATTRACTION", "SHOW"].includes(node.nodeType)) continue;
        const title = node.nameEn || node.nameZh || node.nodeId;
        projectNames.set(node.nodeId, title);
        const label = document.createElement("label");
        label.className = "check";
        label.dataset.ip = node.ipId || "";
        const box = document.createElement("input");
        box.type = "checkbox";
        box.name = "attraction";
        box.value = node.nodeId;
        label.append(box, document.createTextNode(title));
        byId("attractions").append(label);
      }
      render();
      submit.disabled = false;
    } catch (error) {
      byId("feedback").textContent = "地图加载失败：" + error.message;
    }
  }
  load();
})();
