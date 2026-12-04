# 4 号成员交付：Map and Operational Data v3.1

以最新版带成本地图为准；接口依据《路线推荐 API v0.4》。本包是模拟数据及联调约定建议，不是实际园区测量结果，也不包含推荐算法实现。

## 1. 文件清单

| 文件 | 用途 |
|---|---|
| park_map.json | 完整地图，17 节点、27 条无向边、11 个可选设施 |
| park_map_reference.png | 用户提供的最新版地图截图，坐标参照 |
| mini_map.json | 三设施联调小图（Velocity Rush、Beyond Reality、Prehistoric Awakening），9 节点、9 边 |
| mini_normal_day.json | 小图普通日数据，四个时间段 |
| normal_day.json | 普通日，四个时间段，每段 11 个设施 |
| peak_day.json | 高峰日，同一地图和游玩时长，较长排队和较高人流 |
| ride_closure.json | 普通日基础上 Velocity Rush 全天停运，其他设施不变 |
| test_cases.json | 固定输入、最短用时校验值、两种顺序的逐站计算及异常测试 |
| report_section.md | 英文报告可用初稿（需随最终实现更新） |

所有 JSON 为 UTF-8；同一 ID 在地图、运营数据和 API 请求中含义一致。后端可先读取 mini_map.json 和 mini_normal_day.json 联调，再切换完整地图与任一场景。场景由后端测试配置选择，不擅自增加 API 请求必填字段。

## 2. 地图与设施 ID

| nodeId / attractionId | English name | IP | Ride minutes |
|---|---|---|---:|
| raging_rapids | Raging Rapids | adventure | 8 |
| skyfall | Skyfall | adventure | 3 |
| thunderstorm | Thunderstorm | adventure | 4 |
| roller_coaster | Velocity Rush | adventure | 3 |
| space_ride | Beyond Reality | space | 8 |
| prehistoric_awakening | Prehistoric Awakening | prehistoric | 12 |
| parallel_universe | Parallel Universe | space | 10 |
| valley_of_shadows | Valley of Shadows | horror | 10 |
| phantom_opera | Phantom Opera House | performance | 20 |
| sky_eye | Sky Eye | family | 12 |
| castle_of_eternity | Castle of Eternity | fantasy | 15 |

公共节点：entrance_main = Gateway of Dreams；plaza_main = Starlight Plaza。
道路节点：junction_1（城堡）、junction_2（恐怖谷）、junction_3（摩天轮）、junction_4（刺激园区）。

API 示例的 entrance_main、roller_coaster、space_ride、space 均已对应到地图。API 示例中的 space_show 在最新地图没有对应设施，不可作为有效 ID 传入。可考虑用 parallel_universe 替换该示例，但不修改原 API 文件。IP 分类与时长为本次提出的模拟设定，待组内确认。

## 3. 数据字典

| 文件/对象 | 字段 | 类型 | 含义 |
|---|---|---|---|
| map | schemaVersion | string | 数据格式版本 |
| map | graphType | string | UNDIRECTED_WEIGHTED，无向加权图 |
| map | timeUnit | string | minute |
| map | coordinateSystem | string | normalized_image_top_left |
| map/operations | simulated | boolean | 模拟数据标记 |
| map | ipCategories | array | IP 分类：ipId、nameEn、nameZh |
| node | nodeId | string | 唯一地图节点 ID；设施节点的 ID 同时是 attractionId |
| node | nameEn / nameZh | string | 中英文显示名称 |
| node | nodeType | enum | ATTRACTION / PUBLIC / JUNCTION |
| node | ipId | string/null | IP 分类；公共及路口节点为空 |
| node | rideDurationMinutes | integer | 游玩时长，非设施为 0 |
| node | x / y | number | 图像归一化坐标 [0,1]，左上为原点，仅供前端绘图，非实际距离 |
| edge | fromNodeId / toNodeId | string | 道路两端；每条边仅记录一次 |
| edge | walkingMinutes | positive integer | 双向步行分钟数，按地图标注 |
| operations | scenarioId | string | normal_day / peak_day / ride_closure |
| operations | serviceDate | YYYY-MM-DD | 固定模拟日期，用于可复现实验 |
| operations | timezone | string | Asia/Kuala_Lumpur (UTC+08:00) |
| operations | openTime / closeTime | HH:mm | 模拟营业时间 10:00–20:00 |
| operations | slots | array | 全日分时段运营记录 |
| slot | startTime / endTime | HH:mm | 左闭右开时间段 |
| slot | attractions | array | 该时段各设施的运营数据 |
| attraction operation | attractionId | string | 对应地图 ATTRACTION 节点 |
| attraction operation | status | enum | OPEN / CLOSED |
| attraction operation | waitMinutes | integer/null | 预计排队分钟数；停运为 null |
| attraction operation | crowdIndex | integer/null | 0–100 模拟拥挤程度指标；停运为 null，不是真实人数或概率 |

## 4. 运营时间规则与对接约定（建议，待确认）

- 营业时段为 10:00–20:00，四段分别为 [10:00,12:00)、[12:00,15:00)、[15:00,18:00)、[18:00,20:00)。边界 12:00、15:00、18:00 使用新时段数据；20:00 后不可开始或继续安排未完成项目。
- 每次请求读取一次完整的当天运营计划及计算起始时间，三种策略共用同一不可变版本。固定实验使用 test_cases.json 的 calculationStartAt；这是内部测试参数，非新增 API 必填字段。
- 每个请求绑定一份运营数据，按各站预计到达时段读取状态、等待时间及拥挤度。
- waitTimesUpdatedAt 由后端填写真实加载/发布的模拟数据版本时间（带 +08:00），与游客出发时刻、预测到达时刻区分；固定回放可将其设为 2026-12-05T10:00:00+08:00（测试中假定该版本在开园时发布）。
- 单站成本 = 本段最短步行分钟 + 到达时预计排队分钟 + 固定游玩分钟。游客只是经过设施时不加排队或游玩时间。停运设施不得安排游玩，但其所在地图节点和道路继续可通行；本包不模拟道路封锁。
- 默认路线在最后游玩设施结束，不强制返回入口；游玩必须在时间预算及闭园之前完成。如需返程，算法组另行确定。相同项目仅游玩一次。
- LOWEST_CROWD 最小化各游玩站到达时段的 crowdIndex 总和。同分按总用时较短、设施数较多依次比较，仍同分则保留先找到的路线。有必玩时覆盖全部必玩；无必玩但有勾选时覆盖全部勾选；仅选 IP 时，省时及避拥挤策略比较匹配设施的单站路线。
- 地图无向边需在邻接表中双向添加。所有权重为正整数。不要使用绘图坐标直接当作物理距离或未经验证的 A* 启发式；可先用 UCS/Dijkstra 或 h=0。
- stops 输出 stopOrder、attractionId、arrivalTime、walkMinutes、waitMinutes、rideMinutes、departureTime。完整步行折线属于后续扩展。

## 5. 三设施小图及第一轮验算

小图包含以下边（单位 min）：entrance_main—junction_1:2；junction_1—junction_2:1；junction_2—junction_3:1；junction_3—plaza_main:2；plaza_main—junction_4:4；junction_4—roller_coaster:2；roller_coaster—space_ride:4；space_ride—prehistoric_awakening:2；prehistoric_awakening—plaza_main:4。

普通日 10:00 出发，选中 roller_coaster、space_ride，120 min 预算：

| 阶段 | 步行 | 排队 | 游玩 | 累计 |
|---|---:|---:|---:|---:|
| 入口→J1→J2→J3→广场→J4→Velocity Rush | 12 | 25 | 3 | 40 |
| Velocity Rush→Beyond Reality | 4 | 15 | 8 | 67 |

反序同样 67 min（入口→广场→Prehistoric Awakening→Beyond Reality 为 12 min；随后走 4 min 到 Velocity Rush）。经过 Prehistoric Awakening 不代表游玩它。

## 6. 联调及验收测试

普通日与高峰日使用同一请求：

`{"startNodeId": "entrance_main", "preferredIpIds": ["space"], "selectedAttractionIds": [], "timeBudgetMinutes": 120, "entryTime": "2026-12-05T10:00:00+08:00", "mustPlayIds": ["roller_coaster", "space_ride"]}`

| 场景 | SHORTEST_TIME 预期 | 警告 |
|---|---|---|
| 普通日 | 65 min，Velocity Rush 优先（反序 66 min） | 无 |
| 高峰日 | 100 min，Velocity Rush 优先（反序 101 min） | 无 |
| 停运（mustPlayIds = ["space_ride"]，selectedAttractionIds = ["roller_coaster"]） | Beyond Reality，34 min | ATTRACTION_CLOSED: roller_coaster |
| 无解（预算改为 1 min） | routes: [] | NO_FEASIBLE_ROUTE |
| 必玩设施全天停运 | 空路线 | MUST_PLAY_CLOSED + NO_FEASIBLE_ROUTE |
| 单一必玩设施，预算 1 分钟 | 空路线 | NO_FEASIBLE_ROUTE |
| 无必玩且勾选项全天停运 | 空路线 | ATTRACTION_CLOSED + NO_FEASIBLE_ROUTE |

以上为基于拟定约定的最短用时基准，不声称已经执行团队的推荐算法。其余两种策略的精确期望可按已确定的评分和覆盖规则由 2/3/7 号共同补充。额外建议验证：预算 0 返回 HTTP 400；11:59/12:00 时段切换；经过停运设施仍可通行；重复项目不重复计入；三策略使用同一运营数据版本。

## 7. 模拟数据构造与验证结果

固定地图权重逐边抄录最新版图片（其中城堡及摩天轮支路为 1 min）；游玩时长按设施类型给定模拟整数。普通日午间等候较长、傍晚下降；恐怖谷在下午拥挤度更高，用于产生不同运营模式。高峰日逐设施设置更高的等待和拥挤指标；停运只改变一项设施状态，避免混杂变量。未引入随机数，保证每次实验可复现。

本次程序检查：17 个节点、27 条唯一无向正权边、所有节点连通、每个场景四个连续时段均覆盖 11 项设施、停运数据为 null、三设施小图 9 个节点和 9 条边；独立 Dijkstra 校验了步行距离和固定测试的最短用时。尚未接入组员后端、前端或实际搜索模块，因此完整系统验收与最后版本一致性仍待联调。

新增双向道路（分钟）包括 Velocity Rush ↔ Phantom Opera House（3）、Phantom Opera House ↔ Prehistoric Awakening（2）、Thunderstorm ↔ Sky Eye（3）、Skyfall ↔ Castle of Eternity（5）和 Prehistoric Awakening ↔ Valley of Shadows（4）。 小地图同步坐标，保留其 9 条道路。Dijkstra 与 Floyd–Warshall 在完整地图的 136 对节点和小地图的 36 对节点上结果一致。七个固定用例均通过数据包基准验证。

## 8. 项目分区与广场演出

- 惊险冒险区（thrill）：Raging Rapids、Skyfall、Thunderstorm、Velocity Rush
- 时空探索区（discovery）：Beyond Reality、Prehistoric Awakening、Parallel Universe
- 沉浸剧场区（theatre）：Valley of Shadows、Phantom Opera House
- 奇幻亲子区（family）：Sky Eye、Castle of Eternity
- 公共演艺空间（plaza）：Starlight Plaza

地图的 zones 和节点 zoneId 用于分区；入口及路口的 zoneId 为 null。IP 偏好仍读取 ipId。功能性地图_分区与步行成本.drawio 是参考图的可编辑源文件。

首版将 plaza_shows.json 作为静态节目单；plaza_main 可途经，不加入推荐 stops。观演时间用例仅用于独立节目单验证。

- 11:00–11:15 星光迎宾秀
- 15:30–15:50 时空巡游
- 19:15–19:40 星光终章

plaza_show_tests.json 覆盖每场提前、准时和迟到三种到场情况。expected 为 null 表示无法参加该场。test_cases.json 的 arrivalMinutesAfterStart 从 10:00 起算，兼容字段 arrivalMinutesAfter0900 仍从 09:00 起算。

## 测试适用范围与联调状态

65 分钟仅适用于 park_map.json 完整图、普通日 10:00 从入口出发、预算 120 分钟且必玩 Velocity Rush 和 Beyond Reality 的固定用例。相同请求在 mini_map.json 上的参考值为 67 分钟。未指定必玩设施的请求须按推荐策略、候选设施和预算单独验算。当前数值为离线基准，实际 JSON 的加载、字段解析、路线及警告返回仍待与后端和算法模块联调。 mapFile 是测试输入文件标识，API 请求字段仍位于 request。
