/**
 * Member 6 · Interactive SVG Park Map Renderer for Universal Studios Singapore (USS)
 * Features:
 * - Official visitor-perspective USS orientation (Main Entrance & Hollywood at bottom-center,
 *   Far Far Away on left, Lost World & WaterWorld at top, Ancient Egypt upper-right,
 *   Sci-Fi City coasters mid-right, New York lower-right)
 * - Exact landmark-anchored node coordinates aligned directly to the illustrated USS buildings
 * - Clean, lightweight zone-colored attraction cards (each zone keeps its own fresh pastel color,
 *   thin airy borders, zero cluttered walk-time pill stickers)
 * - Smooth, delicate directional route curves and bidirectional selection callbacks
 */
(function (global) {
  const SVG_NS = "http://www.w3.org/2000/svg";

  // Fresh, airy zone palette inspired by the official USS park map
  const ZONE_STYLE_PALETTE = {
    hollywood: { color: "#7e22ce", bg: "rgba(250, 245, 255, 0.94)", border: "#d8b4fe", label: "Hollywood" },
    new_york: { color: "#0f766e", bg: "rgba(240, 253, 250, 0.94)", border: "#99f6e4", label: "New York" },
    sci_fi_city: { color: "#2563eb", bg: "rgba(239, 246, 255, 0.94)", border: "#93c5fd", label: "Sci-Fi City" },
    ancient_egypt: { color: "#b45309", bg: "rgba(255, 251, 235, 0.94)", border: "#fcd34d", label: "Ancient Egypt" },
    lost_world: { color: "#15803d", bg: "rgba(240, 253, 244, 0.94)", border: "#86efac", label: "The Lost World" },
    far_far_away: { color: "#0284c7", bg: "rgba(240, 249, 255, 0.94)", border: "#7dd3fc", label: "Far Far Away" }
  };

  const IP_STYLE_PALETTE = {
    mummy: { color: "#b45309", bg: "#fffbeb", border: "#fcd34d" },
    battlestar_galactica: { color: "#2563eb", bg: "#eff6ff", border: "#93c5fd" },
    sci_fi: { color: "#1d4ed8", bg: "#eff6ff", border: "#93c5fd" },
    transformers: { color: "#2563eb", bg: "#eff6ff", border: "#93c5fd" },
    jurassic_park: { color: "#15803d", bg: "#f0fdf4", border: "#86efac" },
    waterworld: { color: "#0d9488", bg: "#f0fdfa", border: "#5eead4" },
    shrek: { color: "#0284c7", bg: "#f0f9ff", border: "#7dd3fc" },
    puss_in_boots: { color: "#0369a1", bg: "#f0f9ff", border: "#7dd3fc" },
    film: { color: "#0f766e", bg: "#f0fdfa", border: "#5eead4" },
    trolls: { color: "#7e22ce", bg: "#faf5ff", border: "#d8b4fe" },
    // Legacy fallback
    adventure: { color: "#ea580c", bg: "#fff7ed", border: "#fdba74" },
    space: { color: "#2563eb", bg: "#eff6ff", border: "#93c5fd" },
    prehistoric: { color: "#0284c7", bg: "#f0f9ff", border: "#7dd3fc" },
    horror: { color: "#7c3aed", bg: "#f5f3ff", border: "#c4b5fd" },
    performance: { color: "#9333ea", bg: "#faf5ff", border: "#d8b4fe" },
    family: { color: "#16a34a", bg: "#f0fdf4", border: "#86efac" },
    fantasy: { color: "#0d9488", bg: "#f0fdfa", border: "#5eead4" }
  };

  // Landmark-verified positions on the 980 x 653 (3:2) official-style USS illustration
  const USS_OFFICIAL_ANCHORS = {
    entrance_main: { px: 478, py: 608, pinned: true },
    trolls: { px: 556, py: 514 },
    lights_camera_action: { px: 710, py: 440 },
    battlestar_human: { px: 752, py: 362 },
    battlestar_cylon: { px: 662, py: 306 },
    transformers: { px: 836, py: 296 },
    accelerator: { px: 702, py: 242 },
    revenge_of_the_mummy: { px: 752, py: 176 },
    treasure_hunters: { px: 594, py: 214 },
    jurassic_park_rapids: { px: 634, py: 96 },
    canopy_flyer: { px: 498, py: 148 },
    dino_soarin: { px: 472, py: 206 },
    waterworld: { px: 390, py: 92 },
    puss_in_boots: { px: 264, py: 122 },
    shrek_4d: { px: 186, py: 226 },
    donkey_live: { px: 232, py: 284 },
    magic_potion_spin: { px: 202, py: 346 },
    enchanted_airways: { px: 368, py: 294 }
  };

  // Subtle zone watermarks placed in clean open areas around each zone
  const USS_ZONE_WATERMARKS = [
    { text: "THE LOST WORLD", x: 512, y: 38, color: "#166534" },
    { text: "ANCIENT EGYPT", x: 822, y: 128, color: "#92400e" },
    { text: "SCI-FI CITY", x: 892, y: 248, color: "#1d4ed8" },
    { text: "NEW YORK", x: 832, y: 496, color: "#0f766e" },
    { text: "HOLLYWOOD", x: 362, y: 556, color: "#6b21a8" },
    { text: "FAR FAR AWAY", x: 118, y: 174, color: "#0369a1" },
    { text: "HOLLYWOOD LAGOON", x: 500, y: 332, color: "#0284c7", italic: true }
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
    const palette = ZONE_STYLE_PALETTE[zoneId] || {
      color: "#475569",
      bg: "rgba(248, 250, 252, 0.94)",
      border: "#cbd5e1",
      label: zoneId || ""
    };
    const found = ((mapData && mapData.zones) || []).find((z) => z.zoneId === zoneId);
    return {
      zoneId: zoneId || null,
      nameEn: (found && (found.nameEn || found.nameZh)) || palette.label || "",
      color: palette.color,
      bg: palette.bg,
      border: palette.border
    };
  }

  function getIpMeta(mapData, ipId, zoneId) {
    const zoneFallback = zoneId && ZONE_STYLE_PALETTE[zoneId];
    const style = IP_STYLE_PALETTE[ipId] || zoneFallback || {
      color: "#475569",
      bg: "#f8fafc",
      border: "#cbd5e1"
    };
    const found = ((mapData && mapData.ipCategories) || []).find((c) => c.ipId === ipId);
    const label = ipId
      ? (found && (found.nameEn || found.nameZh)) || ipId.replace(/_/g, " ")
      : "";
    return {
      ipId: ipId || null,
      nameEn: label,
      color: (found && found.color) || style.color,
      bg: (found && found.bg) || style.bg,
      border: style.border || style.color
    };
  }

  function getZoneLabel(mapData, node) {
    if (!node) return "";
    if (node.zone) return node.zone;
    if (node.zoneId) return getZoneMeta(mapData, node.zoneId).nameEn;
    return "";
  }

  const SHORT_MAP_NAMES = {
    battlestar_human: "Battlestar: HUMAN",
    battlestar_cylon: "Battlestar: CYLON",
    transformers: "TRANSFORMERS 3D",
    jurassic_park_rapids: "Jurassic Rapids",
    revenge_of_the_mummy: "Revenge of Mummy",
    lights_camera_action: "Lights, Camera!",
    puss_in_boots: "Puss In Boots",
    shrek_4d: "Shrek 4-D",
    trolls: "Trolls Jubilee!",
    enchanted_airways: "Enchanted Airways",
    magic_potion_spin: "Magic Potion Spin"
  };

  function shortLabel(text, maxLen) {
    const s = String(text || "");
    if (s.length <= maxLen) return s;
    return s.slice(0, maxLen - 1).trimEnd() + "…";
  }

  function resolveCollisions(items, boxW, boxH, minX, maxX, minY, maxY) {
    const padX = boxW + 10;
    const padY = boxH + 8;
    for (let iter = 0; iter < 45; iter++) {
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
      routeColor = null,
      accentColor = "#2563eb",
      selectedNodeId = null,
      onSelectNode = null,
      bgImageUrl = "./static/uss_park_bg.jpg?v=2",
      bgOpacity = 0.42,
      showBackground = true
    } = options;

    const rawColor = routeColor || accentColor || "#2563eb";
    const lineStroke = rawColor.toLowerCase() === "#ea580c" ? "#2563eb" : rawColor;

    container.innerHTML = "";
    const nodes = (mapData && mapData.nodes) || [];
    const edges = (mapData && mapData.edges) || [];
    if (nodes.length === 0) return;

    const W = 980;
    const H = 653;
    const CARD_W = 110;
    const CARD_H = 36;
    const PAD_X = 104;
    const PAD_TOP = 62;
    const PAD_BOTTOM = 88;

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

    const isUssMap = !mapData.parkId || mapData.parkId === "universal_studios_singapore";

    const toX = (nx) => {
      const norm = (Number(nx) - minX) / spanX;
      const oriented = isUssMap ? 1 - norm : norm;
      return PAD_X + oriented * (W - PAD_X * 2);
    };
    const toY = (ny) => {
      const norm = (Number(ny) - minY) / spanY;
      const oriented = isUssMap ? 1 - norm : norm;
      return PAD_TOP + oriented * (H - PAD_TOP - PAD_BOTTOM);
    };

    const nodeById = {};
    const layoutList = [];
    nodes.forEach((n) => {
      const anchor = isUssMap && USS_OFFICIAL_ANCHORS[n.nodeId];
      if (anchor) {
        const pt = { ...n, px: anchor.px, py: anchor.py, pinned: !!anchor.pinned };
        nodeById[n.nodeId] = pt;
        layoutList.push(pt);
      } else if (Number.isFinite(n.x) && Number.isFinite(n.y)) {
        const pt = { ...n, px: toX(n.x), py: toY(n.y), pinned: false };
        nodeById[n.nodeId] = pt;
        if (["ATTRACTION", "SHOW", "PUBLIC"].includes(n.nodeType)) {
          layoutList.push(pt);
        }
      } else if (n.nodeId === startNodeId) {
        const pt = { ...n, px: W / 2, py: H - 40, pinned: true };
        nodeById[n.nodeId] = pt;
        layoutList.push(pt);
      }
    });

    resolveCollisions(
      layoutList,
      CARD_W,
      CARD_H,
      CARD_W / 2 + 14,
      W - CARD_W / 2 - 14,
      CARD_H / 2 + 20,
      H - 54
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
    const markerId = "route-arrow-" + lineStroke.replace("#", "");
    const marker = el("marker", {
      id: markerId,
      viewBox: "0 0 10 10",
      refX: "8",
      refY: "5",
      markerWidth: "3.4",
      markerHeight: "3.4",
      markerUnits: "strokeWidth",
      orient: "auto-start-reverse"
    });
    marker.appendChild(el("path", { d: "M 0 1.5 L 9.5 5 L 0 8.5 z", fill: lineStroke }));
    defs.appendChild(marker);

    const filter = el("filter", { id: "card-shadow", x: "-12%", y: "-12%", width: "124%", height: "136%" });
    filter.appendChild(
      el("feDropShadow", {
        dx: "0",
        dy: "1.6",
        stdDeviation: "2",
        "flood-color": "#0f172a",
        "flood-opacity": "0.09"
      })
    );
    defs.appendChild(filter);

    const pattern = el("pattern", {
      id: "park-grid",
      width: "36",
      height: "36",
      patternUnits: "userSpaceOnUse"
    });
    pattern.appendChild(
      el("path", {
        d: "M 36 0 L 0 0 0 36",
        fill: "none",
        stroke: "#e2e8f0",
        "stroke-width": "0.75",
        opacity: "0.5"
      })
    );
    defs.appendChild(pattern);

    const veilGrad = el("radialGradient", { id: "map-veil", cx: "50%", cy: "50%", r: "72%" });
    veilGrad.appendChild(el("stop", { offset: "0%", "stop-color": "#ffffff", "stop-opacity": "0.08" }));
    veilGrad.appendChild(el("stop", { offset: "100%", "stop-color": "#f8fafc", "stop-opacity": "0.22" }));
    defs.appendChild(veilGrad);

    svg.appendChild(defs);

    // 0. Base Canvas + Official-Style Illustrated USS Map Background
    svg.appendChild(el("rect", { width: W, height: H, fill: "#f4f7fb" }));

    if (showBackground && isUssMap && bgImageUrl) {
      svg.appendChild(
        el("image", {
          href: bgImageUrl,
          x: "0",
          y: "0",
          width: W,
          height: H,
          preserveAspectRatio: "xMidYMid meet",
          opacity: String(bgOpacity)
        })
      );
      svg.appendChild(el("rect", { width: W, height: H, fill: "url(#map-veil)" }));

      const wmGroup = el("g", { opacity: "0.62", "pointer-events": "none" });
      USS_ZONE_WATERMARKS.forEach((wm) => {
        wmGroup.appendChild(
          el(
            "text",
            {
              x: String(wm.x),
              y: String(wm.y),
              "font-size": wm.italic ? "10" : "9.5",
              "font-weight": "800",
              "font-style": wm.italic ? "italic" : "normal",
              "letter-spacing": "1.4",
              fill: wm.color,
              "text-anchor": "middle",
              style: "paint-order: stroke; stroke: rgba(255,255,255,0.92); stroke-width: 3px; stroke-linejoin: round;"
            },
            wm.text
          )
        );
      });
      svg.appendChild(wmGroup);
    } else {
      svg.appendChild(el("rect", { width: W, height: H, fill: "url(#park-grid)" }));
    }

    // Subtle orientation pill in top-right corner
    const orient = el("g", { opacity: "0.8" });
    orient.appendChild(
      el("rect", {
        x: W - 122,
        y: 12,
        width: "108",
        height: "21",
        rx: "10.5",
        fill: "rgba(255,255,255,0.92)",
        stroke: "#cbd5e1",
        "stroke-width": "1"
      })
    );
    orient.appendChild(
      el(
        "text",
        {
          x: W - 68,
          y: 26,
          "font-size": "9",
          "font-weight": "700",
          fill: "#475569",
          "text-anchor": "middle"
        },
        isUssMap ? "Entrance ↓ Bottom" : "North ↑"
      )
    );
    svg.appendChild(orient);

    // 1. Base roads (non-complete graphs only)
    const roadGroup = el("g", { stroke: "#cbd5e1", "stroke-width": "1.6", fill: "none" });
    (mapData.graphType === "DIRECTED_WEIGHTED_PAIRWISE" ? [] : edges).forEach((edge) => {
      const a = nodeById[edge.fromNodeId];
      const b = nodeById[edge.toNodeId];
      if (!a || !b) return;
      roadGroup.appendChild(el("line", { x1: a.px, y1: a.py, x2: b.px, y2: b.py }));
    });
    svg.appendChild(roadGroup);

    // Clean, lightweight zone-colored attraction card
    function buildProjectNode(n, isOnRoute) {
      const pt = nodeById[n.nodeId];
      const zoneStyle = getZoneMeta(mapData, n.zoneId);
      const ip = getIpMeta(mapData, n.ipId, n.zoneId);
      const stopInfo = stopByNodeId[n.nodeId] || null;
      const isClosed = closedIds.has(n.nodeId);
      const isShow = n.nodeType === "SHOW";
      const isSelected = selectedNodeId === n.nodeId;
      const isMust =
        stopInfo && typeof stopInfo.isRequired === "boolean"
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

      if (stops.length > 0 && !isOnRoute && !isClosed && !isSelected) {
        g.setAttribute("opacity", "0.4");
      }

      if (isSelected) {
        g.appendChild(
          el("rect", {
            x: x - 3.5,
            y: y - 3.5,
            width: w + 7,
            height: h + 7,
            rx: isShow ? "14" : "10.5",
            fill: "none",
            stroke: zoneStyle.color,
            "stroke-width": "2.2",
            opacity: "0.55"
          })
        );
      }

      const cardFill = isClosed
        ? "rgba(241, 245, 249, 0.92)"
        : isOnRoute
          ? "rgba(255, 255, 255, 0.95)"
          : zoneStyle.bg;
      const cardStroke = isClosed
        ? "#94a3b8"
        : isOnRoute
          ? zoneStyle.color
          : zoneStyle.border;

      g.appendChild(
        el("rect", {
          class: "node-rect",
          x,
          y,
          width: w,
          height: h,
          rx: isShow ? "12" : "8",
          fill: cardFill,
          stroke: cardStroke,
          "stroke-width": isOnRoute ? "1.55" : "1.1",
          "stroke-dasharray": isClosed ? "4 3" : "none",
          filter: "url(#card-shadow)"
        })
      );

      const titlePrefix = isShow ? "★ " : "";
      const baseTitle = SHORT_MAP_NAMES[n.nodeId] || n.nameEn || n.nodeId;
      const titleText = shortLabel(titlePrefix + baseTitle, 17);
      g.appendChild(
        el(
          "text",
          {
            x: pt.px + (stopInfo ? 2 : 0),
            y: y + 14.5,
            "font-size": "9.4",
            "font-weight": "750",
            fill: isClosed ? "#64748b" : "#0f172a",
            "text-anchor": "middle"
          },
          titleText
        )
      );

      let subText;
      if (isClosed) {
        subText = "Closed (Simulated)";
      } else if (stopInfo) {
        subText = isShow && stopInfo.startTime
          ? `Show ${stopInfo.startTime}`
          : `${stopInfo.arrivalTime} – ${stopInfo.departureTime}`;
      } else {
        subText = shortLabel(`${isShow ? "Show" : "Ride"} · ${n.rideDurationMinutes || 0}m`, 17);
      }

      g.appendChild(
        el(
          "text",
          {
            x: pt.px + (stopInfo ? 2 : 0),
            y: y + 27,
            "font-size": "8.3",
            "font-weight": stopInfo || isClosed ? "700" : "600",
            fill: isClosed ? "#dc2626" : stopInfo ? zoneStyle.color : ip.color,
            "text-anchor": "middle"
          },
          subText
        )
      );

      if (stopInfo) {
        g.appendChild(
          el("circle", {
            cx: x + 2,
            cy: y + 2,
            r: "9.8",
            fill: zoneStyle.color,
            stroke: "#ffffff",
            "stroke-width": "1.8"
          })
        );
        g.appendChild(
          el(
            "text",
            {
              x: x + 2,
              y: y + 5.2,
              "font-size": "9.2",
              "font-weight": "800",
              fill: "#ffffff",
              "text-anchor": "middle"
            },
            String(stopInfo.stopOrder)
          )
        );
      }

      if (isMust && !isClosed) {
        g.appendChild(
          el("circle", {
            cx: x + w - 5.5,
            cy: y + 5.5,
            r: "3.2",
            fill: "#ef4444",
            stroke: "#ffffff",
            "stroke-width": "1"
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

    // 2. Layer A: Ambient (unvisited) attractions & shows
    const ambientGroup = el("g");
    nodes
      .filter((n) => ["ATTRACTION", "SHOW"].includes(n.nodeType) && nodeById[n.nodeId] && !stopByNodeId[n.nodeId])
      .forEach((n) => {
        ambientGroup.appendChild(buildProjectNode(n, false));
      });
    svg.appendChild(ambientGroup);

    // 3. Layer B: Delicate directional route curves (clean, zero cluttered floating stickers)
    const routeLineGroup = el("g");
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
        const isHighlightedSeg =
          selectedNodeId && (to.nodeId === selectedNodeId || from.nodeId === selectedNodeId);

        const dx = to.px - from.px;
        const dy = to.py - from.py;
        const dist = Math.hypot(dx, dy) || 1;

        const shrinkStart = i === 0 ? 20 : 25;
        const shrinkEnd = 29;
        const sx = from.px + (dx / dist) * shrinkStart;
        const sy = from.py + (dy / dist) * shrinkStart;
        const ex = to.px - (dx / dist) * shrinkEnd;
        const ey = to.py - (dy / dist) * shrinkEnd;

        const mx = (sx + ex) / 2;
        const my = (sy + ey) / 2;
        const curveScale = Math.min(24, Math.max(10, dist * 0.10));
        const curveOffset = i % 2 === 0 ? -curveScale : curveScale;
        const cx = mx - (dy / dist) * curveOffset;
        const cy = my + (dx / dist) * curveOffset;

        const pathD = `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`;

        // White casing keeps the route crisp over the illustrated park art
        routeLineGroup.appendChild(
          el("path", {
            d: pathD,
            fill: "none",
            stroke: "#ffffff",
            "stroke-width": isHighlightedSeg ? "8" : "6.5",
            "stroke-linecap": "round",
            opacity: "0.95"
          })
        );
        routeLineGroup.appendChild(
          el("path", {
            d: pathD,
            fill: "none",
            stroke: lineStroke,
            "stroke-width": isHighlightedSeg ? "4" : "3.2",
            "stroke-linecap": "round",
            opacity: "1",
            "marker-end": `url(#${markerId})`
          })
        );

        if (isHighlightedSeg && targetStop && to.nodeId === selectedNodeId) {
          const lx = 0.25 * sx + 0.5 * cx + 0.25 * ex;
          const ly = 0.25 * sy + 0.5 * cy + 0.25 * ey;
          const pillW = 58;
          const pillH = 17;
          routeLineGroup.appendChild(
            el("rect", {
              x: (lx - pillW / 2).toFixed(1),
              y: (ly - pillH / 2).toFixed(1),
              width: pillW,
              height: pillH,
              rx: "8.5",
              fill: "#1e293b",
              stroke: "#ffffff",
              "stroke-width": "1.3"
            })
          );
          routeLineGroup.appendChild(
            el(
              "text",
              {
                x: lx.toFixed(1),
                y: (ly + 3).toFixed(1),
                "font-size": "9",
                "font-weight": "700",
                fill: "#ffffff",
                "text-anchor": "middle"
              },
              `Walk ${targetStop.walkMinutes}m`
            )
          );
        }
      }
    }
    svg.appendChild(routeLineGroup);

    // 4. Layer C: Main Entrance (Bottom-Center Universal Globe) & Active Route Stop Cards
    const activeGroup = el("g");
    nodes
      .filter((n) => n.nodeType === "PUBLIC" && nodeById[n.nodeId])
      .forEach((n) => {
        const pt = nodeById[n.nodeId];
        const g = el("g", { class: "map-node-group", tabindex: "0", role: "button" });
        const w = 132;
        const h = 32;
        g.appendChild(
          el("rect", {
            class: "node-rect",
            x: pt.px - w / 2,
            y: pt.py - h / 2,
            width: w,
            height: h,
            rx: "16",
            fill: "rgba(30, 41, 59, 0.94)",
            stroke: "#ffffff",
            "stroke-width": "1.6",
            filter: "url(#card-shadow)"
          })
        );
        g.appendChild(
          el(
            "text",
            {
              x: pt.px,
              y: pt.py - 1.5,
              "font-size": "9.8",
              "font-weight": "800",
              fill: "#ffffff",
              "text-anchor": "middle"
            },
            `▲ ${n.nameEn || "Main Entrance"}`
          )
        );
        g.appendChild(
          el(
            "text",
            {
              x: pt.px,
              y: pt.py + 10,
              "font-size": "8.2",
              fill: "#cbd5e1",
              "text-anchor": "middle"
            },
            "Park Entry · Hollywood"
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
