/**
 * 6 号｜路线结果页与地图核心控制模块（第 1–3 阶段完成版，完全对齐仓库内 1/2/4/5/9 号交付）
 * 对接规范：
 *   - 1 号 Flask API v0.4: GET /api/v1/map & POST /api/v1/route-recommendations
 *   - 2 号搜索模块输出: SHORTEST_TIME / LOWEST_CROWD / MOST_ATTRACTIONS（兼容省略 crowdIndex）
 *   - 4 号地图与演出数据: park_map.json / mini_map.json / plaza_shows.json
 *   - 5 号交接契约: { requestPayload, apiResponse, mapData, onBackToEdit }
 *   - 9 号官方文案: Member9_UI_Content.json（facilityDescriptions + uiMessages）
 */
(function (global) {
  const STRATEGY_CONFIG = {
    SHORTEST_TIME: {
      key: "SHORTEST_TIME",
      shortName: "省时",
      fullName: "省时优先（总用时最短）",
      desc: "比较步行 + 排队 + 游玩的总耗时",
      color: "#2563eb",
      bg: "#eff6ff",
      primaryMetric: "time"
    },
    LOWEST_CROWD: {
      key: "LOWEST_CROWD",
      shortName: "避拥挤",
      fullName: "避拥挤优先（平均拥挤度最低）",
      desc: "比较预计到达各设施时的平均拥挤指数",
      color: "#059669",
      bg: "#ecfdf5",
      primaryMetric: "crowd"
    },
    MOST_ATTRACTIONS: {
      key: "MOST_ATTRACTIONS",
      shortName: "多玩",
      fullName: "多玩优先（完成项目最多）",
      desc: "在时间预算内尽量多安排匹配偏好与必玩项目",
      color: "#ea580c",
      bg: "#fff7ed",
      primaryMetric: "count"
    }
  };

  const STRATEGY_ORDER = ["SHORTEST_TIME", "LOWEST_CROWD", "MOST_ATTRACTIONS"];

  function fmtTime(isoStr) {
    if (!isoStr || String(isoStr).length < 16) return "--:--";
    return String(isoStr).slice(11, 16);
  }

  function fmtDateTime(isoStr) {
    if (!isoStr) return "模拟数据（未提供时间戳）";
    const s = String(isoStr);
    if (s.length < 16) return s;
    return s.slice(0, 10) + " " + s.slice(11, 16);
  }

  function sumStops(stops) {
    return (stops || []).reduce(
      (acc, s) => {
        acc.walk += Number(s.walkMinutes || 0);
        acc.wait += Number(s.waitMinutes || 0);
        acc.ride += Number(s.rideMinutes || 0);
        if (typeof s.crowdIndex === "number") {
          acc.crowdSum += s.crowdIndex;
          acc.crowdCount += 1;
        }
        return acc;
      },
      { walk: 0, wait: 0, ride: 0, crowdSum: 0, crowdCount: 0 }
    );
  }

  function getRouteAvgCrowd(route) {
    if (!route) return null;
    if (typeof route.avgCrowdIndex === "number") {
      return Math.round(route.avgCrowdIndex);
    }
    const totals = sumStops(route.stops || []);
    if (totals.crowdCount > 0) {
      return Math.round(totals.crowdSum / totals.crowdCount);
    }
    return null;
  }

  function getNodeName(mapData, nodeId) {
    const node = ((mapData && mapData.nodes) || []).find((n) => n.nodeId === nodeId);
    if (!node) return nodeId;
    return node.nameZh ? `${node.nameEn}（${node.nameZh}）` : node.nameEn;
  }

  function getNodeShortZh(mapData, nodeId) {
    const node = ((mapData && mapData.nodes) || []).find((n) => n.nodeId === nodeId);
    return node ? node.nameZh || node.nameEn : nodeId;
  }

  function getFacilityDesc(uiContent, attractionDescriptions, attractionId) {
    // 1. 优先读取 9 号官方 Member9_UI_Content.json 格式
    const fac = uiContent && uiContent.facilityDescriptions && uiContent.facilityDescriptions[attractionId];
    if (fac) {
      if (typeof fac === "string") return fac;
      if (typeof fac.description === "string") return fac.description;
    }
    // 2. 兼容字符串字典传入
    if (attractionDescriptions && attractionDescriptions[attractionId]) {
      const v = attractionDescriptions[attractionId];
      return typeof v === "string" ? v : v.description || "";
    }
    return "";
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // 自动解包 1 号 examples/*.response.json 中的 { status, body } 结构
  function normalizeApiResponse(rawResp, explicitStatus) {
    if (rawResp && typeof rawResp === "object" && "status" in rawResp && "body" in rawResp) {
      return {
        httpStatus: explicitStatus || rawResp.status || 200,
        body: rawResp.body || {}
      };
    }
    return {
      httpStatus: explicitStatus || 200,
      body: rawResp || { routes: [], warnings: [] }
    };
  }

  /**
   * 从 1 号 Flask 后端读取当前地图：GET /api/v1/map
   */
  async function fetchMapFromBackend(mapUrl = "/api/v1/map") {
    const res = await fetch(mapUrl, { method: "GET" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  }

  /**
   * 调用 1 号 Flask 后端推荐接口：POST /api/v1/route-recommendations
   */
  async function fetchFromBackend(apiUrl = "/api/v1/route-recommendations", requestPayload) {
    const res = await fetch(apiUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestPayload)
    });
    const data = await res.json().catch(() => ({}));
    return { status: res.status, data };
  }

  /**
   * 挂载 6 号路线结果页与园区地图组件
   * 兼容 5 号交接契约：{ requestPayload, apiResponse, mapData, plazaShows, uiContent, attractionDescriptions, onBackToEdit, httpStatus, scenarioLabel }
   */
  function mount(container, props) {
    const normalized = normalizeApiResponse(props.apiResponse, props.httpStatus);
    const state = {
      requestPayload: props.requestPayload || {},
      apiResponse: normalized.body,
      httpStatus: normalized.httpStatus,
      scenarioLabel: props.scenarioLabel || "",
      mapData: props.mapData || (window.PARK_MAPS && window.PARK_MAPS.park_map) || { nodes: [], edges: [] },
      plazaShows: props.plazaShows || (window.PLAZA_SHOWS && window.PLAZA_SHOWS.shows) || [],
      uiContent: props.uiContent || window.MEMBER9_UI_CONTENT || null,
      attractionDescriptions: props.attractionDescriptions || {},
      onBackToEdit:
        typeof props.onBackToEdit === "function"
          ? props.onBackToEdit
          : () => alert("将切回 5 号偏好输入页并保留上次已选条件（联调时由 5 号传入 onBackToEdit 回调）。"),
      activeStrategy: "SHORTEST_TIME",
      selectedNodeId: null
    };

    const initialRoutes = state.apiResponse.routes || [];
    if (initialRoutes.length > 0 && !initialRoutes.some((r) => r.strategy === "SHORTEST_TIME")) {
      state.activeStrategy = initialRoutes[0].strategy;
    }

    function getRouteByStrategy(strategy) {
      return (state.apiResponse.routes || []).find((r) => r.strategy === strategy) || null;
    }

    function getClosedIds() {
      const set = new Set();
      (state.apiResponse.warnings || []).forEach((w) => {
        if ((w.code === "ATTRACTION_CLOSED" || w.code === "MUST_PLAY_CLOSED") && w.attractionId) {
          set.add(w.attractionId);
        }
      });
      return set;
    }

    function applyTheme(strategyKey) {
      const cfg = STRATEGY_CONFIG[strategyKey] || STRATEGY_CONFIG.SHORTEST_TIME;
      container.style.setProperty("--accent", cfg.color);
      container.style.setProperty("--accent-bg", cfg.bg);
    }

    function renderPopoverContent(targetEl, node, stopInfo, closedIds) {
      const ip = window.ParkMapRenderer.getIpMeta(state.mapData, node.ipId);
      const zoneLabel = window.ParkMapRenderer.getZoneLabel(state.mapData, node);
      const desc = getFacilityDesc(state.uiContent, state.attractionDescriptions, node.nodeId);
      const isClosed = closedIds.has(node.nodeId);
      let detailLine = "";
      if (isClosed) {
        detailLine = `<div style="color:#dc2626;font-weight:700;">✖ 该设施在当前游玩窗口内停运</div>`;
      } else if (stopInfo) {
        detailLine = `<div><strong>第 ${stopInfo.stopOrder} 站</strong>｜${fmtTime(stopInfo.arrivalTime)} 到达 → ${fmtTime(stopInfo.departureTime)} 离开｜步行 ${stopInfo.walkMinutes}m · 排队 ${stopInfo.waitMinutes}m · 游玩 ${stopInfo.rideMinutes}m${typeof stopInfo.crowdIndex === "number" ? ` · 拥挤度 ${stopInfo.crowdIndex}` : ""}</div>`;
      } else if (node.nodeType === "ATTRACTION") {
        detailLine = `<div>未在当前路线中｜固定游玩时长 ${node.rideDurationMinutes || 0} 分钟${zoneLabel ? ` · ${escapeHtml(zoneLabel)}` : ""}</div>`;
      } else {
        detailLine = `<div>园区公共节点${zoneLabel ? `（${escapeHtml(zoneLabel)}）` : ""}</div>`;
      }

      targetEl.innerHTML = `
        <div class="popover-head">
          <span class="popover-title">${escapeHtml(node.nameEn || node.nodeId)}（${escapeHtml(node.nameZh || "")}）${ip.nameZh ? ` · ${escapeHtml(ip.nameZh)}` : ""}</span>
          <button class="popover-close" id="btn-close-popover" aria-label="关闭">✕</button>
        </div>
        ${detailLine}
        ${desc ? `<div class="popover-desc">${escapeHtml(desc)}</div>` : ""}
      `;
      targetEl.classList.remove("hidden");
      targetEl.querySelector("#btn-close-popover").addEventListener("click", () => {
        state.selectedNodeId = null;
        render();
      });
    }

    function render() {
      const req = state.requestPayload;
      const resp = state.apiResponse;
      const mapData = state.mapData;
      const uiMsgs = (state.uiContent && state.uiContent.uiMessages) || {};
      const closedIds = getClosedIds();
      const warnings = resp.warnings || [];
      const allRoutes = resp.routes || [];
      const activeRoute = getRouteByStrategy(state.activeStrategy);
      const activeCfg = STRATEGY_CONFIG[state.activeStrategy] || STRATEGY_CONFIG.SHORTEST_TIME;

      applyTheme(state.activeStrategy);

      const startNodeId = req.startNodeId || "entrance_main";
      const entryClock = fmtTime(req.entryTime);
      const budgetMin = req.timeBudgetMinutes || "--";
      const mustSet = new Set(req.mustPlayIds || []);
      const attractionCountOnMap = (mapData.nodes || []).filter((n) => n.nodeType === "ATTRACTION").length;

      const ipLabels = (req.preferredIpIds || []).map((id) => {
        const meta = window.ParkMapRenderer.getIpMeta(mapData, id);
        return meta.nameZh || id;
      });

      // 非 200 异常兜底（5 号主责，6 号保留兜底）
      if (state.httpStatus !== 200 || resp.error) {
        const err = resp.error || { code: "OPERATIONS_UNAVAILABLE", message: "服务暂不可用" };
        const is503 = state.httpStatus === 503 || err.code === "OPERATIONS_UNAVAILABLE";
        const title =
          err.code === "ENTRY_TIME_OUT_OF_RANGE"
            ? "入园时间或预算超出营业范围"
            : is503
            ? "运营数据暂时不可用"
            : "输入参数有误";
        const desc =
          err.code === "ENTRY_TIME_OUT_OF_RANGE"
            ? "入园时间加游玩预算超出当前支持的营业/预测范围（10:00–20:00），请调整入园时间或缩短预算。"
            : is503
            ? "实时/模拟运营数据暂时无法读取，请稍后重试。"
            : `请检查输入字段${err.field ? `（${escapeHtml(err.field)}）` : ""}：${escapeHtml(err.message)}`;

        container.innerHTML = `
          <div class="top-header">
            <div class="top-row">
              <button class="back-btn" id="btn-back">← 修改偏好</button>
              <span class="page-title">路线推荐结果</span>
              <span style="font-size:11px;color:#64748b;">HTTP ${state.httpStatus}</span>
            </div>
          </div>
          <div class="empty-state error-mode">
            <div class="empty-icon">${is503 ? "📡" : "⚠️"}</div>
            <div class="empty-title">${title}</div>
            <div class="empty-desc">${desc}</div>
            ${err.message ? `<div class="empty-desc-en">${escapeHtml(err.code)}: ${escapeHtml(err.message)}</div>` : ""}
            <div class="action-row">
              <button class="primary-btn" id="btn-empty-back">返回修改条件</button>
            </div>
          </div>
        `;
        container.querySelector("#btn-back").addEventListener("click", state.onBackToEdit);
        container.querySelector("#btn-empty-back").addEventListener("click", state.onBackToEdit);
        return;
      }

      const simTagHtml = resp.waitTimesSimulated
        ? `<span class="sim-badge">模拟排队数据</span>`
        : `<span class="sim-badge" style="background:#059669;">实时排队数据</span>`;
      const scenarioText = state.scenarioLabel ? ` · ${escapeHtml(state.scenarioLabel)}` : "";

      const skippedOptional = warnings.filter((w) => w.code === "ATTRACTION_CLOSED");
      const warningHtml =
        allRoutes.length > 0 && skippedOptional.length > 0
          ? `<div class="warning-banner">
               <span>⚠️</span>
               <div>
                 <div><strong>部分可选设施今日停运，已自动跳过：</strong>${skippedOptional
                   .map((w) => escapeHtml(getNodeName(mapData, w.attractionId)))
                   .join("、")}（地图已灰显标注）。</div>
                 ${uiMsgs.ATTRACTION_CLOSED ? `<div style="font-size:11px;opacity:0.85;margin-top:2px;">${escapeHtml(uiMsgs.ATTRACTION_CLOSED)}</div>` : ""}
               </div>
             </div>`
          : "";

      const headerHtml = `
        <header class="top-header">
          <div class="top-row">
            <button class="back-btn" id="btn-back">← 修改偏好</button>
            <h1 class="page-title">推荐游玩路线</h1>
            <span style="font-size:11px;color:#64748b;">${attractionCountOnMap} 设施地图</span>
          </div>
          <div class="sim-meta">
            <div class="sim-meta-top">
              <div>${simTagHtml}${scenarioText}</div>
              <div>更新：${escapeHtml(fmtDateTime(resp.waitTimesUpdatedAt))}</div>
            </div>
            ${resp.waitTimesSimulated && uiMsgs.SIMULATED_DATA ? `<div class="sim-note-en">${escapeHtml(uiMsgs.SIMULATED_DATA)}</div>` : ""}
          </div>
          <div class="query-chips">
            <span class="q-chip">起点 <strong>${escapeHtml(getNodeShortZh(mapData, startNodeId))}</strong></span>
            <span class="q-chip">入园 <strong>${escapeHtml(entryClock)}</strong></span>
            <span class="q-chip">预算 <strong>${escapeHtml(budgetMin)} 分钟</strong></span>
            ${ipLabels.length > 0 ? `<span class="q-chip">偏好 IP <strong>${escapeHtml(ipLabels.join(" / "))}</strong></span>` : ""}
            ${mustSet.size > 0 ? `<span class="q-chip">必玩 <strong>${mustSet.size} 项</strong></span>` : ""}
          </div>
        </header>
        ${warningHtml}
      `;

      // HTTP 200 但无可行路线
      if (allRoutes.length === 0) {
        const mustClosed = warnings.filter(
          (w) => w.code === "MUST_PLAY_CLOSED" || w.code === "ATTRACTION_CLOSED"
        );
        const hasClosedReason = mustClosed.length > 0;
        const emptyTitle = hasClosedReason
          ? "必玩/指定设施今日停运，暂无可行路线"
          : "当前时间预算内暂无可行路线";
        const emptyDesc = hasClosedReason
          ? "以下必须游玩的设施在本次游玩时间窗口内处于停运状态，系统不会擅自跳过必玩项。请取消该必玩项或更换其他项目后重新规划："
          : `在 ${budgetMin} 分钟时间预算及营业时段（10:00–20:00）内无法完成全部必玩/指定项目。建议适当增加时间预算、减少必玩项或调整入园时间。`;
        const enHint = hasClosedReason
          ? uiMsgs.MUST_PLAY_CLOSED || uiMsgs.NO_FEASIBLE_ROUTE || ""
          : uiMsgs.NO_FEASIBLE_ROUTE || "";

        container.innerHTML = `
          ${headerHtml}
          <section class="empty-state">
            <div class="empty-icon">${hasClosedReason ? "🚧" : "⏱️"}</div>
            <div class="empty-title">${emptyTitle}</div>
            <div class="empty-desc">${emptyDesc}</div>
            ${enHint ? `<div class="empty-desc-en">${escapeHtml(enHint)}</div>` : ""}
            ${
              hasClosedReason
                ? `<div class="closed-list">${mustClosed
                    .map(
                      (w) =>
                        `<span class="closed-chip">✖ ${escapeHtml(getNodeName(mapData, w.attractionId))}（停运）</span>`
                    )
                    .join("")}</div>`
                : ""
            }
            <div class="action-row">
              <button class="primary-btn" id="btn-empty-back">返回修改条件</button>
            </div>
          </section>
          <section class="card">
            <div class="section-head">
              <div class="section-title">🗺 园区设施状态总览</div>
              <span class="section-hint">灰色虚线框表示今日停运</span>
            </div>
            <div class="map-svg-wrap" id="park-map-canvas"></div>
          </section>
        `;

        container.querySelector("#btn-back").addEventListener("click", state.onBackToEdit);
        container.querySelector("#btn-empty-back").addEventListener("click", state.onBackToEdit);
        window.ParkMapRenderer.renderParkMap(container.querySelector("#park-map-canvas"), {
          mapData,
          startNodeId,
          stops: [],
          closedIds,
          accentColor: "#64748b",
          selectedNodeId: null
        });
        return;
      }

      // 正常有路线：「省时｜避拥挤｜多玩」三段式切换栏
      const switcherHtml = `
        <nav class="strategy-switcher" aria-label="推荐策略切换">
          ${STRATEGY_ORDER.map((sKey) => {
            const cfg = STRATEGY_CONFIG[sKey];
            const r = getRouteByStrategy(sKey);
            const isActive = sKey === state.activeStrategy;
            let metricText = "未启用";
            if (r) {
              if (sKey === "SHORTEST_TIME") {
                metricText = `${r.totalMinutes} 分钟`;
              } else if (sKey === "LOWEST_CROWD") {
                const c = getRouteAvgCrowd(r);
                metricText = c !== null ? `拥挤 ${c}` : `${r.totalMinutes} 分钟`;
              } else {
                metricText = `${(r.stops || []).length} 个项目`;
              }
            }
            return `
              <button
                class="seg-btn ${isActive ? "active" : ""}"
                data-strategy="${sKey}"
                ${r ? "" : "disabled"}
              >
                <span class="seg-label">${cfg.shortName}</span>
                <span class="seg-metric">${metricText}</span>
              </button>
            `;
          }).join("")}
        </nav>
      `;

      const stops = activeRoute ? activeRoute.stops || [] : [];
      const totals = sumStops(stops);
      const avgCrowd = getRouteAvgCrowd(activeRoute);
      const endClock = stops.length > 0 ? fmtTime(stops[stops.length - 1].departureTime) : entryClock;

      const shortestRoute = getRouteByStrategy("SHORTEST_TIME");
      const isSameAsShortest =
        activeRoute &&
        shortestRoute &&
        state.activeStrategy !== "SHORTEST_TIME" &&
        JSON.stringify(activeRoute.attractionIds) === JSON.stringify(shortestRoute.attractionIds);

      // 当后端尚未返回 avgCrowdIndex 时，中格展示总排队分钟（更实用且不显空白）
      const middleKpiVal =
        avgCrowd !== null
          ? `${avgCrowd}`
          : `${totals.wait}<span style="font-size:12px;font-weight:600;"> 分</span>`;
      const middleKpiLabel = avgCrowd !== null ? "平均拥挤指数" : "预计总排队";

      const summaryCardHtml = `
        <section class="card summary-card">
          <div class="summary-head">
            <div>
              <div class="summary-title">${activeCfg.fullName}</div>
              <div class="summary-sub">${activeCfg.desc} · 预计 ${entryClock} → ${endClock}</div>
            </div>
            ${isSameAsShortest ? `<span class="same-order-tag">与省时方案顺序一致</span>` : ""}
          </div>
          <div class="kpi-grid">
            <div class="kpi-item ${activeCfg.primaryMetric === "time" ? "primary" : ""}">
              <div class="kpi-value">${activeRoute.totalMinutes}<span style="font-size:12px;font-weight:600;"> 分</span></div>
              <div class="kpi-label">预计总耗时</div>
            </div>
            <div class="kpi-item ${activeCfg.primaryMetric === "crowd" ? "primary" : ""}">
              <div class="kpi-value">${middleKpiVal}</div>
              <div class="kpi-label">${middleKpiLabel}</div>
            </div>
            <div class="kpi-item ${activeCfg.primaryMetric === "count" ? "primary" : ""}">
              <div class="kpi-value">${stops.length}<span style="font-size:12px;font-weight:600;"> 项</span></div>
              <div class="kpi-label">游玩项目数</div>
            </div>
          </div>
          <div class="breakdown-row">
            <span class="b-pill b-walk">🚶 总步行 ${totals.walk} min</span>
            <span class="b-pill b-wait">⏳ 总排队 ${totals.wait} min</span>
            <span class="b-pill b-ride">🎢 总游玩 ${totals.ride} min</span>
          </div>
        </section>
      `;

      const orderStripHtml = `
        <div class="order-strip">
          <span class="order-prefix">游玩顺序：</span>
          <span>🚩 入口</span>
          ${stops
            .map(
              (s) => `
              <span class="order-arrow">→</span>
              <span class="order-step-chip">
                <span class="order-step-num">${s.stopOrder}</span>
                ${escapeHtml(getNodeShortZh(mapData, s.attractionId))}
              </span>
            `
            )
            .join("")}
        </div>
      `;

      const ipLegendHtml = (mapData.ipCategories || [])
        .map((c) => {
          const meta = window.ParkMapRenderer.getIpMeta(mapData, c.ipId);
          return `<span class="leg-item"><span class="leg-dot" style="background:${meta.color};"></span>${escapeHtml(meta.nameZh)}</span>`;
        })
        .join("");

      const showsHtml = (state.plazaShows || [])
        .map((sh) => `<span>${escapeHtml(sh.startTime)}–${escapeHtml(sh.endTime)} ${escapeHtml(sh.nameZh)}</span>`)
        .join(" · ");

      const mapCardHtml = `
        <section class="card">
          <div class="section-head">
            <div class="section-title">🗺 园区路线地图（${activeCfg.shortName}）</div>
            <span class="section-hint">点击站点查看详情</span>
          </div>
          ${orderStripHtml}
          <div class="map-svg-wrap" id="park-map-canvas"></div>
          <div class="map-legend">
            <span class="leg-item"><span class="leg-badge">1</span><strong>数字徽章与箭头 = 推荐游玩顺序</strong></span>
            ${ipLegendHtml}
          </div>
          <div class="node-popover hidden" id="node-popover"></div>
          ${
            showsHtml
              ? `<div class="plaza-shows"><strong>★ 星光广场演出：</strong>${showsHtml}</div>`
              : ""
          }
        </section>
      `;

      const timelineHtml = `
        <section class="card">
          <div class="section-head">
            <div class="section-title">🕒 逐站行程时间安排（共 ${stops.length} 站）</div>
            <span class="section-hint">点击卡片联动地图</span>
          </div>
          <div class="timeline">
            <div class="tl-origin">
              <span class="tl-origin-dot"></span>
              ${escapeHtml(entryClock)} 从 <strong>${escapeHtml(getNodeName(mapData, startNodeId))}</strong> 出发
            </div>
            ${stops
              .map((s) => {
                const node = (mapData.nodes || []).find((n) => n.nodeId === s.attractionId) || {};
                const ip = window.ParkMapRenderer.getIpMeta(mapData, node.ipId);
                const isMust = mustSet.has(s.attractionId);
                const isSelected = state.selectedNodeId === s.attractionId;
                const desc = getFacilityDesc(state.uiContent, state.attractionDescriptions, s.attractionId);
                return `
                  <div class="walk-step">↓ 步行 ${s.walkMinutes} 分钟前往第 ${s.stopOrder} 站</div>
                  <article class="stop-card ${isSelected ? "selected" : ""}" data-stop-id="${escapeHtml(s.attractionId)}">
                    <span class="stop-order-badge">${s.stopOrder}</span>
                    <div class="stop-top">
                      <div>
                        <div class="stop-name">${escapeHtml(node.nameEn || s.attractionId)}（${escapeHtml(node.nameZh || "")}）</div>
                        <div class="stop-subline">
                          <span class="ip-tag" style="background:${ip.bg};color:${ip.color};">${escapeHtml(ip.nameZh || node.ipId || "")}</span>
                          ${isMust ? `<span class="must-tag">必玩</span>` : ""}
                          ${typeof s.crowdIndex === "number" ? `<span style="font-size:10.5px;color:#64748b;">拥挤度 ${s.crowdIndex}/100</span>` : ""}
                        </div>
                      </div>
                      <span class="stop-time-pill">${fmtTime(s.arrivalTime)} → ${fmtTime(s.departureTime)}</span>
                    </div>
                    <div class="stop-metrics">
                      <div>步行<strong>${s.walkMinutes} min</strong></div>
                      <div>预计排队<strong>${s.waitMinutes} min</strong></div>
                      <div>游玩时长<strong>${s.rideMinutes} min</strong></div>
                    </div>
                    ${desc ? `<div class="stop-desc">${escapeHtml(desc)}</div>` : ""}
                  </article>
                `;
              })
              .join("")}
          </div>
        </section>
      `;

      container.innerHTML = `
        ${headerHtml}
        ${switcherHtml}
        <div class="content-layout">
          <div class="right-pane">
            ${summaryCardHtml}
            ${mapCardHtml}
          </div>
          <div class="left-pane">
            ${timelineHtml}
          </div>
        </div>
      `;

      container.querySelector("#btn-back").addEventListener("click", state.onBackToEdit);

      container.querySelectorAll(".seg-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const next = btn.getAttribute("data-strategy");
          if (!next || next === state.activeStrategy) return;
          state.activeStrategy = next;
          state.selectedNodeId = null;
          render();
        });
      });

      window.ParkMapRenderer.renderParkMap(container.querySelector("#park-map-canvas"), {
        mapData,
        startNodeId,
        stops,
        closedIds,
        accentColor: activeCfg.color,
        selectedNodeId: state.selectedNodeId,
        onSelectNode: (node) => {
          state.selectedNodeId = node.nodeId;
          render();
        }
      });

      const popoverEl = container.querySelector("#node-popover");
      if (state.selectedNodeId && popoverEl) {
        const selNode = (mapData.nodes || []).find((n) => n.nodeId === state.selectedNodeId);
        const selStop = stops.find((s) => s.attractionId === state.selectedNodeId) || null;
        if (selNode) renderPopoverContent(popoverEl, selNode, selStop, closedIds);
      }

      container.querySelectorAll(".stop-card").forEach((card) => {
        card.addEventListener("click", () => {
          const stopId = card.getAttribute("data-stop-id");
          state.selectedNodeId = state.selectedNodeId === stopId ? null : stopId;
          render();
        });
      });
    }

    render();

    return {
      setStrategy(strategyKey) {
        if (getRouteByStrategy(strategyKey)) {
          state.activeStrategy = strategyKey;
          state.selectedNodeId = null;
          render();
        }
      },
      update(nextProps) {
        if (nextProps.apiResponse !== undefined) {
          const norm = normalizeApiResponse(nextProps.apiResponse, nextProps.httpStatus);
          state.apiResponse = norm.body;
          state.httpStatus = norm.httpStatus;
        } else if (nextProps.httpStatus !== undefined) {
          state.httpStatus = nextProps.httpStatus;
        }
        if (nextProps.requestPayload !== undefined) state.requestPayload = nextProps.requestPayload;
        if (nextProps.mapData !== undefined) state.mapData = nextProps.mapData;
        if (nextProps.scenarioLabel !== undefined) state.scenarioLabel = nextProps.scenarioLabel;
        if (nextProps.plazaShows !== undefined) state.plazaShows = nextProps.plazaShows;
        if (nextProps.uiContent !== undefined) state.uiContent = nextProps.uiContent;
        if (nextProps.attractionDescriptions !== undefined) state.attractionDescriptions = nextProps.attractionDescriptions;
        if (typeof nextProps.onBackToEdit === "function") state.onBackToEdit = nextProps.onBackToEdit;

        const nextRoutes = (state.apiResponse && state.apiResponse.routes) || [];
        if (nextRoutes.length > 0 && !nextRoutes.some((r) => r.strategy === state.activeStrategy)) {
          state.activeStrategy = nextRoutes[0].strategy;
        }
        state.selectedNodeId = null;
        render();
      }
    };
  }

  global.ParkResultModule = {
    mount,
    fetchMapFromBackend,
    fetchFromBackend,
    STRATEGY_CONFIG
  };
})(window);
