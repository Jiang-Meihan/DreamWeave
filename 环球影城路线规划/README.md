# 新加坡环球影城路线规划

这套项目使用新加坡环球影城的设施与演出数据，以及工作日、周末和节假日历史排队均值。停运是可选的模拟场景，演出采用历史场次示例。地图连线表示到访顺序。

## 启动

需要 Python 3.10 或更新版本。在本目录打开终端：

```text
python -m pip install -r requirements.txt
python app.py
```

浏览器打开 http://127.0.0.1:5000/。选择日期类型、入园与离园时间、至少一个必玩项目，然后生成两种行程。网页当前使用 Beam Search 作为联调默认。六种算法仍可在离线实验里比较。

## 文件位置

| 路径 | 内容 |
|---|---|
| `app.py`、`web/` | Flask API、表单、结果页、响应式样式与 6 号地图渲染器 |
| `rules/`、`algorithms/` | USS 请求规则、数据加载、路线成本及六种搜索方法 |
| `data/`、`output/` | 原始输入、生成的地图与运营数据、已有实验记录 |
| `validation/`、`tests/` | 算法比较、剪枝比较和网页 API 冒烟测试 |

## 接口与验证

- `GET /api/v1/map` 返回 USS 地图。
- `POST /api/v1/route-recommendations` 接受以下 JSON，请求一次返回轻松和充实两种结果：

```json
{"dayType":"weekday","startTime":"10:00","endTime":"16:00","mustPlayIds":["revenge_of_the_mummy"],"simulateClosure":false}
```

每种结果的 `status` 为 `OK`、`NO_FEASIBLE_ROUTE` 或 `SEARCH_FAILED`。接口保留模拟停运的原因，逐站返回步行、等待、体验与休息用时。

```text
python -m unittest discover -s tests
python validation/algorithm_comparison.py --max-cases 12 --runs 3
python validation/pruning_comparison.py
```

现有 `cases12_runs1` 输出记录的是首轮实验。新版比较脚本另记运行时间、搜索状态、评估次数、搜索上限和最优性标记。评估次数按各算法实现统计，横向比较时同时看实际运行时间与路线质量。
