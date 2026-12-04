# 园区路线推荐 · 2 号核心搜索模块

SOF106 小组项目。负责「用园区路网计算设施间最短步行时间 + 束搜索排游玩顺序 + 输出逐站用时」。
数据来自 4 号成员的交付包 v3.0（17 节点 / 27 条边 / 11 个设施 / 三个运营场景）。

## 1. 环境

需要 Python 3.10 以上。你这台电脑上还没装，装一次就行：

```
winget install -e --id Python.Python.3.12
```

装完**关掉终端重开**，确认：

```
python --version
```

看到 `Python 3.12.x` 就好了。编辑器用 VS Code（已经装了），打开本文件夹即可。

不需要装任何第三方库，全部用标准库。

## 2. 跑起来

```bat
run.bat --case normal_day --check
```

或者直接用 python：

```bat
python run.py --case normal_day --check
```

输出是一条完整的 API 响应（三种策略 + 逐站明细），最后一行是校验结果：

```
[check] SHORTEST_TIME 期望 65 分钟，实际 65 分钟 -> 通过
```

跑全部四个用例：

```bat
python tests\test_reference.py
```

## 3. 目录

```
park-route/
├── data/                     4 号交付的数据（不要改，改了就不是基准了）
│   ├── park_map.json         完整地图：17 节点、27 条无向边
│   ├── normal_day.json       普通日，四个时段
│   ├── peak_day.json         高峰日
│   ├── ride_closure.json     Velocity Rush 全天停运
│   ├── mini_map.json         三设施小图（联调用）
│   └── test_cases.json       固定用例 + 预期最短用时
├── parkroute/
│   ├── data.py               读地图和运营数据、按时刻查排队
│   ├── graph.py              Dijkstra + 全源步行时间矩阵
│   ├── search.py             束搜索 + 时间推进（核心）
│   └── service.py            校验请求、选候选、组装响应
├── tests/test_reference.py   对照 4 号基准的验收测试
├── run.py / run.bat          命令行入口
└── README.md
```

## 4. 已经验过的结果

| 用例 | 预期 | 实际 | 结果 |
|---|---|---|---|
| normal_day（必玩两项） | 65 | 65 | 通过 |
| peak_day | 100 | 100 | 通过 |
| ride_closure（必玩 space_ride，勾选停运的 roller_coaster） | 34 + 跳过告警 | 34 | 通过 |
| no_feasible_route（预算 1 分钟） | 无解 | 无解 | 通过 |
| must_play_closed（必玩停运） | MUST_PLAY_CLOSED + 无解 | 一致 | 通过 |
| must_play_over_budget（必玩排不下） | 无解 | 无解 | 通过 |
| selected_closed_without_must（无必玩、勾选项停运） | ATTRACTION_CLOSED + 无解 | 一致 | 通过 |

> 数据版本：4 号 v3.1（test_cases 的请求已补 entryTime 与 mustPlayIds）。
> 若换成旧版 test_cases（ride_closure 没有 mustPlayIds），测试会自动按“无必玩 + 勾选项停运 → 无解”校验。

另外自检：17 节点全连通、步行时间对称、`stops` 逐站字段齐全、
`totalMinutes` = 步行 + 排队 + 游玩之和。

## 5. 核心逻辑

时间推进（`search.py: advance`）：

```
到达 = 当前时刻 + 最短步行
排队 = 到达时刻所在时段的排队分钟
离开 = 到达 + 排队 + 游玩时长
离开 - 入园 > 预算      -> 丢弃
离开 > 20:00（闭园）    -> 丢弃
到达时设施停运          -> 丢弃
```

束搜索：每一轮把所有半成品路线各扩展下一站，按策略打分，只保留最好的
`beam_width` 条继续长。`--beam 200` 时基本等价于穷举，`--beam 5` 会明显变快
（12/13 的对比实验就用这个参数）。

三种策略的打分（同分规则按 3 号 7.0）：

| 策略 | 半成品排序 | 最终选择（依次比较） |
|---|---|---|
| SHORTEST_TIME | 当前时刻 | 总用时 → 拥挤度总和 → 设施数（多者优先） |
| LOWEST_CROWD | 已累计人流分 | 拥挤度总和 → 总用时 → 设施数（多者优先） |
| MOST_ATTRACTIONS | 已玩数量多者优先 | 设施数（多者优先）→ 总用时 → 拥挤度总和 |

停运规则（API v0.4 / 3 号 3.0）：

- 必玩设施在游玩窗口内停运 → `MUST_PLAY_CLOSED` + `NO_FEASIBLE_ROUTE`，不生成路线；
- 设了必玩、普通勾选项停运 → 跳过该设施，返回 `ATTRACTION_CLOSED`，其余照常；
- 没设必玩、任一勾选项停运 → `ATTRACTION_CLOSED` + `NO_FEASIBLE_ROUTE`，整个请求无解。

## 6. 待和组里确认（口径）

1. **无必玩时最短路线覆盖哪些设施**：现在的实现是「覆盖全部 selected」，
   与 4 号 test_cases 的 65 分钟一致；1 号 API v0.3 写的是「比较一站路线」，
   两种说法需要统一。
2. **LOWEST_CROWD 的指标**：现在用到达时段 crowdIndex 求和，3 号确认后可能要改。
3. **同分规则**：现在按（分数, 总用时）兜底，等 3 号的正式规则。

## 7. 剪枝开关与对比实验（7 号用这个）

命令行：

```bat
run.bat --case normal_day --stats                :: 剪枝开（默认）
run.bat --case normal_day --stats --no-pruning   :: 剪枝关
run.bat --case normal_day --beam 1 --stats       :: 束宽 1（贪心）
run.bat --case normal_day --beam 200 --stats     :: 束宽 200（近似穷举）
```

`--stats` 会输出扩展状态数和被剪枝剪掉的分支数，7 号做横向对比直接用这两个数。

剪枝用的下界（可采纳，不会剪掉最优解）：

```
剩余时间下界 = 当前节点到最近剩余必玩设施的步行
             + Σ(剩余设施的游玩时长 + 当天最小排队)
若 当前时刻 + 下界 > 入园 + 预算，剪掉该分支
```

实测（4 个必玩：Velocity Rush / Beyond Reality / Prehistoric Awakening / Parallel Universe）：

| 预算 | 剪枝开（扩展/剪掉） | 剪枝关（扩展/剪掉） |
|---:|---|---|
| 90 | 0 / 12（全部提前剪掉） | 72 / 0 |
| 110 | 96 / 72 | 120 / 0 |
| 130 | 192 / 0 | 192 / 0 |

结论：预算越紧，剪枝省得越多；预算宽松时下界不触发，两者一致。

束宽对比（普通日，65 分钟那条）：

| 束宽 | 扩展状态数 |
|---:|---:|
| 1 | 12 |
| 3 | 20 |
| 5 | 22 |
| 200 | 23 |

## 8. 下一步（12/9 之前）

- [x] 剪枝开关（`--no-pruning`）
- [x] 搜索量统计（`--stats`）
- [ ] 跨时段边界用例：11:59 / 12:00 切换
- [ ] 给 3 号 / 7 号 一份调用入口说明（见第 6 节）
