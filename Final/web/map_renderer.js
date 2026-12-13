/**
 * Member 6 · Interactive SVG Park Map Renderer for Universal Studios Singapore (USS)
 * Features:
 * - Low-opacity illustrated USS theme-park map background + subtle themed-zone watermarks
 * - Full USS themed zone & IP color palette (all 10 USS IPs + 6 zones, plus legacy fallback)
 * - Deterministic bounding-box repulsion so tightly packed USS zones (Far Far Away, Sci-Fi City) never overlap
 * - Distinct visual styling for SHOW nodes (WaterWorld, Trolls, Donkey LIVE) vs Ride nodes
 * - Clear Required vs Additional stop cues on active route cards
 * - Clear visit-order cues (curved directional arrows, step & walk-minute pills, numbered stop badges)
 * - Proper SVG z-order: map background -> ambient nodes -> route arrows & pills -> active stop cards on top
 * - Bidirectional node click callback synced with the stop-by-stop itinerary
 */
(function (global) {
  const SVG_NS = "http://www.w3.org/2000/svg";

  // Dedicated palette for USS zones & IPs (with legacy fallback)
  const ZONE_STYLE_PALETTE = {
    sci_fi_city: { color: "#2563eb", bg: "#eff6ff", label: "Sci-Fi City" },
    ancient_egypt: { color: "#b45309", bg: "#fef3c7", label: "Ancient Egypt" },
    lost_world: { color: "#15803d", bg: "#ecfdf5", label: "The Lost World" },
    far_far_away: { color: "#7c3aed", bg: "#f5f3ff", label: "Far Far Away" },
    new_york: { color: "#0369a1", bg: "#e0f2fe", label: "New York" },
    hollywood: { color: "#db2777", bg: "#fdf2f8", label: "Hollywood" }
  };

  const IP_STYLE_PALETTE = {
    // USS IPs
    mummy: { color: "#b45309", bg: "#fef3c7" },
    battlestar_galactica: { color: "#1d4ed8", bg: "#eff6ff" },
    sci_fi: { color: "#2563eb", bg: "#e0ecff" },
    transformers: { color: "#0284c7", bg: "#e0f2fe" },
    jurassic_park: { color: "#15803d", bg: "#ecfdf5" },
    shrek: { color: "#7c3aed", bg: "#f5f3ff" },
    puss_in_boots: { color: "#9333ea", bg: "#faf5ff" },
    film: { color: "#0369a1", bg: "#e0f2fe" },
    waterworld: { color: "#0d9488", bg: "#f0fdfa" },
    trolls: { color: "#db2777", bg: "#fdf2f8" },
    // Legacy fictional park fallback
    adventure: { color: "#ea580c", bg: "#fff1e6" },
    space: { color: "#2563eb", bg: "#e8f1ff" },
    prehistoric: { color: "#0284c7", bg: "#e0f4ff" },
    horror: { color: "#7c3aed", bg: "#f3ecff" },
    performance: { color: "#9333ea", bg: "#f7ecff" },
    family: { color: "#16a34a", bg: "#e7f9ee" },
    fantasy: { color: "#0d9488", bg: "#e6faf7" }
  };

  // Subtle zone watermark positions aligned to USS north-up layout (980 x 660 canvas)
  const USS_ZONE_WATERMARKS = [
    { text: "HOLLYWOOD", x: 356, y: 42, color: "#9d174d" },
    { text: "NEW YORK", x: 184, y: 164, color: "#075985" },
    { text: "FAR FAR AWAY", x: 840, y: 58, color: "#5b21b6" },
    { text: "HOLLYWOOD LAGOON", x: 486, y: 318, color: "#0369a1", italic: true },
    { text: "SCI-FI CITY", x: 112, y: 576, color: "#1e40af" },
    { text: "ANCIENT EGYPT", x: 516, y: 618, color: "#92400e" },
    { text: "THE LOST WORLD", x: 862, y: 394, color: "#166534" }
  ];

  function el(tag, attrs, text) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach((k) => node.setAttribute(k, attrs[k]));
    }
    if (text !== undefined && text !== null) {
      node.textContent = text;
    }
    return node;
  }

  function getZoneMeta(mapData, zoneId) {
    const palette = ZONE_STYLE_PALETTE[zoneId] || { color: "#475569", bg: "#f1f5f9", label: zoneId || "" };
    const found = ((mapData && mapData.zones) || []).find((z) => z.zoneId === zoneId);
    return {
      zoneId: zoneId || null,
      nameEn: (found && (found.nameEn || found.nameZh)) || palette.label || "",
      color: palette.color,
      bg: palette.bg
    };
  }

  function getIpMeta(mapData, ipId, zoneId) {
    const zoneFallback = zoneId && ZONE_STYLE_PALETTE[zoneId];
    const fallbackStyle = IP_STYLE_PALETTE[ipId] || zoneFallback || { color: "#475569", bg: "#f1f5f9" };
    if (!ipId) {
      return { ipId: null, nameEn: "", color: fallbackStyle.color, bg: fallbackStyle.bg };
    }
    const found = ((mapData && mapData.ipCategories) || []).find((c) => c.ipId === ipId);
    const label = (found && (found.nameEn || found.nameZh)) || ipId.replace(/_/g, " ");
    return {
      ipId,
      nameEn: label,
      color: (found && found.color) || fallbackStyle.color,
      bg: (found && found.bg) || fallbackStyle.bg
    };
  }

  function getZoneLabel(mapData, node) {
    if (!node) return "";
    if (node.zone) return node.zone;
    if (node.zoneId) return getZoneMeta(mapData, node.zoneId).nameEn;
    return "";
  }

  // Concise map-card labels for long USS attraction names so HUMAN/CYLON etc. stay distinct
  const SHORT_MAP_NAMES = {
    battlestar_human: "Battlestar: HUMAN",
    battlestar_cylon: "Battlestar: CYLON",
    transformers: "TRANSFORMERS 3D",
    jurassic_park_rapids: "Jurassic Rapids",
    revenge_of_the_mummy: "Revenge of Mummy",
    lights_camera_action: "Lights, Camera!",
    puss_in_boots: "Puss In Boots",
    shrek_4d: "Shrek 4-D",
    trolls: "Trolls Jubilee!"
  };

  function shortLabel(text, maxLen) {
    const s = String(text || "");
    if (s.length <= maxLen) return s;
    return s.slice(0, maxLen - 1).trimEnd() + "…";
  }

  /**
   * Gentle deterministic bounding-box collision resolution so dense zones
   * (Far Far Away & Sci-Fi City) stay crisp and readable while keeping
   * true relative north-up geography.
   */
  function resolveCollisions(items, boxW, boxH, minX, maxX, minY, maxY) {
    const padX = boxW + 14;
    const padY = boxH + 12;
    for (let iter = 0; iter < 55; iter++) {
      let moved = false;
      for (let i = 0; i < items.length; i++) {
        for (let j = i + 1; j < items.length; j++) {
          const a = items[i];
          const b = items[j];
          const dx = b.px - a.px;
          const dy = b.py - a.py;
          const overlapX = padX - Math.abs(dx);
          const overlapY = padY - Math.abs(dy);
          if (overlapX > 0 && overlapY > 0) {
            moved = true;
            if (overlapX < overlapY) {
              const push = overlapX * 0.52;
              const dir = dx >= 0 ? 1 : -1;
              if (!a.pinned) a.px -= dir * push;
              if (!b.pinned) b.px += dir * push;
            } else {
              const push = overlapY * 0.52;
              const dir = dy >= 0 ? 1 : -1;
              if (!a.pinned) a.py -= dir * push;
              if (!b.pinned) b.py += dir * push;
            }
          }
        }
      }
      for (const item of items) {
        if (item.pinned) continue;
        item.px = Math.max(minX, Math.min(maxX, item.px));
        item.py = Math.max(minY, Math.min(maxY, item.py));
      }
      if (!moved) break;
    }
  }

  function renderParkMap(container, options) {
    const {
      mapData,
      startNodeId = "entrance_main",
      stops = [],
      closedIds = new Set(),
      mustPlayIds = new Set(),
      accentColor = "#2563eb",
      selectedNodeId = null,
      onSelectNode = null,
      bgImageUrl = "/static/uss_park_bg.jpg",
      bgOpacity = 0.34,
      showBackground = true
    } = options;

    container.innerHTML = "";
    const nodes = (mapData && mapData.nodes) || [];
    const edges = (mapData && mapData.edges) || [];
    if (nodes.length === 0) return;

    const W = 980;
    const H = 660;
    const CARD_W = 128;
    const CARD_H = 50;
    const PAD_X = 90;
    const PAD_Y = 54;

    const located = nodes.filter((n) => Number.isFinite(n.x) && Number.isFinite(n.y));
    if (!located.length) return;
    const xs = located.map((n) => n.x);
    const ys = located.map((n) => n.y);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const spanX = maxX - minX || 1;
    const spanY = maxY - minY || 1;

    const entranceHasCoords = nodes.some(
      (n) => n.nodeId === startNodeId && Number.isFinite(n.x) && Number.isFinite(n.y)
    );
    const mapTop = PAD_Y + 6;
    const mapBottom = entranceHasCoords ? H - PAD_Y : H - 96;

    const toX = (nx) => PAD_X + ((Number(nx) - minX) / spanX) * (W - PAD_X * 2);
    const toY = (ny) => mapTop + ((Number(ny) - minY) / spanY) * (mapBottom - mapTop);

    const nodeById = {};
    const layoutList = [];
    nodes.forEach((n) => {
      if (Number.isFinite(n.x) && Number.isFinite(n.y)) {
        const pt = { ...n, px: toX(n.x), py: toY(n.y), pinned: false };
        nodeById[n.nodeId] = pt;
        if (["ATTRACTION", "SHOW", "PUBLIC"].includes(n.nodeType)) {
          layoutList.push(pt);
        }
      } else if (n.nodeId === startNodeId) {
        const pt = { ...n, px: 148, py: H - 38, pinned: true };
        nodeById[n.nodeId] = pt;
        layoutList.push(pt);
      }
    });

    resolveCollisions(
      layoutList,
      CARD_W,
      CARD_H,
      CARD_W / 2 + 18,
      W - CARD_W / 2 - 18,
      CARD_H / 2 + 22,
      mapBottom
    );

    const stopByNodeId = {};
    stops.forEach((s) => {
      stopByNodeId[s.attractionId] = s;
    });

    const svg = el("svg", {
      viewBox: `0 0 ${W} ${H}`,
      role: "img",
      "aria-label": "Universal Studios Singapore recommended route map"
    });

    const defs = el("defs");
    const markerId = "route-arrow-" + accentColor.replace("#", "");
    const marker = el("marker", {
      id: markerId,
      viewBox: "0 0 10 10",
      refX: "8.2",
      refY: "5",
      markerWidth: "6.5",
      markerHeight: "6.5",
      orient: "auto-start-reverse"
    });
    marker.appendChild(el("path", { d: "M 0 1 L 10 5 L 0 9 z", fill: accentColor }));
    defs.appendChild(marker);

    const filter = el("filter", { id: "card-shadow", x: "-12%", y: "-12%", width: "124%", height: "136%" });
    filter.appendChild(
      el("feDropShadow", {
        dx: "0",
        dy: "2.2",
        stdDeviation: "2.6",
        "flood-color": "#0f172a",
        "flood-opacity": "0.14"
      })
    );
    defs.appendChild(filter);

    const pattern = el("pattern", {
      id: "park-grid",
      width: "40",
      height: "40",
      patternUnits: "userSpaceOnUse"
    });
    pattern.appendChild(
      el("path", {
        d: "M 40 0 L 0 0 0 40",
        fill: "none",
        stroke: "#e2e8f0",
        "stroke-width": "0.8",
        opacity: "0.45"
      })
    );
    defs.appendChild(pattern);

    const veilGrad = el("radialGradient", { id: "map-veil", cx: "50%", cy: "50%", r: "68%" });
    veilGrad.appendChild(el("stop", { offset: "0%", "stop-color": "#ffffff", "stop-opacity": "0.12" }));
    veilGrad.appendChild(el("stop", { offset: "100%", "stop-color": "#f8fafc", "stop-opacity": "0.34" }));
    defs.appendChild(veilGrad);

    svg.appendChild(defs);

    // 0. Base Canvas + Low-Opacity Illustrated USS Park Map Background
    svg.appendChild(el("rect", { width: W, height: H, fill: "#f8fbff" }));

    const isUssMap = !mapData.parkId || mapData.parkId === "universal_studios_singapore";
    if (showBackground && isUssMap && bgImageUrl) {
      svg.appendChild(
        el("image", {
          href: bgImageUrl,
          x: "0",
          y: "0",
          width: W,
          height: H,
          preserveAspectRatio: "xMidYMid slice",
          opacity: String(bgOpacity)
        })
      );
      svg.appendChild(el("rect", { width: W, height: H, fill: "url(#map-veil)" }));

      // Subtle themed-zone watermarks for spatial orientation without overpowering routes
      const wmGroup = el("g", { opacity: "0.52", "pointer-events": "none" });
      USS_ZONE_WATERMARKS.forEach((wm) => {
        wmGroup.appendChild(
          el(
            "text",
            {
              x: String(wm.x),
              y: String(wm.y),
              "font-size": wm.italic ? "11.5" : "10.5",
              "font-weight": "800",
              "font-style": wm.italic ? "italic" : "normal",
              "letter-spacing": "1.6",
              fill: wm.color,
              "text-anchor": "middle",
              style: "paint-order: stroke; stroke: rgba(255,255,255,0.86); stroke-width: 3.5px; stroke-linejoin: round;"
            },
            wm.text
          )
        );
      });
      svg.appendChild(wmGroup);
    } else {
      svg.appendChild(el("rect", { width: W, height: H, fill: "url(#park-grid)" }));
    }

    // Subtle compass indicator (North-Up)
    const compass = el("g", { opacity: "0.72" });
    compass.appendChild(
      el("circle", {
        cx: W - 34,
        cy: 30,
        r: "14",
        fill: "rgba(255,255,255,0.92)",
        stroke: "#cbd5e1",
        "stroke-width": "1.2"
      })
    );
    compass.appendChild(
      el(
        "text",
        {
          x: W - 34,
          y: 34,
          "font-size": "11",
          "font-weight": "800",
          fill: "#334155",
          "text-anchor": "middle"
        },
        "N"
      )
    );
    svg.appendChild(compass);

    // 1. Base park roads (only for non-complete-graph maps)
    const roadGroup = el("g", { stroke: "#cbd5e1", "stroke-width": "2", fill: "none" });
    (mapData.graphType === "DIRECTED_WEIGHTED_PAIRWISE" ? [] : edges).forEach((edge) => {
      const a = nodeById[edge.fromNodeId];
      const b = nodeById[edge.toNodeId];
      if (!a || !b) return;
      roadGroup.appendChild(el("line", { x1: a.px, y1: a.py, x2: b.px, y2: b.py }));
    });
    svg.appendChild(roadGroup);

    // Helper to draw an Attraction or Show node card
    function buildProjectNode(n, isOnRoute) {
      const pt = nodeById[n.nodeId];
      const ip = getIpMeta(mapData, n.ipId, n.zoneId);
      const stopInfo = stopByNodeId[n.nodeId] || null;
      const isClosed = closedIds.has(n.nodeId);
      const isShow = n.nodeType === "SHOW";
      const isSelected = selectedNodeId === n.nodeId;
      const isMust = stopInfo && typeof stopInfo.isRequired === "boolean"
        ? stopInfo.isRequired
        : mustPlayIds.has(n.nodeId);

      const w = CARD_W;
      const h = CARD_H;
      const x = pt.px - w / 2;
      const y = pt.py - h / 2;

      const g = el("g", {
        class: `map-node-group ${isOnRoute ? "is-on-route" : "is-ambient"}`,
        tabindex: "0",
        role: "button",
        "aria-label": `${n.nameEn || n.nodeId}${isShow ? " (Show)" : " (Ride)"}${stopInfo ? `, Stop ${stopInfo.stopOrder}` : ""}`
      });

      // Gently soften unrelated nodes when a route is active while keeping text crisp over map art
      if (stops.length > 0 && !isOnRoute && !isClosed && !isSelected) {
        g.setAttribute("opacity", "0.88");
      }

      if (isSelected) {
        g.appendChild(
          el("rect", {
            x: x - 4,
            y: y - 4,
            width: w + 8,
            height: h + 8,
            rx: isShow ? "15" : "12",
            fill: "none",
            stroke: accentColor,
            "stroke-width": "3",
            opacity: "0.62"
          })
        );
      }

      // Card body (SHOW nodes use softer pill-corner radius)
      g.appendChild(
        el("rect", {
          class: "node-rect",
          x,
          y,
          width: w,
          height: h,
          rx: isShow ? "14" : "9",
          fill: isClosed ? "#f1f5f9" : isOnRoute ? "#ffffff" : ip.bg,
          stroke: isClosed ? "#94a3b8" : isOnRoute ? accentColor : ip.color,
          "stroke-width": isOnRoute ? "2.8" : isShow ? "1.8" : "1.5",
          "stroke-dasharray": isClosed ? "4 3" : "none",
          filter: "url(#card-shadow)"
        })
      );

      // Left color accent bar for on-route cards
      if (isOnRoute && !isClosed) {
        g.appendChild(
          el("rect", {
            x: x + 2,
            y: y + 6,
            width: "4",
            height: h - 12,
            rx: "2",
            fill: accentColor
          })
        );
      }

      // Title line (uses distinct compact map label for long USS names)
      const titlePrefix = isShow ? "★ " : "";
      const baseTitle = SHORT_MAP_NAMES[n.nodeId] || n.nameEn || n.nodeId;
      const titleText = shortLabel(titlePrefix + baseTitle, 19);
      g.appendChild(
        el(
          "text",
          {
            x: pt.px + (isOnRoute ? 3 : 0),
            y: y + 16,
            "font-size": "10.3",
            "font-weight": "800",
            fill: isClosed ? "#64748b" : "#0f172a",
            "text-anchor": "middle"
          },
          titleText
        )
      );

      // Subtitle line: Closure / Show or Ride + IP
      const typeWord = isShow ? "Show" : "Ride";
      const subText = isClosed
        ? "Closed (Simulated)"
        : shortLabel(`${typeWord} · ${ip.nameEn}`, 20);
      g.appendChild(
        el(
          "text",
          {
            x: pt.px + (isOnRoute ? 3 : 0),
            y: y + 30,
            "font-size": "9.1",
            "font-weight": isClosed || isShow ? "700" : "600",
            fill: isClosed ? "#dc2626" : ip.color,
            "text-anchor": "middle"
          },
          subText
        )
      );

      // Bottom metadata line: arrival/showtime or duration
      let footerText;
      if (stopInfo) {
        footerText = isShow && stopInfo.startTime
          ? `Arr ${stopInfo.arrivalTime} · Show ${stopInfo.startTime}`
          : `Arr ${stopInfo.arrivalTime} → ${stopInfo.departureTime}`;
      } else if (isShow && Array.isArray(n.showtimes) && n.showtimes.length) {
        footerText = `${n.showtimes.length} showtimes · ${n.rideDurationMinutes || 0}m`;
      } else {
        footerText = `${n.rideDurationMinutes || 0} min${isMust ? " · Required" : ""}`;
      }
      g.appendChild(
        el(
          "text",
          {
            x: pt.px + (isOnRoute ? 3 : 0),
            y: y + 43,
            "font-size": "8.8",
            "font-weight": stopInfo ? "700" : "500",
            fill: stopInfo ? accentColor : "#475569",
            "text-anchor": "middle"
          },
          footerText
        )
      );

      // Numbered stop-order badge ① ② ③
      if (stopInfo) {
        g.appendChild(
          el("circle", {
            cx: x + 2,
            cy: y + 2,
            r: "12.5",
            fill: accentColor,
            stroke: "#ffffff",
            "stroke-width": "2.4"
          })
        );
        g.appendChild(
          el(
            "text",
            {
              x: x + 2,
              y: y + 6.2,
              "font-size": "11.5",
              "font-weight": "800",
              fill: "#ffffff",
              "text-anchor": "middle"
            },
            String(stopInfo.stopOrder)
          )
        );
      }

      // Required vs Additional pin marker on top-right corner
      if (isMust && !isClosed) {
        g.appendChild(
          el("circle", {
            cx: x + w - 7,
            cy: y + 7,
            r: "4.2",
            fill: "#dc2626",
            stroke: "#ffffff",
            "stroke-width": "1.3"
          })
        );
      } else if (stopInfo && !isClosed) {
        g.appendChild(
          el("circle", {
            cx: x + w - 7,
            cy: y + 7,
            r: "3.8",
            fill: "#0d9488",
            stroke: "#ffffff",
            "stroke-width": "1.2"
          })
        );
      }

      const handleSelect = () => {
        if (onSelectNode) onSelectNode(n, stopInfo);
      };
      g.addEventListener("click", handleSelect);
      g.addEventListener("keydown", (evt) => {
        if (evt.key === "Enter" || evt.key === " ") {
          evt.preventDefault();
          handleSelect();
        }
      });
      return g;
    }

    // 2. Layer A: Junctions & Ambient (non-route) attractions/shows
    const ambientGroup = el("g");
    nodes
      .filter((n) => n.nodeType === "JUNCTION" && nodeById[n.nodeId])
      .forEach((n) => {
        const pt = nodeById[n.nodeId];
        ambientGroup.appendChild(el("circle", { cx: pt.px, cy: pt.py, r: "4", fill: "#64748b" }));
        ambientGroup.appendChild(
          el("text", { x: pt.px + 7, y: pt.py + 4, "font-size": "10", "font-weight": "700", fill: "#64748b" }, n.nameEn || n.nodeId)
        );
      });

    nodes
      .filter((n) => ["ATTRACTION", "SHOW"].includes(n.nodeType) && nodeById[n.nodeId] && !stopByNodeId[n.nodeId])
      .forEach((n) => {
        ambientGroup.appendChild(buildProjectNode(n, false));
      });
    svg.appendChild(ambientGroup);

    // 3. Layer B: Recommended visit-order curved arrows & step/walk pills
    const routeLineGroup = el("g");
    const routePillGroup = el("g");
    if (stops.length > 0) {
      const sequencePoints = [];
      if (nodeById[startNodeId]) {
        sequencePoints.push({ node: nodeById[startNodeId], stop: null });
      }
      stops.forEach((st) => {
        if (nodeById[st.attractionId]) {
          sequencePoints.push({ node: nodeById[st.attractionId], stop: st });
        }
      });

      for (let i = 0; i < sequencePoints.length - 1; i++) {
        const from = sequencePoints[i].node;
        const to = sequencePoints[i + 1].node;
        const targetStop = sequencePoints[i + 1].stop;

        const dx = to.px - from.px;
        const dy = to.py - from.py;
        const dist = Math.hypot(dx, dy) || 1;

        const shrinkStart = i === 0 ? 28 : 34;
        const shrinkEnd = 36;
        const sx = from.px + (dx / dist) * shrinkStart;
        const sy = from.py + (dy / dist) * shrinkStart;
        const ex = to.px - (dx / dist) * shrinkEnd;
        const ey = to.py - (dy / dist) * shrinkEnd;

        const mx = (sx + ex) / 2;
        const my = (sy + ey) / 2;
        const curveScale = Math.min(34, Math.max(16, dist * 0.14));
        const curveOffset = i % 2 === 0 ? -curveScale : curveScale;
        const cx = mx - (dy / dist) * curveOffset;
        const cy = my + (dx / dist) * curveOffset;

        routeLineGroup.appendChild(
          el("path", {
            d: `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`,
            fill: "none",
            stroke: "#ffffff",
            "stroke-width": "6.5",
            opacity: "0.86"
          })
        );
        routeLineGroup.appendChild(
          el("path", {
            d: `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`,
            fill: "none",
            stroke: accentColor,
            "stroke-width": "3.2",
            "stroke-dasharray": "7 5",
            "marker-end": `url(#${markerId})`
          })
        );

        const lx = 0.25 * sx + 0.5 * cx + 0.25 * ex;
        const ly = 0.25 * sy + 0.5 * cy + 0.25 * ey;
        const labelText = `#${targetStop.stopOrder} · ${targetStop.walkMinutes}m`;
        const pillW = 68;
        const pillH = 20;

        routePillGroup.appendChild(
          el("rect", {
            x: (lx - pillW / 2).toFixed(1),
            y: (ly - pillH / 2).toFixed(1),
            width: pillW,
            height: pillH,
            rx: "10",
            fill: accentColor,
            stroke: "#ffffff",
            "stroke-width": "1.6"
          })
        );
        routePillGroup.appendChild(
          el(
            "text",
            {
              x: lx.toFixed(1),
              y: (ly + 3.6).toFixed(1),
              "font-size": "10",
              "font-weight": "700",
              fill: "#ffffff",
              "text-anchor": "middle"
            },
            labelText
          )
        );
      }
    }
    svg.appendChild(routeLineGroup);
    // Keep walk pills below active stop cards so dense Full-mode itineraries never cover card text
    svg.appendChild(routePillGroup);

    // 4. Layer C: Public nodes (Main Entrance) & Active Route Stop Cards (always crisp on top!)
    const activeGroup = el("g");
    nodes
      .filter((n) => n.nodeType === "PUBLIC" && nodeById[n.nodeId])
      .forEach((n) => {
        const pt = nodeById[n.nodeId];
        const g = el("g", { class: "map-node-group", tabindex: "0", role: "button" });
        const w = 148;
        const h = 40;
        g.appendChild(
          el("rect", {
            class: "node-rect",
            x: pt.px - w / 2,
            y: pt.py - h / 2,
            width: w,
            height: h,
            rx: "20",
            fill: "#0f172a",
            stroke: accentColor,
            "stroke-width": "2.2",
            filter: "url(#card-shadow)"
          })
        );
        g.appendChild(
          el(
            "text",
            {
              x: pt.px,
              y: pt.py - 2,
              "font-size": "11",
              "font-weight": "800",
              fill: "#ffffff",
              "text-anchor": "middle"
            },
            n.nameEn || "Main Entrance"
          )
        );
        g.appendChild(
          el(
            "text",
            {
              x: pt.px,
              y: pt.py + 12,
              "font-size": "9.2",
              fill: "#cbd5e1",
              "text-anchor": "middle"
            },
            "Start · Illustrative"
          )
        );
        g.addEventListener("click", () => {
          if (onSelectNode) onSelectNode(n, null);
        });
        activeGroup.appendChild(g);
      });

    stops.forEach((s) => {
      const n = nodes.find((item) => item.nodeId === s.attractionId);
      if (n && nodeById[n.nodeId]) {
        activeGroup.appendChild(buildProjectNode(n, true));
      }
    });
    svg.appendChild(activeGroup);

    container.appendChild(svg);
  }

  global.ParkMapRenderer = {
    renderParkMap,
    getIpMeta,
    getZoneMeta,
    getZoneLabel,
    ZONE_STYLE_PALETTE,
    IP_STYLE_PALETTE
  };
})(window);
