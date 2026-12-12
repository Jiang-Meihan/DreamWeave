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
  const projectNodes = new Map();
  const resultPanel = document.querySelector(".result-panel");
  const resultBadgesEl = byId("result-badges");
  const routeAlertEl = byId("route-alert");
  const kpiStripEl = byId("kpi-strip");
  const orderStripEl = byId("order-strip");
  const mapLegendEl = byId("map-legend");
  const nodeDetailEl = byId("node-detail");
  const stopsSectionEl = byId("stops-section");
  const stopsTitleEl = byId("stops-title");
  const originBannerEl = byId("origin-banner");
  const mapZoomBtn = byId("map-zoom-btn");
  const mapContainerEl = byId("map");

  const MODE_META = {
    relaxed: { label: "Relaxed", desc: "15 min rest buffer", accent: "#2563eb" },
    full: { label: "Full", desc: "Max attractions", accent: "#ea580c" }
  };
  const ALGO_LABELS = {
    sa: "Simulated Annealing",
    sa_dt: "SA + Decision Tree",
    sa_mlp: "SA + MLP"
  };
  const DAY_LABELS = {
    weekday: "Weekday",
    weekend: "Weekend",
    public_holiday: "Public Holiday"
  };

  let mapData;
  let response;
  let lastRequest = null;
  let activeMode = "relaxed";
  let selectedNodeId = null;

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

  function renderMapLegend() {
    if (!mapLegendEl || !mapData) return;
    mapLegendEl.replaceChildren();

    const orderItem = document.createElement("span");
    orderItem.className = "legend-item legend-strong";
    const badge = document.createElement("span");
    badge.className = "legend-badge";
    badge.textContent = "1";
    orderItem.append(badge, document.createTextNode("Visit order & arrows"));
    mapLegendEl.append(orderItem);

    const showItem = document.createElement("span");
    showItem.className = "legend-item";
    showItem.innerHTML = '<span class="legend-star">★</span>Scheduled Show';
    mapLegendEl.append(showItem);

    const closedItem = document.createElement("span");
    closedItem.className = "legend-item";
    closedItem.innerHTML = '<span class="legend-closed-box"></span>Closed (Simulated)';
    mapLegendEl.append(closedItem);

    for (const zone of mapData.zones || []) {
      const zMeta = window.ParkMapRenderer.getZoneMeta(mapData, zone.zoneId);
      const item = document.createElement("span");
      item.className = "legend-item";
      const dot = document.createElement("span");
      dot.className = "legend-dot";
      dot.style.background = zMeta.color;
      item.append(dot, document.createTextNode(zMeta.nameEn));
      mapLegendEl.append(item);
    }
  }

  function renderNodeDetail(stops, closedSet) {
    if (!nodeDetailEl) return;
    if (!selectedNodeId || !mapData) {
      nodeDetailEl.hidden = true;
      nodeDetailEl.replaceChildren();
      return;
    }
    const node = (mapData.nodes || []).find((n) => n.nodeId === selectedNodeId);
    if (!node) {
      nodeDetailEl.hidden = true;
      return;
    }

    const stopInfo = (stops || []).find((s) => s.attractionId === node.nodeId) || null;
    const isClosed = closedSet.has(node.nodeId);
    const isShow = node.nodeType === "SHOW";
    const zoneName = window.ParkMapRenderer.getZoneLabel(mapData, node);
    const ipMeta = window.ParkMapRenderer.getIpMeta(mapData, node.ipId, node.zoneId);

    nodeDetailEl.replaceChildren();
    nodeDetailEl.hidden = false;

    const head = document.createElement("div");
    head.className = "node-detail-head";

    const titleWrap = document.createElement("div");
    titleWrap.className = "node-detail-title";
    titleWrap.textContent = node.nameEn || node.nodeId;

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "node-detail-close";
    closeBtn.setAttribute("aria-label", "Close node details");
    closeBtn.textContent = "×";
    closeBtn.addEventListener("click", () => {
      selectedNodeId = null;
      render(activeMode);
    });
    head.append(titleWrap, closeBtn);
    nodeDetailEl.append(head);

    const tags = document.createElement("div");
    tags.className = "node-detail-tags";
    if (node.nodeType === "PUBLIC") {
      const t = document.createElement("span");
      t.className = "detail-pill";
      t.textContent = "Park Entrance (Illustrative Position)";
      tags.append(t);
    } else {
      const typePill = document.createElement("span");
      typePill.className = isShow ? "detail-pill is-show" : "detail-pill";
      typePill.textContent = isShow ? "★ Scheduled Show" : "Ride Attraction";
      tags.append(typePill);
      if (zoneName) {
        const zPill = document.createElement("span");
        zPill.className = "detail-pill";
        zPill.textContent = zoneName;
        tags.append(zPill);
      }
      if (ipMeta.nameEn) {
        const iPill = document.createElement("span");
        iPill.className = "detail-pill";
        iPill.style.background = ipMeta.bg;
        iPill.style.color = ipMeta.color;
        iPill.textContent = ipMeta.nameEn;
        tags.append(iPill);
      }
    }
    nodeDetailEl.append(tags);

    const body = document.createElement("div");
    body.className = "node-detail-body";
    if (isClosed) {
      body.classList.add("is-closed");
      body.textContent = "Temporarily unavailable under simulated ride closure.";
    } else if (stopInfo) {
      const activityWord = isShow ? "Show" : "Ride";
      body.textContent =
        `Stop #${stopInfo.stopOrder} · Arrive ${stopInfo.arrivalTime} · ` +
        `${activityWord} ${stopInfo.startTime}–${stopInfo.departureTime} · ` +
        `Walk ${stopInfo.walkMinutes}m / Wait ${stopInfo.waitMinutes}m / ${activityWord} ${stopInfo.rideMinutes}m / Rest ${stopInfo.restMinutes}m`;
    } else if (node.nodeType !== "PUBLIC") {
      body.textContent = `Not in current itinerary · Typical ${isShow ? "show" : "ride"} duration: ${node.rideDurationMinutes || 0} min.`;
    } else {
      body.textContent = "All itineraries start from the Main Entrance at your chosen entry time.";
    }
    nodeDetailEl.append(body);

    if (isShow && Array.isArray(node.showtimes) && node.showtimes.length) {
      const showRow = document.createElement("div");
      showRow.className = "node-detail-showtimes";
      const timesText = node.showtimes.map((st) => `${st.startTime}–${st.endTime}`).join(" · ");
      showRow.textContent = `Sample showtimes: ${timesText} (arrive ≥ ${node.arrivalBufferMinutes || 10} min before show)`;
      nodeDetailEl.append(showRow);
    }
  }

  function updateModeTabs() {
    const routes = response?.routes || [];
    for (const modeKey of ["relaxed", "full"]) {
      const btn = modes.querySelector(`[data-mode="${modeKey}"]`);
      const metaEl = modes.querySelector(`[data-mode-meta="${modeKey}"]`);
      const r = routes.find((item) => item.mode === modeKey);
      if (!btn || !metaEl) continue;
      btn.classList.remove("is-unavailable");
      if (!r) {
        metaEl.textContent = MODE_META[modeKey].desc;
      } else if (r.status === "OK") {
        const stopCount = r.stops.length;
        metaEl.textContent = `${r.totalMinutes} min · ${stopCount} ${stopCount === 1 ? "stop" : "stops"}`;
      } else {
        metaEl.textContent = "No feasible route";
        btn.classList.add("is-unavailable");
      }
    }
  }

  function renderResultBadges() {
    if (!resultBadgesEl) return;
    if (!response) {
      resultBadgesEl.hidden = true;
      resultBadgesEl.replaceChildren();
      return;
    }
    resultBadgesEl.hidden = false;
    resultBadgesEl.replaceChildren();

    const addBadge = (text, cls = "") => {
      const span = document.createElement("span");
      span.className = cls ? `meta-pill ${cls}` : "meta-pill";
      span.textContent = text;
      resultBadgesEl.append(span);
    };

    if (response.algorithm) addBadge(ALGO_LABELS[response.algorithm] || response.algorithm, "is-algo");
    if (response.dayType) addBadge(DAY_LABELS[response.dayType] || response.dayType);
    if (response.simulateClosure) addBadge("Closure Simulated", "is-warn");
  }

  function render(mode) {
    if (mode && MODE_META[mode]) {
      activeMode = mode;
    }
    const modeCfg = MODE_META[activeMode] || MODE_META.relaxed;
    if (resultPanel) {
      resultPanel.dataset.activeMode = activeMode;
    }

    const route = response?.routes?.find((item) => item.mode === activeMode) || null;
    const otherMode = activeMode === "relaxed" ? "full" : "relaxed";
    const otherRoute = response?.routes?.find((item) => item.mode === otherMode) || null;
    const closed = new Set(response?.closedAttractionIds || []);
    const mustPlaySet = new Set(lastRequest?.mustPlayIds || getSelectedIds());
    const missing = (response?.warnings || []).filter((w) => w.code === "MUST_PLAY_CLOSED");
    const summary = byId("summary");

    summary.textContent = "";
    summary.hidden = true;
    renderResultBadges();
    updateModeTabs();

    for (const btn of modes.querySelectorAll("button[data-mode]")) {
      const pressed = btn.dataset.mode === activeMode;
      btn.setAttribute("aria-pressed", String(pressed));
      btn.setAttribute("aria-selected", String(pressed));
    }

    // Reset dynamic containers
    routeAlertEl.hidden = true;
    routeAlertEl.className = "route-alert";
    routeAlertEl.replaceChildren();
    kpiStripEl.hidden = true;
    kpiStripEl.replaceChildren();
    orderStripEl.hidden = true;
    orderStripEl.replaceChildren();

    if (missing.length) {
      const closedNames = missing.map((w) => projectNames.get(w.attractionId) || w.attractionId);
      summary.textContent = `Must-play item(s) unavailable under simulated closure: ${closedNames.join(", ")}`;
      routeAlertEl.hidden = false;
      routeAlertEl.classList.add("is-danger");

      const title = document.createElement("strong");
      title.textContent = "Must-play attraction closed under simulated closure";
      const desc = document.createElement("p");
      desc.textContent = "The planner does not skip required must-play items. Uncheck the closed attraction or turn off simulated closure to replan.";
      const chips = document.createElement("div");
      chips.className = "alert-chips";
      for (const name of closedNames) {
        const chip = document.createElement("span");
        chip.className = "alert-chip";
        chip.textContent = `Closed: ${name}`;
        chips.append(chip);
      }
      routeAlertEl.append(title, desc, chips);
    } else if (route && (route.status === "NO_FEASIBLE_ROUTE" || route.status === "SEARCH_FAILED")) {
      const isDefinite = route.status === "NO_FEASIBLE_ROUTE";
      summary.textContent = isDefinite
        ? `No feasible ${modeCfg.label} route found under the current constraints.`
        : `No ${modeCfg.label} route found. Try extending your visit window or adjusting must-play selections.`;
      routeAlertEl.hidden = false;
      routeAlertEl.classList.add("is-warning");

      const title = document.createElement("strong");
      title.textContent = isDefinite
        ? `No Feasible ${modeCfg.label} Itinerary`
        : `${modeCfg.label} Mode Could Not Fit Current Constraints`;
      const desc = document.createElement("p");
      desc.textContent =
        activeMode === "relaxed"
          ? "Relaxed mode inserts a 15-minute rest buffer between consecutive stops. Try switching to Full mode, extending your exit time, or reducing must-play attractions."
          : "All must-play items could not be completed within your visit window and show/cutoff limits. Try extending your visit window or adjusting must-play selections.";
      routeAlertEl.append(title, desc);

      // Single-mode failure helper: direct switch button when the sibling mode succeeded
      if (otherRoute?.status === "OK") {
        const switchBtn = document.createElement("button");
        switchBtn.type = "button";
        switchBtn.className = "alert-switch-btn";
        const otherCfg = MODE_META[otherMode];
        switchBtn.textContent = `Switch to ${otherCfg.label} Mode (${otherRoute.totalMinutes} min · ${otherRoute.stops.length} ${otherRoute.stops.length === 1 ? "stop" : "stops"}) →`;
        switchBtn.addEventListener("click", () => {
          selectedNodeId = null;
          render(otherMode);
        });
        routeAlertEl.append(switchBtn);
      }
    } else if (route?.status === "OK") {
      const stops = route.stops || [];
      const stopCount = stops.length;
      const showCount = stops.filter((s) => projectNodes.get(s.attractionId)?.nodeType === "SHOW").length;
      const totals = stops.reduce(
        (acc, s) => {
          acc.walk += Number(s.walkMinutes || 0);
          acc.wait += Number(s.waitMinutes || 0);
          acc.ride += Number(s.rideMinutes || 0);
          acc.rest += Number(s.restMinutes || 0);
          return acc;
        },
        { walk: 0, wait: 0, ride: 0, rest: 0 }
      );
      const entryClock = lastRequest?.startTime || startInput.value || "10:00";
      const finishClock = stops.length ? stops[stops.length - 1].departureTime : entryClock;

      summary.textContent = `${modeCfg.label}: ${stopCount} ${stopCount === 1 ? "stop" : "stops"} · ${route.totalMinutes} min total`;

      // Render KPI Summary Strip
      kpiStripEl.hidden = false;
      const kpiGrid = document.createElement("div");
      kpiGrid.className = "kpi-grid";

      const makeKpi = (value, label, isPrimary = false) => {
        const card = document.createElement("div");
        card.className = isPrimary ? "kpi-card is-primary" : "kpi-card";
        const v = document.createElement("div");
        v.className = "kpi-value";
        v.textContent = value;
        const l = document.createElement("div");
        l.className = "kpi-label";
        l.textContent = label;
        card.append(v, l);
        return card;
      };

      kpiGrid.append(
        makeKpi(`${route.totalMinutes} min`, "Total Duration", activeMode === "relaxed"),
        makeKpi(
          showCount ? `${stopCount} (${showCount} show)` : `${stopCount}`,
          stopCount === 1 ? "Planned Stop" : "Planned Stops",
          activeMode === "full"
        ),
        makeKpi(`${entryClock}–${finishClock}`, "Itinerary Window", false)
      );

      const breakdown = document.createElement("div");
      breakdown.className = "time-breakdown";
      const pills = [
        { label: `Walk ${totals.walk}m`, cls: "tb-walk" },
        { label: `Wait ${totals.wait}m`, cls: "tb-wait" },
        { label: `${showCount ? "Ride/Show" : "Ride"} ${totals.ride}m`, cls: "tb-ride" },
        { label: `Rest ${totals.rest}m`, cls: "tb-rest" }
      ];
      for (const p of pills) {
        const span = document.createElement("span");
        span.className = `tb-pill ${p.cls}`;
        span.textContent = p.label;
        breakdown.append(span);
      }

      kpiStripEl.append(kpiGrid, breakdown);

      // Render Visit Order Breadcrumb Bar
      orderStripEl.hidden = false;
      const prefix = document.createElement("span");
      prefix.className = "order-prefix";
      prefix.textContent = "Visit Order:";
      const startTag = document.createElement("span");
      startTag.className = "order-origin-tag";
      startTag.textContent = "Main Entrance";
      orderStripEl.append(prefix, startTag);

      for (const s of stops) {
        const arrow = document.createElement("span");
        arrow.className = "order-arrow";
        arrow.textContent = "→";
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = selectedNodeId === s.attractionId ? "order-chip is-selected" : "order-chip";
        const isShowStop = projectNodes.get(s.attractionId)?.nodeType === "SHOW";
        const num = document.createElement("span");
        num.className = "order-num";
        num.textContent = String(s.stopOrder);
        chip.append(num, document.createTextNode((isShowStop ? "★ " : "") + (projectNames.get(s.attractionId) || s.attractionId)));
        chip.addEventListener("click", () => {
          selectedNodeId = selectedNodeId === s.attractionId ? null : s.attractionId;
          render(activeMode);
        });
        orderStripEl.append(arrow, chip);
      }
    }

    const stops = route?.stops || [];
    window.ParkMapRenderer.renderParkMap(mapContainerEl, {
      mapData,
      stops,
      closedIds: closed,
      mustPlayIds: mustPlaySet,
      accentColor: modeCfg.accent,
      selectedNodeId,
      onSelectNode: (node) => {
        selectedNodeId = selectedNodeId === node.nodeId ? null : node.nodeId;
        render(activeMode);
      }
    });
    renderMapLegend();
    renderNodeDetail(stops, closed);

    const list = byId("stops");
    list.replaceChildren();

    if (!stops.length) {
      stopsSectionEl.hidden = true;
      originBannerEl.hidden = true;
      return;
    }

    stopsSectionEl.hidden = false;
    stopsTitleEl.textContent = `Stop-by-Stop Schedule (${stops.length} ${stops.length === 1 ? "Stop" : "Stops"})`;
    originBannerEl.hidden = false;
    originBannerEl.textContent = `${lastRequest?.startTime || startInput.value || "10:00"} · Depart from Main Entrance`;

    for (const stop of stops) {
      const node = projectNodes.get(stop.attractionId);
      const isShow = node?.nodeType === "SHOW";
      const isMust = mustPlaySet.has(stop.attractionId);
      const zoneLabel = node ? window.ParkMapRenderer.getZoneLabel(mapData, node) : "";
      const ipMeta = node ? window.ParkMapRenderer.getIpMeta(mapData, node.ipId, node.zoneId) : null;

      const item = document.createElement("li");
      item.className = selectedNodeId === stop.attractionId ? "stop-card is-selected" : "stop-card";
      if (isShow) item.classList.add("is-show-stop");
      item.dataset.stopOrder = String(stop.stopOrder);

      const topRow = document.createElement("div");
      topRow.className = "stop-card-top";

      const titleGroup = document.createElement("div");
      titleGroup.className = "stop-title-group";
      const name = document.createElement("strong");
      name.className = "stop-name";
      name.textContent = projectNames.get(stop.attractionId) || stop.attractionId;

      const badgeRow = document.createElement("div");
      badgeRow.className = "stop-badges";
      const typeTag = document.createElement("span");
      typeTag.className = isShow ? "stop-tag is-show" : "stop-tag";
      typeTag.textContent = isShow ? "★ Show" : "Ride";
      badgeRow.append(typeTag);

      if (zoneLabel) {
        const zTag = document.createElement("span");
        zTag.className = "stop-tag";
        if (ipMeta) {
          zTag.style.background = ipMeta.bg;
          zTag.style.color = ipMeta.color;
        }
        zTag.textContent = zoneLabel;
        badgeRow.append(zTag);
      }
      if (isMust) {
        const mTag = document.createElement("span");
        mTag.className = "stop-tag is-must";
        mTag.textContent = "Must-Play";
        badgeRow.append(mTag);
      }
      titleGroup.append(name, badgeRow);

      const timePill = document.createElement("span");
      timePill.className = "stop-time-pill";
      timePill.textContent = `${stop.arrivalTime} → ${stop.departureTime}`;

      topRow.append(titleGroup, timePill);

      const metrics = document.createElement("div");
      metrics.className = "stop-metrics-grid";
      const makeMetric = (k, v) => {
        const cell = document.createElement("div");
        cell.className = "stop-metric";
        const lbl = document.createElement("span");
        lbl.textContent = k;
        const val = document.createElement("strong");
        val.textContent = v;
        cell.append(lbl, val);
        return cell;
      };
      metrics.append(
        makeMetric("Walk", `${stop.walkMinutes} min`),
        makeMetric(isShow ? "Pre-Show Wait" : "Est. Wait", `${stop.waitMinutes} min`),
        makeMetric(isShow ? "Show" : "Ride", `${stop.rideMinutes} min`),
        makeMetric("Rest Buffer", `${stop.restMinutes} min`)
      );

      item.append(topRow);
      if (isShow && stop.startTime) {
        const showNote = document.createElement("div");
        showNote.className = "stop-show-note";
        showNote.textContent = `Scheduled Showtime: ${stop.startTime}–${stop.departureTime} (arrive by ${stop.arrivalTime})`;
        item.append(showNote);
      }
      item.append(metrics);

      item.addEventListener("click", () => {
        selectedNodeId = selectedNodeId === stop.attractionId ? null : stop.attractionId;
        render(activeMode);
      });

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
    response = null;
    lastRequest = null;
    selectedNodeId = null;
    modes.hidden = true;
    render("relaxed");
  });

  // Map zoom toggle for mobile portrait panning
  if (mapZoomBtn) {
    mapZoomBtn.addEventListener("click", () => {
      const zoomed = mapContainerEl.classList.toggle("is-zoomed");
      mapZoomBtn.setAttribute("aria-pressed", String(zoomed));
      mapZoomBtn.textContent = zoomed ? "Fit Map" : "Zoom Map";
    });
  }

  modes.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-mode]");
    if (btn && response) {
      selectedNodeId = null;
      render(btn.dataset.mode);
    }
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

    const reqBody = {
      dayType: daySelect.value,
      algorithm: algorithmSelect.value,
      startTime: startInput.value,
      endTime: endInput.value,
      mustPlayIds: ids,
      simulateClosure: closureBox.checked
    };

    try {
      lastRequest = reqBody;
      selectedNodeId = null;
      response = await requestJson("/api/v1/route-recommendations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(reqBody)
      });
      modes.hidden = false;
      render("relaxed");
      const okModes = (response.routes || []).filter((r) => r.status === "OK");
      if (okModes.length === 2) {
        setFeedback("Routes ready! Switch between Relaxed and Full modes to compare.", "success");
      } else if (okModes.length === 1) {
        const okName = MODE_META[okModes[0].mode]?.label || okModes[0].mode;
        setFeedback(`Only ${okName} mode found a feasible route under current constraints.`, "success");
      } else {
        setFeedback("No feasible route found. Review the itinerary panel for details.", "error");
      }
      if (window.innerWidth < 870) {
        byId("itinerary").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    } catch (error) {
      response = null;
      lastRequest = null;
      selectedNodeId = null;
      modes.hidden = true;
      render("relaxed");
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
        projectNodes.set(node.nodeId, node);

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