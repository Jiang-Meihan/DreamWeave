# Member 4 — Data Dictionary / 数据字典

适用于 USS 三类日期 + 设施停运版本。所有 JSON UTF-8；所有内部时刻为新加坡当地时间（UTC+8），算法使用午夜起整数分钟。地图 ID 在所有模块中保持一致。`null` 不等于 0。

## 1. 输入文件（data/）

| 文件 | 原始字段 / 读取路径 | 含义与来源 |
|---|---|---|
| attractions_distances.csv | Origin Name, Origin Coordinates, Destination Name, Destination Coordinates, Distance, Duration | 14 个设施间原始点对点距离（m）、经纬度与步行时间（min），StatSmith |
| uss_attractions_walktime.csv | Origin Name, Destination Name, Duration, walktime | 14 个设施间及入口出发的步行分钟；餐厅等被排除 |
| uss_ride_details.csv | Ride, Duration (s), Additional Time | 实际项目时长参数及额外时间，按秒解释，合计向上取整至分钟 |
| uss_30min_interval_avg_waittimes.csv | Ride, Date Time, Waittime | 本包使用用户选定的清洗版：152,621 条、10:00–20:00、无补零或插值；排队时间单位 min。原始全天 CSV 可保留在外部备份 |
| uss_entities.json | children[].id/name/entityType/location.latitude/location.longitude | 三个演出的实体 UUID、名称、位置 |
| uss_live_data.json | liveData[].id/status/lastUpdated/showtimes[].startTime/endTime | 单日演出快照；原始 endTime 不提供有效持续时长 |
| uss_show_walktime(2).csv | Origin Name, Destination Name, Duration, walktime, Origin ID, Destination ID, Straight-line Distance (m), Estimated Time (min) | 用户指定的 93 条估计步行连接；不得另放一个同名用途的 CSV；可改名 uss_show_walktime.csv |

来源项目：https://github.com/tristontan/StatSmith ；演出快照：ThemeParks.wiki。时长/容量的参考 URL 记录在代码及导出的演出节点中，并非本次重新核实的官方当日安排。

## 2. park_map.json：地图

| 字段 | 类型 | 含义 |
|---|---|---|
| schemaVersion | string | `1.5-uss-history-20-close`（本次地图格式未改） |
| parkId | string | universal_studios_singapore |
| graphType | string | DIRECTED_WEIGHTED_PAIRWISE，有向点对点成本 |
| timeUnit | string | minute |
| coordinateSystem | string | normalized_source_coordinates_north_up |
| historicalPeriod | string | 2023-2024 |
| simulated | boolean | true，混合历史与实验假设 |
| showScheduleDates | string[] | 演出来源快照日期 |
| showArrivalBufferMinutes / showCount | int | 10 / 3 |
| parkOpenTime / parkCloseTime | HH:mm | 10:00 / 20:00 |
| rideQueueCutoffTime / rideQueueCutoffBufferMinutes | HH:mm / int | 19:30 / 30 |
| walkingTimeSource / walkingTimeType | string | 步行来源及估算类型 |
| rideDurationsComplete | bool | 普通设施时长是否齐全 |
| rideDurationPolicy / rideDurationSource | string | 时长计算方式及来源 |
| nodes / edges | object[] | 18 节点 / 289 有向连接 |
| ipCategories / zones | object[] | 分类 ID（ipId 或 zoneId）、nameEn、nameZh |
| notes | string[] | 假设与限制 |

### 2.1 节点通用字段

| 字段 | 类型 | 含义 |
|---|---|---|
| nodeId | string | 唯一 ID；普通设施/演出也是请求 attractionId |
| nameEn / nameZh | string | 显示名称 |
| nodeType | enum | ATTRACTION（14）、SHOW（3）、PUBLIC（1） |
| zoneId / ipId | string/null | 区域/IP 分类；入口 null |
| rideDurationMinutes | int | 普通设施游玩或演出持续分钟，入口 0 |
| latitude / longitude | number/null | 经纬度；入口未知，null |
| x / y | number/null | 归一化展示坐标，北向上，非步行距离；入口 null |

普通设施附加字段：`isTheatre` (bool)，`openingTime`/`closingTime`/`queueCutoffTime` (HH:mm)，`rideDurationSeconds`/`additionalTimeSeconds`/`totalDurationSeconds` (int 秒)，`rideDurationSource` (string)。Shrek 4-D 与 Lights, Camera, Action! 仍是普通设施，并非固定场次 SHOW。

演出附加字段：`entityId` (UUID string)，`showDurationMinutes`/`arrivalBufferMinutes` (int)，`capacity` (int/null)，`capacityLimited` (bool)，`actualAttendance` (null，未知)，`snapshotStatus` (string)，`lastUpdated` (ISO timestamp/null)，`durationSource`/`capacitySource`/`scheduleSource`/`coordinateSource` (string)，`showtimes` (array)。快照 CLOSED 不是全天停运证据。

| showtimes 字段 | 类型 | 含义 |
|---|---|---|
| date | YYYY-MM-DD | 来源场次日期（不是游客日期） |
| startMinute / latestArrivalMinute / endMinute | int | 开始、最晚抵达、结束，午夜起分钟 |
| startTime / latestArrivalTime / endTime | HH:mm | 对应显示时间 |
| sourceStartTime / sourceEndTime | ISO timestamp / null | 原始 JSON 时间，结束字段可能等于开始 |

### 2.2 边

| 字段 | 类型 | 含义 |
|---|---|---|
| fromNodeId / toNodeId | string | 有向起点/终点 |
| walkingMinutes | positive int | 路线算法直接使用的成本 |
| distanceMeters | number/null | 原始路线距离；入口/演出可能无值 |
| source | string | 数据文件/显式覆盖来源 |
| straightLineDistanceMeters | number/null | 仅新增演出边的直线距离，不是道路距离 |
| estimatedTimeMinutes | number | 仅新增演出边的未取整估计 |
| dataType | string | 新增演出边为 estimated（若手动覆盖则另标记） |

17×16 + 17 = 289；没有返回入口的边；自身步行成本在 Python matrix 中为 0，不作为 JSON 边输出。勿补反向边、勿用 Dijkstra 重算点对点成本。

## 3. 设施 ID（以实际导出为准）

| nodeId | nameEn | nodeType | zoneId | ipId | duration (min) |
|---|---|---|---|---|---:|
| entrance_main | Main Entrance | PUBLIC | null | null | 0 |
| revenge_of_the_mummy | Revenge of the Mummy | ATTRACTION | ancient_egypt | mummy | 4 |
| battlestar_human | Battlestar Galactica: HUMAN | ATTRACTION | sci_fi_city | battlestar_galactica | 3 |
| battlestar_cylon | Battlestar Galactica: CYLON | ATTRACTION | sci_fi_city | battlestar_galactica | 3 |
| accelerator | Accelerator | ATTRACTION | sci_fi_city | sci_fi | 3 |
| transformers | TRANSFORMERS The Ride: The Ultimate 3D Battle | ATTRACTION | sci_fi_city | transformers | 6 |
| canopy_flyer | Canopy Flyer | ATTRACTION | lost_world | jurassic_park | 3 |
| dino_soarin | Dino-Soarin | ATTRACTION | lost_world | jurassic_park | 3 |
| jurassic_park_rapids | Jurassic Park Rapids Adventure | ATTRACTION | lost_world | jurassic_park | 6 |
| shrek_4d | Shrek 4-D Adventure | ATTRACTION | far_far_away | shrek | 14 |
| enchanted_airways | Enchanted Airways | ATTRACTION | far_far_away | shrek | 3 |
| puss_in_boots | Puss In Boots' Giant Journey | ATTRACTION | far_far_away | puss_in_boots | 3 |
| magic_potion_spin | Magic Potion Spin | ATTRACTION | far_far_away | shrek | 3 |
| treasure_hunters | Treasure Hunters | ATTRACTION | ancient_egypt | mummy | 3 |
| lights_camera_action | Lights, Camera, Action! Hosted by Steven Spielberg | ATTRACTION | new_york | film | 6 |
| waterworld | WaterWorld™ | SHOW | lost_world | waterworld | 20 |
| trolls | Trolls Hug Time Jubilee! | SHOW | hollywood | trolls | 25 |
| donkey_live | Donkey LIVE | SHOW | far_far_away | shrek | 15 |

## 4. 运营 JSON（weekday / weekend / public_holiday / ride_closure）

| 字段 | 类型 | 含义 |
|---|---|---|
| scenarioId | string | weekday, weekend, public_holiday, ride_closure |
| simulated | bool | true，统计/模拟场景，不是实时状态 |
| openTime / closeTime / queueCutoffTime | HH:mm | 10:00 / 20:00 / 19:30 |
| queueCutoffBufferMinutes / slotMinutes | int | 30 / 30 |
| historyTimeRangeInclusive | string[] | [10:00,20:00]，21个统计点 |
| source | string | 历史 CSV 文件名 |
| sourceRows | int | 本次输入总行数（不一定为原始全天记录数） |
| retainedRows / historicalDateCount | int | 此日期类型的观测行数/有数据的日期数；停运版沿用 weekday 的历史统计 |
| zeroPolicy | enum | positive_only 或 include_zero |
| timestampPolicy / waitRounding | string | 无时区视为新加坡当地时间；ceil 向上取整 |
| crowdEnabled | bool | false，不预测人流 |
| slots | array | 20 个连续半小时运营区间，每区间 14 个普通设施 |
| historicalStatistics | array | 14×21=294 条历史统计，供分析，非直接可用性状态 |
| baseScenarioId | string | 仅停运版，weekday |
| closedAttractionIds | string[] | 仅停运版，默认 [transformers] |
| closureType | string | 仅停运版，simulated_all_day |

`slots[].startTime/endTime`：HH:mm，左闭右开；`slots[].attractions`：普通设施运营数组。

| attractions 字段 | 类型 | 含义 |
|---|---|---|
| attractionId | string | 地图普通设施 ID |
| status | OPEN/CLOSED | 是否允许在该时段新入队，非官方实时状态 |
| waitMinutes | int/null | OPEN 为非负整数；CLOSED 为 null |
| reason | string | historical_estimate / no_usable_samples / queue_cutoff / simulated_ride_closure |

`no_usable_samples` 是没有可用估计而保守禁止访问，不代表真实停运；`queue_cutoff` 是模型时间限制；`simulated_ride_closure` 为显式测试停运。

| historicalStatistics 字段 | 类型 | 含义 |
|---|---|---|
| attractionId / time | string | 普通设施 ID/半小时时间点 HH:mm |
| sampleCount / positiveCount / zeroCount | int | 观测数、正值数、零值数 |
| meanIncludingZero / meanPositiveOnly | number/null | 含零/仅正值均值，无样本为 null |
| waitMinutes | int/null | 选定均值向上取整，不等于可入队状态 |

19:30 和 20:00 历史统计仍保留；最后运营区间 [19:30,20:00) 全部普通设施 CLOSED。停运版历史统计完全保留原 weekday 数据，不应据此判断是否开放；只看 slots。演出没有历史排队数据，读取地图 showtimes 并动态计算等待。

## 5. 派生数据与边界

- `uss_waittimes_1000_2000.csv`：同输入三列，仅保留范围内观测，不填补不存在的日期/时间。此次输入已筛选，输出记录一致。
- 2023–2027 节假日沿用代码内置表；其他年份需安装 holidays 并核实当地日历。
- 普通项目必须 10:00 ≤ arrival < 19:30 且 arrival + wait + duration ≤ 20:00；另检查个人预算。
- 演出 arrival ≤ start−10，完成 ≤ 闭园/预算；容量 3500/1500/null（不限容量模型假设），真实观众未知。历史演出日期与排队数据不同，不能用于声称当日真实预测。
- 停运是运营数据覆盖，不改变地图、步行、历史统计或演出场次；不模拟道路封锁。
