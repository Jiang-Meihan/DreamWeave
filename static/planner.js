(() => {
  const byId = (id) => document.getElementById(id);
  const form = byId("plan-form");
  const visitDateInput = byId("visit-date");
  const dayTypeBadgeEl = byId("day-type-badge");
  const startInput = byId("start");
  const endInput = byId("end");
  const zoneFilter = byId("zone-filter");
  const closureBox = byId("closure");
  const submit = byId("submit");
  const resetBtn = byId("reset-btn");
  const modes = byId("modes");
  const modeBannerEl = byId("mode-banner");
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
  const mapBgBtn = byId("map-bg-btn");
  const mapZoomBtn = byId("map-zoom-btn");
  const mapContainerEl = byId("map");

  const MODE_META = {
    full: {
      label: "Full Mode",
      accent: "#2563eb",
      description: "Fit as many attractions as possible into your visit. Total visiting time guides the choice among routes with the same number of stops."
    },
    relaxed: {
      label: "Relaxed Mode",
      accent: "#0f766e",
      description: "The planner first fits as many stops as possible within the comfort rules. Waiting plus walking is the time measure for routes with the same number of stops."
    }
  };

  let mapData;
  let defaultVisitDate = "";
  let currentDayInfo = null;
  let dayTypeRequestId = 0;
  let response = null;
  let lastRequest = null;
  let activeRouteRequest = null;
  let activeMode = "full";
  let selectedNodeId = null;
  let showMapBackground = true;

  const worker = new Worker("./planner-worker.js?v=ef4efb9");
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
      const res = await fetch("./park_map.json?v=ef4efb9");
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

  function setRouteLoading(loading) {
    submit.disabled = loading;
    submit.textContent = loading ? "Generating…" : "Generate Route";
  }

  function parseClockMinutes(value) {
    const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(String(value || "").trim());
    if (!match) return null;
    return Number(match[1]) * 60 + Number(match[2]);
  }

  function getChosenFormMode() {
    const checked = form.querySelector('input[name="visitingMode"]:checked');
    return checked?.value === "relaxed" ? "relaxed" : "full";
  }

  function syncModeCards() {
    const chosen = getChosenFormMode();
    for (const card of form.querySelectorAll("[data-mode-card]")) {
      card.classList.toggle("is-selected", card.dataset.modeCard === chosen);
    }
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
    visitDateInput.classList.remove("is-invalid");
    startInput.classList.remove("is-invalid");
    endInput.classList.remove("is-invalid");
    mustFieldset.classList.remove("is-invalid");
    timeErrorEl.textContent = "";
    timeErrorEl.hidden = true;
    selectionErrorEl.textContent = "";
    selectionErrorEl.hidden = true;
  }

  function renderDayTypeBadge(info) {
    currentDayInfo = info;
    dayTypeBadgeEl.textContent = info.dayTypeLabel;
    dayTypeBadgeEl.className = "day-type-badge";
    if (info.dayType === "public_holiday") {
      dayTypeBadgeEl.classList.add("is-holiday");
    } else if (info.dayType === "weekend") {
      dayTypeBadgeEl.classList.add("is-weekend");
    }
  }

  async function refreshDayType(dateValue) {
    const requestId = ++dayTypeRequestId;
    try {
      const qs = dateValue ? `?date=${encodeURIComponent(dateValue)}` : "";
      const info = await requestJson(`/api/v1/day-type${qs}`);
      if (requestId !== dayTypeRequestId) return;
      if (!visitDateInput.value) {
        visitDateInput.value = info.visitDate;
      }
      if (!defaultVisitDate) {
        defaultVisitDate = info.visitDate;
      }
      renderDayTypeBadge(info);
    } catch (err) {
      if (requestId !== dayTypeRequestId) return;
      dayTypeBadgeEl.textContent = "Invalid date";
      dayTypeBadgeEl.className = "day-type-badge is-holiday";
    }
  }

  function updateDurationHint() {
    const s = parseClockMinutes(startInput.value);
    const e = parseClockMinutes(endInput.value);
    document.querySelectorAll(".preset-btn").forEach((btn) => {
      const matched = btn.dataset.start === startInput.value && btn.dataset.end === endInput.value;
      btn.classList.toggle("active", matched);
    });
    if (s === null || e === null) {
      durationHintEl.textContent = "Enter valid start and end times within 10:00–20:00.";
      return;
    }
    const diff = e - s;
    if (diff <= 0) {
      durationHintEl.textContent = "End time must be later than start time.";
      return;
    }
    const hrs = Math.floor(diff / 60);
    const mins = diff % 60;
    const hrText = mins ? `${hrs} hr ${mins} min` : `${hrs} hr`;
    durationHintEl.textContent = `Available visiting window: ${hrText} (${diff} min)`;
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

    if (!/^\d{4}-\d{2}-\d{2}$/.test(visitDateInput.value)) {
      visitDateInput.classList.add("is-invalid");
      timeErrorEl.textContent = "Please choose a valid visit date (YYYY-MM-DD).";
      timeErrorEl.hidden = false;
      valid = false;
    } else if (visitDateInput.validity.rangeUnderflow || visitDateInput.validity.rangeOverflow) {
      visitDateInput.classList.add("is-invalid");
      timeErrorEl.textContent = `Choose a visit date from ${visitDateInput.min} through ${visitDateInput.max}.`;
      timeErrorEl.hidden = false;
      valid = false;
    }

    const s = parseClockMinutes(startInput.value);
    const e = parseClockMinutes(endInput.value);
    if (s === null || e === null) {
      timeErrorEl.textContent = "Please enter start and end times in HH:MM format.";
      timeErrorEl.hidden = false;
      startInput.classList.add("is-invalid");
      endInput.classList.add("is-invalid");
      valid = false;
    } else if (s < 600 || e > 1200 || s >= e) {
      timeErrorEl.textContent = "Start and end times must be within 10:00–20:00, with start earlier than end.";
      timeErrorEl.hidden = false;
      startInput.classList.add("is-invalid");
      endInput.classList.add("is-invalid");
      valid = false;
    }

    const ids = getSelectedIds();
    if (!ids.length) {
      selectionErrorEl.textContent = "Please select at least one must-play attraction or show.";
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
    orderItem.append(badge, document.createTextNode("Route order"));
    mapLegendEl.append(orderItem);

    const reqItem = document.createElement("span");
    reqItem.className = "legend-item";
    reqItem.innerHTML = '<span class="legend-pin is-req"></span>Required';
    mapLegendEl.append(reqItem);

    const addItem = document.createElement("span");
    addItem.className = "legend-item";
    addItem.innerHTML = '<span class="legend-pin is-add"></span>Additional';
    mapLegendEl.append(addItem);

    const showItem = document.createElement("span");
    showItem.className = "legend-item";
    showItem.innerHTML = '<span class="legend-star">★</span>Show';
    mapLegendEl.append(showItem);

    const closedItem = document.createElement("span");
    closedItem.className = "legend-item";
    closedItem.innerHTML = '<span class="legend-closed-box"></span>Closed';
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
      if (stopInfo) {
        const reqPill = document.createElement("span");
        reqPill.className = stopInfo.isRequired ? "detail-pill is-req" : "detail-pill is-add";
        reqPill.textContent = stopInfo.isRequired ? "Required Attraction" : "Additional Attraction";
        tags.append(reqPill);
      }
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
      body.textContent = "Temporarily unavailable under the simulated ride closure scenario.";
    } else if (stopInfo) {
      const restPart = stopInfo.restMinutes > 0
        ? `Rest ${stopInfo.restMinutes}m (${stopInfo.restStartTime}–${stopInfo.restEndTime}) · `
        : "";
      body.textContent =
        `Stop #${stopInfo.stopOrder} · ${restPart}` +
        `Walk ${stopInfo.walkMinutes}m (${stopInfo.walkStartTime}–${stopInfo.walkEndTime}) · ` +
        `Wait ${stopInfo.waitMinutes}m (${stopInfo.arrivalTime}–${stopInfo.startTime}) · ` +
        `Experience ${stopInfo.experienceMinutes}m (${stopInfo.startTime}–${stopInfo.departureTime})`;
    } else if (node.nodeType !== "PUBLIC") {
      body.textContent = `Not in current itinerary · Typical ${isShow ? "show" : "ride"} duration: ${node.rideDurationMinutes || 0} min.`;
    } else {
      body.textContent = "All routes start from the Main Entrance at your selected start time.";
    }
    nodeDetailEl.append(body);

    if (isShow && Array.isArray(node.showtimes) && node.showtimes.length) {
      const showRow = document.createElement("div");
      showRow.className = "node-detail-showtimes";
      const timesText = node.showtimes.map((st) => `${st.startTime}–${st.endTime}`).join(" · ");
      showRow.textContent = `Showtimes: ${timesText} (arrive ≥ ${node.arrivalBufferMinutes || 10} min before start)`;
      nodeDetailEl.append(showRow);
    }
  }

  function updateModeTabs() {
    const routes = response?.routes || [];
    for (const modeKey of ["full", "relaxed"]) {
      const btn = modes.querySelector(`[data-mode="${modeKey}"]`);
      const metaEl = modes.querySelector(`[data-mode-meta="${modeKey}"]`);
      const r = routes.find((item) => item.mode === modeKey);
      if (!btn || !metaEl) continue;
      btn.classList.remove("is-unavailable");
      if (!r) {
        metaEl.textContent = modeKey === "full" ? "Most attractions" : "Waiting + walking";
      } else if (r.status === "OK") {
        // Strictly display backend-evaluated primary indicators per mode
        if (modeKey === "full") {
          metaEl.textContent = `${r.totalAttractions} attractions`;
        } else {
          metaEl.textContent = `${r.totalWaitingAndWalkingMinutes} min waiting + walking`;
        }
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

    if (response.visitDate) addBadge(response.visitDate);
    if (response.dayTypeLabel) {
      addBadge(response.dayTypeLabel, response.dayType === "public_holiday" ? "is-holiday" : "");
    }
    if (response.simulateClosure) addBadge("Closure Simulated", "is-warn");
  }

  function render(mode) {
    if (mode && MODE_META[mode]) {
      activeMode = mode;
    }
    const modeCfg = MODE_META[activeMode] || MODE_META.full;
    if (resultPanel) {
      resultPanel.dataset.activeMode = activeMode;
    }

    const route = response?.routes?.find((item) => item.mode === activeMode) || null;
    const otherMode = activeMode === "full" ? "relaxed" : "full";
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

    if (response) {
      modeBannerEl.hidden = false;
      modeBannerEl.replaceChildren();
      const strong = document.createElement("strong");
      strong.textContent = `${modeCfg.label}: `;
      modeBannerEl.append(strong, document.createTextNode(modeCfg.description));
    } else {
      modeBannerEl.hidden = true;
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
      summary.textContent = `Required attraction(s) closed under simulated closure: ${closedNames.join(", ")}`;
      routeAlertEl.hidden = false;
      routeAlertEl.classList.add("is-danger");

      const title = document.createElement("strong");
      title.textContent = "Required attraction unavailable under simulated closure";
      const desc = document.createElement("p");
      desc.textContent = "Both Full Mode and Relaxed Mode require completing all selected must-play attractions. Uncheck the closed attraction or disable simulated closure to replan.";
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
      summary.textContent = `No feasible ${modeCfg.label} route found under the current time window and constraints.`;
      routeAlertEl.hidden = false;
      routeAlertEl.classList.add("is-warning");

      const title = document.createElement("strong");
      title.textContent = `No Feasible ${modeCfg.label} Route Found`;
      const desc = document.createElement("p");
      desc.textContent =
        activeMode === "relaxed"
          ? "Relaxed Mode enforces at least 15 minutes of rest between consecutive activities and a 20-minute predicted wait cap on optional attractions. Try switching to Full Mode, extending your visit window, or reducing must-play selections."
          : "All required attractions could not be completed within your available visiting time, operating hours, and show schedules. Try extending your visiting window or reducing must-play selections.";
      routeAlertEl.append(title, desc);

      if (otherRoute?.status === "OK") {
        const switchBtn = document.createElement("button");
        switchBtn.type = "button";
        switchBtn.className = "alert-switch-btn";
        const otherCfg = MODE_META[otherMode];
        const otherPrimary = otherMode === "full"
          ? `${otherRoute.totalAttractions} attractions · ${otherRoute.totalVisitingMinutes} min total`
          : `${otherRoute.totalAttractions} attractions · ${otherRoute.totalWaitingAndWalkingMinutes} min wait+walk`;
        switchBtn.textContent = `Switch to ${otherCfg.label} (${otherPrimary}) →`;
        switchBtn.addEventListener("click", () => {
          selectedNodeId = null;
          render(otherMode);
        });
        routeAlertEl.append(switchBtn);
      }
    } else if (route?.status === "OK") {
      // ALL metrics below are read directly from backend route evaluation JSON — zero frontend math
      const stops = route.stops || [];
      summary.textContent =
        activeMode === "full"
          ? `Full Mode: ${route.totalAttractions} attractions · ${route.totalVisitingMinutes} min total visiting time`
          : `Relaxed Mode: ${route.totalAttractions} attractions · ${route.totalWaitingAndWalkingMinutes} min waiting and walking`;

      kpiStripEl.hidden = false;

      const primaryHeading = document.createElement("div");
      primaryHeading.className = "kpi-section-label";
      primaryHeading.textContent = `${modeCfg.label} · Primary Result Indicators`;

      const primaryGrid = document.createElement("div");
      primaryGrid.className = "primary-kpi-grid";

      const makePrimaryCard = (value, label, sub) => {
        const card = document.createElement("div");
        card.className = "primary-kpi-card";
        const v = document.createElement("div");
        v.className = "primary-kpi-value";
        v.textContent = value;
        const l = document.createElement("div");
        l.className = "primary-kpi-label";
        l.textContent = label;
        const s = document.createElement("div");
        s.className = "primary-kpi-sub";
        s.textContent = sub;
        card.append(v, l, s);
        return card;
      };

      if (activeMode === "full") {
        primaryGrid.append(
          makePrimaryCard(
            `${route.totalAttractions}`,
            "Total Number of Attractions",
            `${route.requiredCompleted} required + ${route.additionalAttractions} additional`
          )
        );
      } else {
        primaryGrid.append(
          makePrimaryCard(
            `${route.totalWaitingAndWalkingMinutes} min`,
            "Total Waiting and Walking Time",
            `Wait ${route.totalWaitingMinutes} min + Walk ${route.totalWalkingMinutes} min`
          )
        );
      }

      const suppHeading = document.createElement("div");
      suppHeading.className = "kpi-section-label";
      suppHeading.textContent = "Route Details";

      const suppGrid = document.createElement("div");
      suppGrid.className = "supp-grid";

      const suppItems = [
        ...(activeMode === "full"
          ? [["Total Visiting Time", `${route.totalVisitingMinutes} min`]]
          : [["Total Number of Attractions", route.totalAttractions]]),
        ["Required Completed", `${route.requiredCompleted} / ${route.requiredTotal}`],
        ["Additional Included", `${route.additionalAttractions}`],
        ["Total Waiting Time", `${route.totalWaitingMinutes} min`],
        ["Total Walking Time", `${route.totalWalkingMinutes} min`],
        ["Total Experience Time", `${route.totalExperienceMinutes} min`],
        ["Total Rest Time", `${route.totalRestMinutes} min`],
        ["Estimated Finish Time", `${route.estimatedFinishTime}`],
        ["Remaining Available Time", `${route.remainingAvailableMinutes} min`]
      ];

      if (Number.isInteger(route.zoneReentries)) {
        suppItems.push(["Returns to Earlier Zones", route.zoneReentries]);
      }

      for (const [label, value] of suppItems) {
        const card = document.createElement("div");
        card.className = "supp-card";
        const l = document.createElement("div");
        l.className = "supp-label";
        l.textContent = label;
        const v = document.createElement("div");
        v.className = "supp-value";
        v.textContent = value;
        card.append(l, v);
        suppGrid.append(card);
      }

      kpiStripEl.append(primaryHeading, primaryGrid, suppHeading, suppGrid);

      // Render Visit Order Breadcrumb Bar
      orderStripEl.hidden = false;
      const prefix = document.createElement("span");
      prefix.className = "order-prefix";
      prefix.textContent = "Visit Sequence:";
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
        chip.className = "order-chip";
        if (selectedNodeId === s.attractionId) chip.classList.add("is-selected");
        const stopNode = projectNodes.get(s.attractionId);
        const zoneMeta = stopNode ? window.ParkMapRenderer.getZoneMeta(mapData, stopNode.zoneId) : null;
        const isShowStop = s.nodeType === "SHOW" || stopNode?.nodeType === "SHOW";
        const num = document.createElement("span");
        num.className = "order-num";
        if (zoneMeta && selectedNodeId !== s.attractionId) {
          num.style.background = zoneMeta.color;
        }
        num.textContent = String(s.stopOrder);
        chip.append(
          num,
          document.createTextNode((isShowStop ? "★ " : "") + (s.nameEn || projectNames.get(s.attractionId) || s.attractionId))
        );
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
      showBackground: showMapBackground,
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
    stopsTitleEl.textContent = `Route Timeline (${route.totalAttractions} ${route.totalAttractions === 1 ? "Attraction" : "Attractions"})`;
    originBannerEl.hidden = false;
    originBannerEl.textContent = `${response.startTime} · Depart from Main Entrance → Estimated Finish ${route.estimatedFinishTime} (${route.remainingAvailableMinutes} min remaining)`;

    const visitedZones = new Set();
    let previousZone = null;
    for (const stop of stops) {
      const node = projectNodes.get(stop.attractionId);
      const isShow = stop.nodeType === "SHOW" || node?.nodeType === "SHOW";
      const zoneLabel = node ? window.ParkMapRenderer.getZoneLabel(mapData, node) : "";
      const ipMeta = node ? window.ParkMapRenderer.getIpMeta(mapData, node.ipId, node.zoneId) : null;

      const wrapper = document.createElement("li");
      wrapper.className = "timeline-step";

      // Explicit Transition Periods: Scheduled Rest Period (if > 0) + Walking Period
      const transition = document.createElement("div");
      transition.className = "transition-strip";

      if (node?.zoneId && node.zoneId !== previousZone) {
        const zonePill = document.createElement("span");
        zonePill.className = "period-pill is-zone";
        const action = visitedZones.has(node.zoneId) ? "Return to" : "Enter";
        zonePill.textContent = `${action} ${zoneLabel}`;
        transition.append(zonePill);
        visitedZones.add(node.zoneId);
        previousZone = node.zoneId;
      }

      if (stop.restMinutes > 0) {
        const restPill = document.createElement("span");
        restPill.className = "period-pill is-rest";
        restPill.textContent = `Scheduled Rest · ${stop.restMinutes} min (${stop.restStartTime} → ${stop.restEndTime})`;
        transition.append(restPill);
      }

      const walkPill = document.createElement("span");
      walkPill.className = "period-pill is-walk";
      walkPill.textContent = `Walking · ${stop.walkMinutes} min (${stop.walkStartTime} → ${stop.walkEndTime})`;
      transition.append(walkPill);
      wrapper.append(transition);

      // Stop Card distinguishing Required vs Additional + Waiting vs Experience Periods
      const card = document.createElement("div");
      card.className = "stop-card";
      card.classList.add(stop.isRequired ? "is-required-stop" : "is-additional-stop");
      if (selectedNodeId === stop.attractionId) card.classList.add("is-selected");
      card.dataset.stopOrder = String(stop.stopOrder);
      card.setAttribute("role", "button");
      card.setAttribute("tabindex", "0");

      const topRow = document.createElement("div");
      topRow.className = "stop-card-top";

      const titleGroup = document.createElement("div");
      titleGroup.className = "stop-title-group";
      const name = document.createElement("strong");
      name.className = "stop-name";
      name.textContent = stop.nameEn || projectNames.get(stop.attractionId) || stop.attractionId;

      const badgeRow = document.createElement("div");
      badgeRow.className = "stop-badges";

      const reqTag = document.createElement("span");
      reqTag.className = stop.isRequired ? "stop-tag is-required" : "stop-tag is-additional";
      reqTag.textContent = stop.isRequired ? "Required" : "Additional";
      badgeRow.append(reqTag);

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
      titleGroup.append(name, badgeRow);

      const timePill = document.createElement("span");
      timePill.className = "stop-time-pill";
      timePill.textContent = `${stop.arrivalTime} → ${stop.departureTime}`;
      topRow.append(titleGroup, timePill);

      card.append(topRow);

      if (isShow && stop.startTime) {
        const showNote = document.createElement("div");
        showNote.className = "stop-show-note";
        showNote.textContent = `Scheduled Showtime: ${stop.startTime}–${stop.departureTime} (arrive by ${stop.arrivalTime})`;
        card.append(showNote);
      }

      // Explicit Waiting Period & Experience Period Boxes
      const periods = document.createElement("div");
      periods.className = "stop-periods-grid";

      const makePeriodBox = (cls, label, durationMin, clockSpan) => {
        const box = document.createElement("div");
        box.className = `stop-period-box ${cls}`;
        const hd = document.createElement("div");
        hd.className = "stop-period-head";
        const l = document.createElement("span");
        l.textContent = label;
        const d = document.createElement("span");
        d.textContent = `${durationMin} min`;
        hd.append(l, d);
        const clk = document.createElement("div");
        clk.className = "stop-period-clock";
        clk.textContent = clockSpan;
        box.append(hd, clk);
        return box;
      };

      periods.append(
        makePeriodBox(
          "is-wait",
          isShow ? "Pre-Show Waiting Period" : "Waiting Period",
          stop.waitMinutes,
          `${stop.arrivalTime} → ${stop.startTime}`
        ),
        makePeriodBox(
          "is-experience",
          isShow ? "Show Experience Period" : "Experience Period",
          stop.experienceMinutes,
          `${stop.startTime} → ${stop.departureTime}`
        )
      );

      card.append(periods);

      const toggleStop = () => {
        selectedNodeId = selectedNodeId === stop.attractionId ? null : stop.attractionId;
        render(activeMode);
      };
      card.addEventListener("click", toggleStop);
      card.addEventListener("keydown", (evt) => {
        if (evt.key === "Enter" || evt.key === " ") {
          evt.preventDefault();
          toggleStop();
        }
      });

      wrapper.append(card);
      list.append(wrapper);
    }
  }

  // Event listeners
  visitDateInput.addEventListener("change", () => {
    clearValidationErrors();
    if (visitDateInput.value) {
      refreshDayType(visitDateInput.value);
    }
  });

  zoneFilter.addEventListener("change", (event) => {
    const zoneId = event.target.value;
    for (const item of byId("attractions").children) {
      item.hidden = !!zoneId && item.dataset.zone !== zoneId;
    }
  });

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

  form.querySelectorAll('input[name="visitingMode"]').forEach((radio) => {
    radio.addEventListener("change", syncModeCards);
  });

  resetBtn.addEventListener("click", () => {
    activeRouteRequest?.abort();
    activeRouteRequest = null;
    setRouteLoading(false);
    if (defaultVisitDate) {
      visitDateInput.value = defaultVisitDate;
      refreshDayType(defaultVisitDate);
    }
    startInput.value = "10:00";
    endInput.value = "16:00";
    zoneFilter.value = "";
    closureBox.checked = false;
    const fullRadio = form.querySelector('input[name="visitingMode"][value="full"]');
    if (fullRadio) fullRadio.checked = true;
    syncModeCards();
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
    render("full");
  });

  if (mapBgBtn) {
    mapBgBtn.addEventListener("click", () => {
      showMapBackground = !showMapBackground;
      mapBgBtn.setAttribute("aria-pressed", String(showMapBackground));
      mapBgBtn.textContent = showMapBackground ? "Map Art: On" : "Map Art: Off";
      if (mapData) render(activeMode);
    });
  }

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
    if (activeRouteRequest) return;
    const ids = validateInputs();
    if (!ids) {
      setFeedback("Please fix the highlighted fields before generating your route.", "error");
      return;
    }

    const chosenMode = getChosenFormMode();
    const request = new AbortController();
    activeRouteRequest = request;
    setRouteLoading(true);
    setFeedback("Generating routes for Full Mode and Relaxed Mode…", "loading");

    const reqBody = {
      visitDate: visitDateInput.value,
      startTime: startInput.value,
      endTime: endInput.value,
      mode: chosenMode,
      mustPlayIds: ids,
      simulateClosure: closureBox.checked
    };

    try {
      const result = await requestJson("/api/v1/route-recommendations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(reqBody),
        signal: request.signal
      });
      if (activeRouteRequest !== request) return;
      response = result;
      lastRequest = reqBody;
      selectedNodeId = null;
      modes.hidden = false;
      render(response.selectedMode || chosenMode);
      const okModes = (response.routes || []).filter((r) => r.status === "OK");
      if (okModes.length === 2) {
        setFeedback(`Route ready for ${response.visitDate} (${response.dayTypeLabel}). Switch tabs anytime to compare Full and Relaxed modes.`, "success");
      } else if (okModes.length === 1) {
        const okName = MODE_META[okModes[0].mode]?.label || okModes[0].mode;
        setFeedback(`Only ${okName} found a feasible itinerary under the current constraints.`, "success");
      } else {
        setFeedback("No feasible route found. Review the alert details in the result panel.", "error");
      }
      if (window.innerWidth < 900) {
        byId("itinerary").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    } catch (error) {
      if (activeRouteRequest !== request) return;
      response = null;
      lastRequest = null;
      selectedNodeId = null;
      modes.hidden = true;
      render(chosenMode);
      setFeedback(error.message, "error");
    } finally {
      if (activeRouteRequest === request) {
        activeRouteRequest = null;
        setRouteLoading(false);
      }
    }
  });

  async function load() {
    updateDurationHint();
    syncModeCards();
    await refreshDayType("");

    try {
      mapData = await requestJson("/api/v1/map");
      for (const zone of mapData.zones || []) {
        zoneFilter.add(new Option(zone.nameEn || zone.zoneId, zone.zoneId));
      }

      const list = byId("attractions");
      for (const node of mapData.nodes || []) {
        if (!["ATTRACTION", "SHOW"].includes(node.nodeType)) continue;
        projectNames.set(node.nodeId, node.nameEn);
        projectNodes.set(node.nodeId, node);

        const label = document.createElement("label");
        label.className = "choice-item";
        label.dataset.zone = node.zoneId || "";
        label.dataset.ip = node.ipId || "";

        const box = document.createElement("input");
        box.type = "checkbox";
        box.name = "attraction";
        box.value = node.nodeId;
        box.addEventListener("change", () => {
          clearValidationErrors();
          syncSelectedUI();
        });

        const textWrap = document.createElement("div");
        textWrap.className = "choice-text";

        const titleSpan = document.createElement("span");
        titleSpan.className = "choice-title";
        titleSpan.textContent = node.nodeType === "SHOW" ? `★ ${node.nameEn}` : node.nameEn;

        const zoneName = window.ParkMapRenderer.getZoneLabel(mapData, node);
        const typeLabel = node.nodeType === "SHOW" ? "Scheduled Show" : "Ride";
        const metaSpan = document.createElement("span");
        metaSpan.className = "choice-meta";
        metaSpan.textContent = `${zoneName} · ${typeLabel} · ${node.rideDurationMinutes || 0} min`;

        textWrap.append(titleSpan, metaSpan);
        label.append(box, textWrap);
        list.append(label);
      }

      syncSelectedUI();
      render("full");
    } catch (error) {
      setFeedback(error.message, "error");
    }
  }

  load();
})();
