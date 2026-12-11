(() => {
  const byId = (id) => document.getElementById(id);
  const form = byId("plan-form");
  const startInput = byId("start");
  const endInput = byId("end");
  const daySelect = byId("day");
  const themeSelect = byId("theme");
  const closureBox = byId("closure");
  const submit = byId("submit");
  const resetBtn = byId("reset-btn");
  const modes = byId("modes");
  const feedbackEl = byId("feedback");
  const timeErrorEl = byId("time-error");
  const selectionErrorEl = byId("selection-error");
  const durationHintEl = byId("duration-hint");
  const selectedCountEl = byId("selected-count");
  const selectedTagsEl = byId("selected-tags");
  const mustFieldset = byId("must-fieldset");

  const projectNames = new Map();
  let mapData;
  let response;

  async function requestJson(url, options) {
    const res = await fetch(url, options);
    const result = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(result.error?.message || `请求失败（HTTP ${res.status}），请重试。`);
    }
    return result;
  }

  function parseClockMinutes(value) {
    const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(String(value || "").trim());
    if (!match) return null;
    return Number(match[1]) * 60 + Number(match[2]);
  }

  function setFeedback(message, type = "") {
    if (!message) {
      feedbackEl.textContent = "";
      feedbackEl.className = "feedback";
      feedbackEl.hidden = true;
      return;
    }
    feedbackEl.textContent = message;
    feedbackEl.className = type ? `feedback is-${type}` : "feedback";
    feedbackEl.hidden = false;
  }

  function clearValidationErrors() {
    startInput.classList.remove("is-invalid");
    endInput.classList.remove("is-invalid");
    mustFieldset.classList.remove("is-invalid");
    timeErrorEl.textContent = "";
    timeErrorEl.hidden = true;
    selectionErrorEl.textContent = "";
    selectionErrorEl.hidden = true;
  }

  function updateDurationHint() {
    const s = parseClockMinutes(startInput.value);
    const e = parseClockMinutes(endInput.value);
    document.querySelectorAll(".preset-btn").forEach((btn) => {
      const matched = btn.dataset.start === startInput.value && btn.dataset.end === endInput.value;
      btn.classList.toggle("active", matched);
    });
    if (s === null || e === null) {
      durationHintEl.textContent = "请输入有效的入园与离园时间（10:00–20:00）";
      return;
    }
    const diff = e - s;
    if (diff <= 0) {
      durationHintEl.textContent = "离园时间须晚于入园时间";
      return;
    }
    const hrs = Math.floor(diff / 60);
    const mins = diff % 60;
    const hrText = mins ? `${hrs} 小时 ${mins} 分钟` : `${hrs} 小时`;
    durationHintEl.textContent = `当前计划游玩：${hrText}（${diff} 分钟）`;
  }

  function getSelectedIds() {
    return [...form.querySelectorAll('input[name="attraction"]:checked')].map((item) => item.value);
  }

  function syncSelectedUI() {
    const ids = getSelectedIds();
    selectedCountEl.textContent = `已选 ${ids.length} 项`;

    for (const label of byId("attractions").children) {
      const box = label.querySelector('input[name="attraction"]');
      label.classList.toggle("is-checked", !!box?.checked);
    }

    selectedTagsEl.replaceChildren();
    if (!ids.length) {
      selectedTagsEl.hidden = true;
      return;
    }

    selectedTagsEl.hidden = false;
    for (const id of ids) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "selected-chip";
      chip.title = "点击取消该必玩项";
      chip.textContent = `${projectNames.get(id) || id} ×`;
      chip.addEventListener("click", () => {
        const box = form.querySelector(`input[name="attraction"][value="${CSS.escape(id)}"]`);
        if (box) {
          box.checked = false;
          syncSelectedUI();
        }
      });
      selectedTagsEl.append(chip);
    }
  }

  function validateInputs() {
    clearValidationErrors();
    let valid = true;

    const s = parseClockMinutes(startInput.value);
    const e = parseClockMinutes(endInput.value);
    if (s === null || e === null) {
      timeErrorEl.textContent = "请输入 HH:MM 格式的入园和离园时间。";
      timeErrorEl.hidden = false;
      startInput.classList.add("is-invalid");
      endInput.classList.add("is-invalid");
      valid = false;
    } else if (s < 600 || e > 1200 || s >= e) {
      timeErrorEl.textContent = "入园与离园时间必须在 10:00–20:00 内，且入园早于离园。";
      timeErrorEl.hidden = false;
      startInput.classList.add("is-invalid");
      endInput.classList.add("is-invalid");
      valid = false;
    }

    const ids = getSelectedIds();
    if (!ids.length) {
      selectionErrorEl.textContent = "请至少选择一个必玩项目。";
      selectionErrorEl.hidden = false;
      mustFieldset.classList.add("is-invalid");
      valid = false;
    }

    return valid ? ids : null;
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
    window.ParkMapRenderer.renderParkMap(byId("map"), {
      mapData,
      stops,
      closedIds: closed,
      accentColor: "#086962"
    });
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

  // 主题筛选（保留已选状态不丢失）
  themeSelect.addEventListener("change", (event) => {
    const ip = event.target.value;
    for (const item of byId("attractions").children) {
      item.hidden = !!ip && item.dataset.ip !== ip;
    }
  });

  // 快捷时段按钮
  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      startInput.value = btn.dataset.start;
      endInput.value = btn.dataset.end;
      clearValidationErrors();
      updateDurationHint();
    });
  });

  startInput.addEventListener("input", () => {
    clearValidationErrors();
    updateDurationHint();
  });
  endInput.addEventListener("input", () => {
    clearValidationErrors();
    updateDurationHint();
  });

  // 重置条件
  resetBtn.addEventListener("click", () => {
    startInput.value = "10:00";
    endInput.value = "16:00";
    daySelect.value = "weekday";
    themeSelect.value = "";
    closureBox.checked = false;
    for (const item of byId("attractions").children) {
      item.hidden = false;
      const box = item.querySelector('input[name="attraction"]');
      if (box) box.checked = false;
    }
    clearValidationErrors();
    setFeedback("");
    updateDurationHint();
    syncSelectedUI();
  });

  modes.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-mode]");
    if (btn && response) render(btn.dataset.mode);
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const ids = validateInputs();
    if (!ids) {
      setFeedback("请先修正标红的输入项后再提交。", "error");
      return;
    }

    submit.disabled = true;
    submit.textContent = "规划中…";
    setFeedback("正在结合历史排队数据计算轻松与充实路线…", "loading");

    try {
      response = await requestJson("/api/v1/route-recommendations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dayType: daySelect.value,
          startTime: startInput.value,
          endTime: endInput.value,
          mustPlayIds: ids,
          simulateClosure: closureBox.checked
        })
      });
      modes.hidden = false;
      render("relaxed");
      setFeedback("路线已生成，可在右侧切换「轻松 / 充实」模式对比。", "success");
      if (window.innerWidth < 870) {
        byId("itinerary").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    } catch (error) {
      response = null;
      modes.hidden = true;
      render();
      setFeedback(error.message, "error");
    } finally {
      submit.disabled = false;
      submit.textContent = "生成路线";
    }
  });

  async function load() {
    updateDurationHint();
    try {
      mapData = await requestJson("/api/v1/map");
      for (const ip of mapData.ipCategories || []) {
        themeSelect.add(new Option(ip.nameZh || ip.nameEn || ip.ipId, ip.ipId));
      }
      for (const node of mapData.nodes) {
        if (!["ATTRACTION", "SHOW"].includes(node.nodeType)) continue;
        const en = node.nameEn || node.nodeId;
        const zh = node.nameZh && node.nameZh !== en ? `（${node.nameZh}）` : "";
        const displayName = `${en}${zh}`;
        projectNames.set(node.nodeId, displayName);

        const label = document.createElement("label");
        label.className = "choice-item";
        label.dataset.ip = node.ipId || "";

        const box = document.createElement("input");
        box.type = "checkbox";
        box.name = "attraction";
        box.value = node.nodeId;
        box.addEventListener("change", () => {
          clearValidationErrors();
          setFeedback("");
          syncSelectedUI();
        });

        const textWrap = document.createElement("span");
        textWrap.className = "choice-text";

        const titleEl = document.createElement("span");
        titleEl.className = "choice-title";
        titleEl.textContent = displayName;

        const metaEl = document.createElement("span");
        metaEl.className = "choice-meta";
        const typeLabel = node.nodeType === "SHOW" ? "演出" : "设施";
        const dur = Number.isFinite(node.rideDurationMinutes) && node.rideDurationMinutes > 0
          ? ` · ${node.rideDurationMinutes} min`
          : "";
        metaEl.textContent = `${typeLabel}${dur}`;

        textWrap.append(titleEl, metaEl);
        label.append(box, textWrap);
        byId("attractions").append(label);
      }
      render();
      submit.disabled = false;
    } catch (error) {
      setFeedback("地图加载失败：" + error.message, "error");
    }
  }

  load();
})();