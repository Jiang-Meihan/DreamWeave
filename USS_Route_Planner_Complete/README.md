# Universal Studios Singapore Route Planner — Complete

本目录包含网页、Flask API、园区地图、动态排队预测、路线风险分类与离线对比实验。网页可选 SA、SA+DT 或 SA+MLP，每次返回 Relaxed 和 Full 两种模式。默认选普通 SA，便于同条件对照。

## 启动和检查

在本目录执行：

```text
python -m pip install -r requirements.txt
python app.py
python -m unittest discover -s tests
```

启动后访问 http://127.0.0.1:5000 。测试在另一个终端执行。模型加载依赖仓库随附的 `output/forecast_model.npz` 和 `output/risk_models.pkl`。

网页按工作日、周末或节假日构造一个固定种子的模拟案例。规划时只读取入园前已释放的模拟观测并估计后续等待。网页返回这一次规划的行程。逐站更新并重新规划的对比实验由 `validation/algorithm_comparison.py` 负责；网页没有接入实时运营数据。页面展示的排队、休息和体验分钟数不包含模型风险惩罚。

## 实验

在独立工作副本运行，脚本会重写该副本下的 `output/` 实验结果：

```text
python validation/algorithm_comparison.py --workers 1
python validation/ablation_study.py
```

省略 `--reuse-models` 会从头训练两种风险分类器。本演示只加载 Git 中已核对的模型工件；训练后要替换网页使用的模型时，重新核对工件并更新 `app.py` 中的 Git blob 标识。

## API

- `GET /api/v1/map` 返回本目录的 USS 地图。
- `POST /api/v1/route-recommendations` 接收 `dayType`、`startTime`、`endTime`、`mustPlayIds`、可选的 `simulateClosure` 及 `algorithm`（`sa`、`sa_dt`、`sa_mlp`）。
- 返回两种模式的状态与逐站明细。搜索未找到候选路线时返回 `SEARCH_FAILED`。必玩项目已模拟停运时返回 `NO_FEASIBLE_ROUTE` 及具体项目。
