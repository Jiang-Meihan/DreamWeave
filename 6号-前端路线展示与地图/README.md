# 6 号｜前端路线展示与地图模块（第 1–3 阶段完成版）

**负责人**：6 号 LI TINGYANG  
**技术栈**：原生 HTML5 + CSS3（Mobile-First 响应式）+ Vanilla JavaScript（零构建依赖，可直接合入 1 号 Flask 工程）

---

## 一、已完成的阶段进度与整改项

- **第一周反馈整改**：
  - 布局从电脑三卡并排全面改为 **手机竖屏优先（Mobile-First）**，顶部采用 **「省时｜避拥挤｜多玩」** 三段式切换栏，下方依次展示核心指标、园区地图和逐站行程；电脑宽屏（`>= 960px`）自动适配双栏展示。
  - 地图强化 **游玩顺序** 可视化：顶部「游玩顺序」面包屑条 + 大号数字徽章 ①②③ + 带方向箭头与步行时长的彩色弧线 + 底部图例说明；同时为每个设施标注中英文名与所属 IP 标签。
- **第 2 阶段（12/5 跑通首版）**：
  - 支持加载 `mini_map` / 1 号 `GET /api/v1/map`，展示单条省时路线（`SHORTEST_TIME`）、地图标线与逐站时间，未返回的其他策略 Tab 自动置灰提示「未启用」。
- **第 3 阶段（12/9 功能齐全）**：
  - 完整支持 **「省时｜避拥挤｜多玩」** 三策略切换，切换时**核心指标、园区地图、游玩顺序与逐站时间轴同步更新**。
  - 已完整接入仓库内 **1 号 API v0.4**、**2 号实算三策略响应**、**4 号正式 `park_map.json` / `mini_map.json` / `plaza_shows.json`** 及 **9 号官方 `Member9_UI_Content.json`**（设施简介与 4 条界面提示文案）。

---

## 二、与仓库现有模块的核对与适配说明

| 对接模块 | 仓库现状 | 6 号已完成的适配 |
| :--- | :--- | :--- |
| **1 号（`1号-接口与后端/`）** | 提供 `GET /api/v1/map` 与 `POST /api/v1/route-recommendations`；`waitTimesUpdatedAt` 可为 `null`；`examples/*.response.json` 外层包了 `{ status, body }` | 内置 `fetchMapFromBackend` + `fetchFromBackend`；自动兼容 `waitTimesUpdatedAt: null` 和 `{ status, body }` 包装格式 |
| **2 号（`2号-路线搜索模块/`）** | `parkroute.service.solve()` 返回三条策略，当前响应未带 `avgCrowdIndex` / `crowdIndex` 字段 | 已用 2 号真实输出验证全部场景；当后端省略拥挤指数时自动切换显示「预计总排队」而非空白，后端补充 `avgCrowdIndex` / `stops[].crowdIndex` 后将自动切换展示拥挤指数 |
| **4 号（`4号-地图与运营数据/`）** | `park_map.json` / `mini_map.json` 的 `ipCategories` 不含颜色字段，节点含 `zoneId` 与归一化坐标 `(x, y)` | `map_renderer.js` 内置 7 类 IP 配色字典并按实际节点坐标自适应缩放，同时兼容 4 号正式地图与 1 号 `demo_mini_map.json` |
| **5 号（偏好输入页）** | 仓库暂未合入 5 号代码，已按 Google 文档中 5 号交接契约预留标准挂载接口 | 暴露 `window.ParkResultModule.mount(el, { requestPayload, apiResponse, mapData, uiContent, onBackToEdit })`，5 号提交后可直接拼装 |
| **9 号（`Member9_UI_Content.json`）** | 已上传 6 个设施简介（`facilityDescriptions[id].description`）与 4 条 `uiMessages` | 已直接接入逐站卡片、地图点击浮窗、模拟数据提示条及停运/无解提示卡片 |

---

## 三、目录结构

```text
6号-前端路线展示与地图/
├── index.html              # 独立预览与联调入口（支持 ?embed=1 隐藏顶部验收条）
├── styles.css              # Mobile-First 手机竖屏 + 电脑横屏响应式样式
├── README.md               # 本说明文档
├── data/
│   ├── maps.js             # 同步自 4 号 park_map/mini_map/plaza_shows、1 号 demo_mini_map 与 9 号 UI 文案
│   └── mock_scenarios.js   # 由 2 号实算 + 1 号 examples 原样生成的 7 组验收场景
└── js/
    ├── map_renderer.js     # SVG 矢量园区地图渲染器（IP 标签、站序标线、停运灰显、点击浮窗）
    └── result_app.js       # 6 号核心控制模块（window.ParkResultModule）
```

---

## 四、本地预览与接入 1 号 Flask 后端

### 1. 离线直接验收（零依赖）
直接双击打开 `6号-前端路线展示与地图/index.html`，通过顶部下拉框切换以下 7 组真实场景（均由仓库内 1 号/2 号/4 号真实代码与数据生成）：
- 跨午高峰三策略全区分（11:35 出发：省时 85 分 / 避拥挤 91 分 / 多玩 3 项 124 分）
- TC-01 普通日全图 10:00（省时 65 分 / 多玩 4 项 118 分）
- 阶段 2 首版（1 号 `examples/01` 小图 67 分钟）
- TC-04 高峰日更新（65 分 → 100 分）
- TC-03 必玩过山车停运无解（`MUST_PLAY_CLOSED` + `NO_FEASIBLE_ROUTE`）
- TC-02 预算不足无解（1 号 `examples/04`）
- 超出营业时间 400 兜底（1 号 `examples/06`）

### 2. 放入 1 号 Flask 后端同源联调
按 `1号-接口与后端/README.md` 说明，将本目录静态文件拷贝至 `1号-接口与后端/frontend/`（并将 `index.html` 中资源路径加 `/static/` 前缀，或由 1 号统一配置静态目录），启动 `app.py` 后访问 `http://127.0.0.1:5000/` 即可同源调用 `GET /api/v1/map` 与 `POST /api/v1/route-recommendations`。
