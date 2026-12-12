(() => {
  const byId = (id) => document.getElementById(id);
  const form = byId("plan-form");
  const startInput = byId("start");
  const endInput = byId("end");
  const daySelect = byId("day");
  const algorithmSelect = byId("algorithm");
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

  function toEnglishError(errorObj, status) {
    const rawMsg = errorObj?.message || "";
    // Fallback to English if backend returns Chinese error strings
    if (!rawMsg || /[\u4e00-\u9fff]/.test(rawMsg)) {
      if (errorObj?.code === "INVALID_INPUT") {
        return "Invalid input. Please check your selected attractions and visit times (10:00–20:00).";
      }
      return `Request failed (HTTP ${status}). Please try again.`;
    }
    return rawMsg;
  }

  async function requestJson(url, options) {
    const res = await fetch(url, options);
    const result = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(toEnglishError(result.error, res.status));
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
      durationHintEl.textContent = "Please enter valid entry and exit times (10:00–20:00).";
      return;
    }
    const diff = e - s;
    if (diff <= 0) {
      durationHintEl.textContent = "Exit time must be later than entry time.";
      return;
    }
    const hrs = Math.floor(diff / 60);
    const mins = diff % 60;
    const hrText = mins ? `${hrs} hr ${mins} min` : `${hrs} hr`;
    durationHintEl.textContent = `Planned visit: ${hrText} (${diff} min)`;
  }

  function getSelectedIds() {
    return [...form.querySelectorAll('input[name="attraction"]:checked')].map((item) => item.value);
  }

  function syncSelectedUI() {
    const ids = getSelectedIds();
    selectedCountEl.textContent = `${ids.length} selected`;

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
      chip.title = "Remove must-play attraction";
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
      timeErrorEl.textContent = "Please enter entry and exit times in HH:MM format.";
      timeErrorEl.hidden = false;
      startInput.classList.add("is-invalid");
      endInput.classList.add("is-invalid");
      valid = false;
    } else if (s < 600 || e > 1200 || s >= e) {
      timeErrorEl.textContent = "Entry and exit times must be within 10:00–20:00, with entry earlier than exit.";
      timeErrorEl.hidden = false;
      startInput.classList.add("is-invalid");
      endInput.classList.add("is-invalid");
      valid = false;
    }

    const ids = getSelectedIds();
    if (!ids.length) {
      selectionErrorEl.textContent = "Please select at least one must-play attraction.";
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
      summary.textContent =
        "Must-play item(s) unavailable under simulated closure: " +
        missing.map((w) => projectNames.get(w.attractionId) || w.attractionId).join(", ");
    } else if (route?.status === "NO_FEASIBLE_ROUTE") {
      summary.textContent = "No feasible route found under the current constraints.";
    } else if (route?.status === "SEARCH_FAILED") {
      summary.textContent = "No route found. Try extending your visit window or adjusting must-play selections.";
    } else if (route?.status === "OK") {
      const stopLabel = route.attractionIds.length === 1 ? "stop" : "stops";
      summary.textContent = `${route.attractionIds.length} ${stopLabel} · ${route.totalMinutes} min total`;
    }
    const stops = route?.stops || [];
    window.ParkMapRenderer.renderParkMap(byId("map"), {
      mapData,
      stops,
      closedIds: closed,
      accentColor: "#2563eb"
    });
    const list = byId("stops");
    list.replaceChildren();
    for (const stop of stops) {
      const item = document.createElement("li");
      const name = document.createElement("strong");
      name.textContent = projectNames.get(stop.attractionId) || stop.attractionId;
      const times = document.createElement("div");
      times.className = "muted";
      times.textContent =
        `Arrive ${stop.arrivalTime} · Depart ${stop.departureTime} · ` +
        `Walk ${stop.walkMinutes}m / Wait ${stop.waitMinutes}m / Ride ${stop.rideMinutes}m / Rest ${stop.restMinutes}m`;
      item.append(name, times);
      list.append(item);
    }
  }

  // Filter by themed zone while preserving checked selections
  themeSelect.addEventListener("change", (event) => {
    const ip = event.target.value;
    for (const item of byId("attractions").children) {
      item.hidden = !!ip && item.dataset.ip !== ip;
    }
  });

  // Quick time-slot presets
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

  // Reset form
  resetBtn.addEventListener("click", () => {
    startInput.value = "10:00";
    endInput.value = "16:00";
    daySelect.value = "weekday";
    algorithmSelect.value = "sa";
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
      setFeedback("Please fix the highlighted fields before submitting.", "error");
      return;
    }

    submit.disabled = true;
    submit.textContent = "Planning...";
    setFeedback("Calculating Relaxed and Full routes...", "loading");

    try {
      response = await requestJson("/api/v1/route-recommendations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dayType: daySelect.value,
          algorithm: algorithmSelect.value,
          startTime: startInput.value,
          endTime: endInput.value,
          mustPlayIds: ids,
          simulateClosure: closureBox.checked
        })
      });
      modes.hidden = false;
      render("relaxed");
      setFeedback("Routes ready! Switch between Relaxed and Full modes to compare.", "success");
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
      submit.textContent = "Plan Route";
    }
  });

  async function load() {
    updateDurationHint();
    try {
      mapData = await requestJson("/api/v1/map");
      for (const ip of mapData.ipCategories || []) {
        themeSelect.add(new Option(ip.nameEn || ip.ipId, ip.ipId));
      }
      for (const node of mapData.nodes) {
        if (!["ATTRACTION", "SHOW"].includes(node.nodeType)) continue;
        const displayName = node.nameEn || node.nodeId;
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
        const typeLabel = node.nodeType === "SHOW" ? "Show" : "Ride";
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
      setFeedback("Failed to load park map: " + error.message, "error");
    }
  }

  load();
})();