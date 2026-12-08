# Member 4 — 接口与联调说明 / Integration Guide

## 1. 交付与使用

Python 3.10+。地图和统计仅使用标准库（超出 2023–2027 年的节假日另需 holidays）。请将本目录放入项目；保留其他成员代码。新版地图保持原有18节点/289有向连接；增加 `ride_closure.json` 与显式停运选择入口。不要直接覆盖团队旧 `parkroute` 模块。

```powershell
python uss_park_map.py --check-history --operations output --export output/park_map.json
```

输出三类正常运营模板及一个独立停运模板、地图和历史筛选 CSV。该包输入已使用清洗版 CSV。原始历史文件请另外备份。本命令默认正值均值；`--include-zero` 是敏感性实验，不建议与默认结果混用。

## 2. 主要 Python 接口

| 接口 | 返回值 / 用途 |
|---|---|
| build_map(data_dir=...) | dict，完整地图 |
| walking_matrix(data_dir=...) | dict[origin][destination]，直接步行分钟 |
| get_ride_durations(data_dir=...) | dict[ride_id] = int minutes，14设施 |
| get_show_schedule(data_dir=...) | dict[show_id] = SHOW 节点数据 |
| next_show_visit(show, arrival_minute, schedule_date=None, deadline=1440, party_size=1, attendance_by_start=None) | dict 或 None，下一可行场次；独立调用时 deadline 默认当天结束，路线调用会限制20:00 |
| classify_day(visit_date) | weekday / weekend / public_holiday；假期优先 |
| build_wait_profiles(data_dir=..., include_zero=False, filtered_csv=None) | (profiles, counts)，三类统计字典和行数统计 |
| load_wait_profiles(output_dir) | 从三个已生成 JSON 读取 profiles（不读停运版） |
| build_ride_closure_profile(weekday_profile, closed_ride_ids=('transformers',)) | 深拷贝生成停运版；不改变 weekday；普通设施 ID 列表可配置 |
| HistoricalOperations(profiles, visit_date, scenario=None, closed_ride_ids=('transformers',)) | 正常按日期或显式选择 weekday 停运测试；不需要 parkroute |
| ShowAwareOperations(ride_ops, data_dir=..., schedule_date=None, party_size=1, attendance=None) | 统一普通设施和演出时间查询 |
| build_member2_inputs(data_dir=...) | (MapData, matrix)，需要2号 parkroute |
| solve_historical(request, profiles=None, data_dir=..., include_zero=False, scenario=None, closed_ride_ids=('transformers',), **kwargs) | 调用2号搜索、自动选择日期类型、返回路线和警告 |

以上表格为主要常用参数，完整签名参见源码。solve_historical 的 kwargs 转交 solve_with_shows：schedule_date、party_size、attendance、beam_width、pruning、with_stats。默认 pruning=False；旧下界在非度量点对点成本上未经证明。默认 closure 只能用非假期工作日，避免实验基准混用。

`HistoricalOperations` / `ShowAwareOperations` 查询 API：`at(id, clock)` 返回 QueueOperation(status, wait, crowd) 或 None；`open_in_window(id,start,end)` 查询可访问窗口，`closed_all_day(id)` 查询全天，`min_wait(id)` 返回下界用最小等待。`crowd=0` 只是旧搜索接口占位，不是测量值。CLOSED 时 Python wait=0 占位，必须先判断 status，JSON 为 null。

## 3. 给 1 号和 2 号：推荐调用方式

把原始 2 号目录（含 parkroute/）和本目录加入 PYTHONPATH，或在统一项目根目录下保证两个模块可 import。以原始 DreamWeave-main.zip 中 2 号为基准已实测。1 号应改为调用下列入口，而非旧版独立 planner：

```python
from pathlib import Path
from uss_park_map import load_wait_profiles, solve_historical

base = Path(r"你的4号目录")
profiles = load_wait_profiles(base / "output")  # 启动时读取一次
request = {
    "startNodeId": "entrance_main",
    "entryTime": "2026-12-08T10:00:00+08:00",
    "timeBudgetMinutes": 120,
    "mustPlayIds": ["revenge_of_the_mummy"],
    "selectedAttractionIds": ["transformers"],
    "preferredIpIds": []
}
normal = solve_historical(request, profiles=profiles, data_dir=base / "data")
closure = solve_historical(request, profiles=profiles, data_dir=base / "data",
                           scenario="ride_closure")
print(closure)
```

正常场景不传 scenario，自动选择日期类型；停运是服务器/测试配置，不是新增必填游客字段。上述停运例子需 weekday 日期；可通过 `closed_ride_ids=("accelerator",)` 自定义测试，但导出的默认 ride_closure.json 仍关闭 transformers。要导出自定义版本，直接调用 build_ride_closure_profile 后写 JSON。运行时从同一个 weekday 模板重新构造停运，不直接加载 ride_closure.json；此 JSON 供其他模块检查/消费，避免修改文件与运行时不一致。三类模板不要在请求处理中原地修改。

### 请求字段（原团队接口）

| 字段 | 类型 / 规则 |
|---|---|
| startNodeId | string，有效节点；通常 entrance_main |
| entryTime | ISO 8601，带时区偏移；使用分钟精度，例如 10:00:00+08:00 |
| timeBudgetMinutes | positive int |
| mustPlayIds | string[]，必玩设施或演出 |
| selectedAttractionIds | string[]，勾选设施或演出 |
| preferredIpIds | string[]，地图 ipCategories 中的 IP ID |

三组偏好至少一组非空，ID 不重复计算。原算法对有必玩与无必玩时的覆盖语义不同（见停运测试）；仅 IP 时省时策略比较单站。不要传旧虚拟园区 ID。

### 响应字段

| 字段 | 含义 |
|---|---|
| dayType | 游客日期的三类之一 |
| scenarioId | 实际场景，可能是 ride_closure |
| closedAttractionIds | 显式模拟停运 ID 数组；正常 [] |
| routes | 路线数组，策略 SHORTEST_TIME / MOST_ATTRACTIONS；可能为空 |
| routes[].attractionIds / totalMinutes / strategy | 访问顺序、总分钟、策略 |
| routes[].stops[] | stopOrder、attractionId、arrivalTime、walkMinutes、waitMinutes、rideMinutes、departureTime |
| warnings | code 与可选 attractionId |
| waitTimesUpdatedAt | null：历史聚合无实时更新时间 |
| waitTimesSimulated / crowdEnabled | true / false |
| showScheduleDate / showAttendanceKnown | 快照日期 / false（来源没有真实观众数） |
| queueCutoffTime | 19:30 |
| _stats | 可选（with_stats=True；早期无解分支可能不返回），expanded/pruned 等旧搜索统计 |

演出 stop 的 waitMinutes 包含提前10分钟，不重复加；演出开始 = arrivalTime + waitMinutes。1号旧 `park_data.py` 的 `Operations` 强制 serviceDate，且仅筛 ATTRACTION；新模板无 serviceDate（可跨日复用），新地图有 SHOW，旧加载器不可直接套用。后端应用与前端尚未改动，需要其负责人实际联调；处理 ApiError 仍由后端负责。

## 4. 停运规则与实测

默认关闭 TRANSFORMERS (transformers)，全天20个时段 status=CLOSED、waitMinutes=null、reason=simulated_ride_closure。其余260条普通设施运营记录与 weekday 完全一致，历史统计与地图未改变，演出不受影响。

| 旧2号约定 | 本次实测结果 |
|---|---|
| 有必玩木乃伊，普通勾选 TRANSFORMERS | ATTRACTION_CLOSED，跳过 TRANSFORMERS，返回木乃伊路线 17 分钟 |
| TRANSFORMERS 是必玩 | MUST_PLAY_CLOSED + NO_FEASIBLE_ROUTE，routes=[] |
| 无必玩，仅勾选 TRANSFORMERS | ATTRACTION_CLOSED + NO_FEASIBLE_ROUTE，routes=[] |

17分钟对应本包 weekday 10:00 出发：入口→木乃伊7分钟 + 预计排队6分钟 + 游玩4分钟。时间只是该用例，不代表最优算法的普遍证明。19:29 可新入队（若状态 OPEN 且最终能按时结束），19:30 不可新入队。WaterWorld 13:50 抵达可看14:00，13:51 跳至16:00。无返回入口时间，不模拟封路。

## 5. 给 3 号和 7 号：算法与对比实验

使用相同地图、同一份 profiles、同一请求偏好/预算及同一场次快照。三种日期场景 + 独立 weekday 停运场景。对比总耗时、总排队、完成项目数、算法运行时间、扩展/剪枝数；不比较 crowd。不同日期的自然排队均值不强制单调。旧 Dijkstra loader 会把边补成双向；不得使用。旧 pruning 默认关闭，若要启用须先证明下界。Beam 宽度200不保证最优，DFS 小规模穷举可作参照。

若使用 7 号已修改的 `parkroute.service.solve(..., search_fn=...)`（原始2号没有此参数），可直接用下列接口自行传入算法；不要把 search_fn 直接传给 solve_historical，因为其底层包装未暴露此参数：

```python
from uss_park_map import build_member2_inputs, HistoricalOperations, ShowAwareOperations
from parkroute.service import solve
from parkroute.member7 import greedy_search  # 7号已改版才有
map_data, matrix = build_member2_inputs(data_dir=base / "data")
ride_ops = HistoricalOperations(profiles, "2026-12-08", scenario="ride_closure")
ops = ShowAwareOperations(ride_ops, data_dir=base / "data")
result = solve(request, map_data, ops, matrix=matrix, pruning=False,
               with_stats=True, search_fn=greedy_search)
result["routes"] = [r for r in result["routes"] if r["strategy"] != "LOWEST_CROWD"]
```

此为对接示例，7号自定义算法完整验收不在本次范围。复现实验建议将请求、场景、场次日期、输入文件版本一同保存。搜索时钟使用预计到达分钟所属半小时；不允许把全天平均值直接作为每一站排队。

## 6. 给 6 号：地图前端

读取 output/park_map.json，展示 ATTRACTION 与 SHOW、PUBLIC；使用 nodeId 连接 routes[].attractionIds/stops[].attractionId。节点 x/y 是归一化展示坐标，入口无核实坐标（null），可单独做入口图例/示意锚点且标明非实测；不可将 null 误转为 0。地图不要画满289条边；按已选路线画点对点示意线，不称为真实道路轨迹。运营状态从选定模板的 slots 中查询，演出从 showtimes 计算；停运节点仍显示但标为不可玩。隐藏避拥挤策略、处理 routes=[] 和 warnings，更新时间 null 显示历史估计而非实时。旧 maps.js、mock_scenarios.js 使用旧设施 ID，需要更新；本交付不直接修改前端。

## 7. 验证与限制

```powershell
# 在4号目录；将实际2号目录替换为自己的路径
$env:PYTHONPATH = "C:\your_project\2号-路线搜索模块"
python test_ride_closure.py
```

无 parkroute 时只运行数据/时间边界测试，路线部分会明确 SKIP。包内 closure_test_results.txt 为与原始2号模块实测记录。数据/时间/闭园/演出规则沿用上一版；实际营业时间、现场停运、演出观众均未获得；2023–2024排队与2026-11-24演出混合属于实验。数据缺失不补零，原始零值保留，默认正值均值可能高估真实平均；假期分类沿用内置表。本次没有更改1/3/6/7号代码，没有完成全系统验收。
