# 游乐园导览系统 · 1 号第二次交付

Flask 后端首版。提供小地图和一条省时路线，返回逐站明细、停运警告以及无解提示。接口及联调用例见 [接口说明.md](接口说明.md) 和 `examples/`。

## Windows 启动

解压，在含有 `app.py` 的目录打开 PowerShell。需要 Python 3.10 或以上版本。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

如果电脑使用 `py` 启动 Python，把第一行的 `python` 换成 `py`。启动后用同一台电脑另开一个 PowerShell：

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/v1/map
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:5000/api/v1/route-recommendations' -ContentType 'application/json' -InFile .\examples\01_two_required.request.json | ConvertTo-Json -Depth 9
```

本地验证：`.\.venv\Scripts\python.exe verify.py`。仅验证业务逻辑时可加 `--service-only`，此模式只需要 Python 标准库。

## 地图和前端读取方式

5、6 号从 **GET /api/v1/map** 读同一份地图，使用 `nodes` 的 `nodeId`、`x/y`、`ipId` 和名称展示设施，`edges` 用来画底图。用推荐结果 `stops[].attractionId` 对应地图 `nodeId` 标记站序。首版标站序和每段步行分钟。把前端 `index.html` 放到 `frontend/`，CSS/JS 可用 `/static/文件名`，页面通过同源的相对路径调用 API。

## 正式联调接入

- **4 号**：当前 `data/demo_*.json` 按《PAI 文字交付.pdf》里的三设施、九条路段和普通日排队表复建。坐标和更新时间为联调用示例。拿到实际 `mini_map.json` 和 `mini_normal_day.json` 后配置下面的路径。后端启动时加载地图，运营数据每次推荐请求重新加载。数据字段及支持格式见 接口说明.md。
- **2 号**：当前启动页会显示 `reference_search`，表示用小地图参考搜索。收到 2 号模块后，写一个同目录的 `team_adapter.py`，导出 `recommend_shortest(park_map, operations, request)`，在内部调用 2 号的实际入口，返回按游玩顺序排列的设施 ID 列表（或含 `attractionIds` 的字典）。没有路线时返回 Python 的 `None`。输入定义见 接口说明.md。配置模块名后，启动页会显示 `team_module`。
- 验收前用正式两份 JSON 和正式模块跑例子，核对返回的设施顺序、逐站时间和警告。

```powershell
$env:PARK_MAP_FILE = '.\data\mini_map.json'
$env:PARK_OPERATIONS_FILE = '.\data\mini_normal_day.json'
$env:PARK_PLANNER_MODULE = 'team_adapter'
.\.venv\Scripts\python.exe app.py
```
