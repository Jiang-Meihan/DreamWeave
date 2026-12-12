/** 6 号地图渲染器，适配 USS 点对点顺序示意。 */
(function (global) {
  const SVG_NS = "http://www.w3.org/2000/svg";

  // 为 4 号 / 1 号不含颜色字段的 ipCategories 提供稳定配色字典
  const IP_STYLE_PALETTE = {
    adventure: { color: "#ea580c", bg: "#fff1e6" },
    space: { color: "#2563eb", bg: "#e8f1ff" },
    prehistoric: { color: "#0284c7", bg: "#e0f4ff" },
    horror: { color: "#7c3aed", bg: "#f3ecff" },
    performance: { color: "#9333ea", bg: "#f7ecff" },
    family: { color: "#16a34a", bg: "#e7f9ee" },
    fantasy: { color: "#0d9488", bg: "#e6faf7" }
  };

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

  function getIpMeta(mapData, ipId) {
    const fallbackStyle = IP_STYLE_PALETTE[ipId] || { color: "#475569", bg: "#f1f5f9" };
    if (!ipId) {
      return { ipId: null, nameEn: "", nameZh: "", color: "#475569", bg: "#f1f5f9" };
    }
    const found = (mapData && mapData.ipCategories || []).find((c) => c.ipId === ipId);
    return {
      ipId,
      nameEn: (found && found.nameEn) || ipId,
      nameZh: (found && found.nameZh) || ipId,
      color: (found && found.color) || fallbackStyle.color,
      bg: (found && found.bg) || fallbackStyle.bg
    };
  }

  function getZoneLabel(mapData, node) {
    if (!node) return "";
    if (node.zone) return node.zone;
    if (node.zoneId && mapData && Array.isArray(mapData.zones)) {
      const z = mapData.zones.find((item) => item.zoneId === node.zoneId);
      if (z) return z.nameZh || z.nameEn || z.zoneId;
    }
    return node.zoneId || "";
  }

  /**
   * 渲染 SVG 园区地图
   */
  function renderParkMap(container, options) {
    const {
      mapData,
      startNodeId = "entrance_main",
      stops = [],
      closedIds = new Set(),
      accentColor = "#2563eb",
      selectedNodeId = null,
      onSelectNode = null
    } = options;

    container.innerHTML = "";
    const nodes = (mapData && mapData.nodes) || [];
    const edges = (mapData && mapData.edges) || [];
    if (nodes.length === 0) return;

    const W = 900;
    const H = 580;
    const PAD_X = 82;
    const PAD_Y = 48;

    // 根据实际传入地图的 x/y 范围自动归一化拉伸，兼容 4 号全图/小图与 1 号 demo_mini_map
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

    const toX = (nx) => PAD_X + ((Number(nx) - minX) / spanX) * (W - PAD_X * 2);
    const toY = (ny) => PAD_Y + ((Number(ny) - minY) / spanY) * (H - PAD_Y * 2);

    const nodeById = {};
    nodes.forEach((n) => {
      if (Number.isFinite(n.x) && Number.isFinite(n.y)) {
        nodeById[n.nodeId] = { ...n, px: toX(n.x), py: toY(n.y) };
      } else if (n.nodeId === startNodeId) {
        nodeById[n.nodeId] = { ...n, px: 100, py: H - 24 };
      }
    });

    const stopByNodeId = {};
    stops.forEach((s) => {
      stopByNodeId[s.attractionId] = s;
    });

    const svg = el("svg", {
      viewBox: `0 0 ${W} ${H}`,
      role: "img",
      "aria-label": "游乐园推荐路线地图"
    });

    const defs = el("defs");
    const markerId = "route-arrow-" + accentColor.replace("#", "");
    const marker = el("marker", {
      id: markerId,
      viewBox: "0 0 10 10",
      refX: "8.5",
      refY: "5",
      markerWidth: "7",
      markerHeight: "7",
      orient: "auto-start-reverse"
    });
    marker.appendChild(el("path", { d: "M 0 1 L 10 5 L 0 9 z", fill: accentColor }));
    defs.appendChild(marker);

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
        stroke: "#eef2f7",
        "stroke-width": "1"
      })
    );
    defs.appendChild(pattern);
    svg.appendChild(defs);

    svg.appendChild(el("rect", { width: W, height: H, fill: "url(#park-grid)" }));

    // 1. 园区底图双向道路
    const roadGroup = el("g", { stroke: "#cbd5e1", "stroke-width": "2", fill: "none" });
    (mapData.graphType === "DIRECTED_WEIGHTED_PAIRWISE" ? [] : edges).forEach((edge) => {
      const a = nodeById[edge.fromNodeId];
      const b = nodeById[edge.toNodeId];
      if (!a || !b) return;
      roadGroup.appendChild(el("line", { x1: a.px, y1: a.py, x2: b.px, y2: b.py }));
    });
    svg.appendChild(roadGroup);

    // 2. 推荐游玩顺序指向弧线（起点 → ① → ② → ...）
    if (stops.length > 0) {
      const routeGroup = el("g");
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

        const shrinkStart = i === 0 ? 24 : 36;
        const shrinkEnd = 38;
        const sx = from.px + (dx / dist) * shrinkStart;
        const sy = from.py + (dy / dist) * shrinkStart;
        const ex = to.px - (dx / dist) * shrinkEnd;
        const ey = to.py - (dy / dist) * shrinkEnd;

        const mx = (sx + ex) / 2;
        const my = (sy + ey) / 2;
        const curveOffset = i % 2 === 0 ? -26 : 24;
        const cx = mx - (dy / dist) * curveOffset;
        const cy = my + (dx / dist) * curveOffset;

        routeGroup.appendChild(
          el("path", {
            d: `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}`,
            fill: "none",
            stroke: accentColor,
            "stroke-width": "3.6",
            "stroke-dasharray": "8 5",
            "marker-end": `url(#${markerId})`
          })
        );

        const lx = 0.25 * sx + 0.5 * cx + 0.25 * ex;
        const ly = 0.25 * sy + 0.5 * cy + 0.25 * ey;
        const labelText = `第${targetStop.stopOrder}站 · ${targetStop.walkMinutes}m`;
        const pillW = 86;
        const pillH = 22;

        routeGroup.appendChild(
          el("rect", {
            x: (lx - pillW / 2).toFixed(1),
            y: (ly - pillH / 2).toFixed(1),
            width: pillW,
            height: pillH,
            rx: "11",
            fill: accentColor
          })
        );
        routeGroup.appendChild(
          el(
            "text",
            {
              x: lx.toFixed(1),
              y: (ly + 4).toFixed(1),
              "font-size": "10.5",
              "font-weight": "700",
              fill: "#ffffff",
              "text-anchor": "middle"
            },
            labelText
          )
        );
      }
      svg.appendChild(routeGroup);
    }

    // 3. 路口节点 J1-J4
    const juncGroup = el("g");
    nodes
      .filter((n) => n.nodeType === "JUNCTION" && nodeById[n.nodeId])
      .forEach((n) => {
        const pt = nodeById[n.nodeId];
        juncGroup.appendChild(el("circle", { cx: pt.px, cy: pt.py, r: "4.2", fill: "#475569" }));
        juncGroup.appendChild(
          el(
            "text",
            {
              x: pt.px + 8,
              y: pt.py + 4,
              "font-size": "10.5",
              "font-weight": "700",
              fill: "#64748b"
            },
            n.nameEn || n.nodeId
          )
        );
      });
    svg.appendChild(juncGroup);

    // 4. 公共节点（主入口 & 星光广场）
    nodes
      .filter((n) => n.nodeType === "PUBLIC" && nodeById[n.nodeId])
      .forEach((n) => {
        const pt = nodeById[n.nodeId];
        const g = el("g", { class: "map-node-group" });
        if (n.nodeId === startNodeId) {
          const w = 140;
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
              "stroke-width": "2"
            })
          );
          g.appendChild(
            el(
              "text",
              {
                x: pt.px,
                y: pt.py - 2,
                "font-size": "11.5",
                "font-weight": "700",
                fill: "#ffffff",
                "text-anchor": "middle"
              },
              "🚩 " + (n.nameEn || n.nodeId)
            )
          );
          g.appendChild(
            el(
              "text",
              {
                x: pt.px,
                y: pt.py + 12,
                "font-size": "9.5",
                fill: "#cbd5e1",
                "text-anchor": "middle"
              },
              "起点 · " + (n.nameZh || "主入口")
            )
          );
        } else {
          const w = 114;
          const h = 38;
          g.appendChild(
            el("rect", {
              class: "node-rect",
              x: pt.px - w / 2,
              y: pt.py - h / 2,
              width: w,
              height: h,
              rx: "8",
              fill: "#fef3c7",
              stroke: "#d97706",
              "stroke-width": "1.6"
            })
          );
          g.appendChild(
            el(
              "text",
              {
                x: pt.px,
                y: pt.py - 2,
                "font-size": "11",
                "font-weight": "700",
                fill: "#78350f",
                "text-anchor": "middle"
              },
              n.nameEn || n.nodeId
            )
          );
          g.appendChild(
            el(
              "text",
              {
                x: pt.px,
                y: pt.py + 12,
                "font-size": "9.5",
                fill: "#b45309",
                "text-anchor": "middle"
              },
              (n.nameZh || "广场") + " · 演艺"
            )
          );
        }
        g.addEventListener("click", () => {
          if (onSelectNode) onSelectNode(n, null);
        });
        svg.appendChild(g);
      });

    // 5. 游乐设施节点（英文名 + 中文名 + IP 标签 + 停运灰显 + 站序徽章 ①②③）
    nodes
      .filter((n) => ["ATTRACTION", "SHOW"].includes(n.nodeType) && nodeById[n.nodeId])
      .forEach((n) => {
        const pt = nodeById[n.nodeId];
        const ip = getIpMeta(mapData, n.ipId);
        const stopInfo = stopByNodeId[n.nodeId] || null;
        const isClosed = closedIds.has(n.nodeId);
        const isSelected = selectedNodeId === n.nodeId;

        const w = 132;
        const h = 50;
        const x = pt.px - w / 2;
        const y = pt.py - h / 2;

        const g = el("g", { class: "map-node-group" });

        if (isSelected) {
          g.appendChild(
            el("rect", {
              x: x - 4,
              y: y - 4,
              width: w + 8,
              height: h + 8,
              rx: "12",
              fill: "none",
              stroke: accentColor,
              "stroke-width": "2.5",
              opacity: "0.45"
            })
          );
        }

        g.appendChild(
          el("rect", {
            class: "node-rect",
            x,
            y,
            width: w,
            height: h,
            rx: "9",
            fill: isClosed ? "#f1f5f9" : ip.bg,
            stroke: isClosed ? "#94a3b8" : stopInfo ? accentColor : ip.color,
            "stroke-width": stopInfo ? "2.8" : "1.5",
            "stroke-dasharray": isClosed ? "4 3" : "none"
          })
        );

        const enTitle = n.nameEn || n.nodeId;
        g.appendChild(
          el(
            "text",
            {
              x: pt.px,
              y: y + 16,
              "font-size": "10.6",
              "font-weight": "800",
              fill: isClosed ? "#64748b" : "#0f172a",
              "text-anchor": "middle"
            },
            enTitle.length > 18 ? enTitle.slice(0, 17) + "…" : enTitle
          )
        );

        const line2Text = isClosed
          ? "模拟停运"
          : `${n.nodeType === "SHOW" ? "演出" : "设施"} · ${ip.nameZh}`;
        g.appendChild(
          el(
            "text",
            {
              x: pt.px,
              y: y + 31,
              "font-size": "9.4",
              "font-weight": isClosed ? "700" : "600",
              fill: isClosed ? "#dc2626" : ip.color,
              "text-anchor": "middle"
            },
            line2Text
          )
        );

        const line3Text = stopInfo
          ? `预计 ${String(stopInfo.arrivalTime || "").slice(-5)} 到达`
          : `游玩 ${n.rideDurationMinutes || 0} min`;
        g.appendChild(
          el(
            "text",
            {
              x: pt.px,
              y: y + 44,
              "font-size": "9",
              "font-weight": stopInfo ? "700" : "500",
              fill: stopInfo ? accentColor : "#64748b",
              "text-anchor": "middle"
            },
            line3Text
          )
        );

        if (stopInfo) {
          g.appendChild(
            el("circle", {
              cx: x + 2,
              cy: y + 2,
              r: "13",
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
                y: y + 6.5,
                "font-size": "12",
                "font-weight": "800",
                fill: "#ffffff",
                "text-anchor": "middle"
              },
              String(stopInfo.stopOrder)
            )
          );
        }

        g.addEventListener("click", () => {
          if (onSelectNode) onSelectNode(n, stopInfo);
        });
        svg.appendChild(g);
      });

    container.appendChild(svg);
  }

  global.ParkMapRenderer = {
    renderParkMap,
    getIpMeta,
    getZoneLabel,
    IP_STYLE_PALETTE
  };
})(window);
