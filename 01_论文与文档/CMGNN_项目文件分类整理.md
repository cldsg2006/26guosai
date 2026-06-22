# CMGNN 比赛项目文件分类整理

> 面向比赛提交前的文件整理 — 共 10 大类，含文件说明与用途

---

## 文件总览

| 类别 | 文件数 | 总大小 | 说明 |
|------|:-----:|--------|------|
| 01_核心模型与权重 | 3 | ~162 KB | 训练好的 .pth 模型文件 |
| 02_训练与推理代码 | 8 | ~120 KB | 模型定义、训练、推理、服务 |
| 03_数据预处理脚本 | 14 | ~55 KB | 原始数据 → PyG图数据 |
| 04_评估与可视化 | 12 | ~45 KB | 精度评估、可视化、导出前端数据 |
| 05_配置文件 | 5 | ~4 KB | yaml配置、bat启动脚本 |
| 06_前端数据文件 | 7 | ~90 MB | 供前端平台展示的JSON数据 |
| 07_训练中间产物 | ~100 | ~10 GB | data/ 目录下的图数据、分片、训练报告 |
| 08_生成文档 | 6 | ~200 KB | 比赛论文、介绍文档、技术路线图 |
| 09_项目说明文档 | 8 | ~30 KB | 技术流程、对接文档、汇报 |
| 10_原始数据集 | ~40 | ~13 GB | datasets/ 原始shapefile、TIF、CSV |

---

## 01_核心模型与权重（3 个 .pth 文件）

| 文件 | 大小 | 用途 | 架构 |
|------|------|------|------|
| `best_model_regression.pth` | 120 KB | 碳排预测主模型 | GCNConv×2 + SAGEConv×2 + CLIP + SAGEConv, 29,122 参数 |
| `data/shenyang/gcnn_model_temp.pth` | 21 KB | 温度预测模型 | GCNConv×2 → Linear, 4,545 参数 |
| `data/shenyang/gcnn_model_wind.pth` | 21 KB | 风速预测模型 | GCNConv×2 → Linear, 4,545 参数 |

**模型加载方式**：
```python
import torch
model = torch.load('best_model_regression.pth', map_location='cpu', weights_only=False)
```

---

## 02_训练与推理代码（8 个 .py 文件）

| 文件 | 大小 | 功能 | 依赖环境 |
|------|------|------|----------|
| `MutilGNN.py` | 30 KB | 模型定义 + 训练主循环 + 损失计算 | cmgnn |
| `dataload.py` | 19 KB | PyG数据加载器 (ShardedTxtGraphDataset) | cmgnn |
| `inference_engine.py` | 15 KB | 推理引擎 (GNTrans类 + 评估 + 基线模型) | cmgnn |
| `model_server.py` | 41 KB | FastAPI后端服务器 (13 REST + 1 WebSocket) | cmgnn |
| `train_model.py` | 6.9 KB | 独立训练脚本入口 | cmgnn |
| `model_evaluate.py` | 2.4 KB | 模型精度评估 | cmgnn |
| `target_transform.py` | 3.7 KB | 目标变换 (sqrt/log/boxcox) | cmgnn |
| `graph_loader.py` | 3.3 KB | 图数据加载辅助 | cmgnn |

**启动命令**：`conda activate cmgnn && python model_server.py` 或双击 `start_cmgnn_server.bat`

---

## 03_数据预处理脚本（14 个脚本）

### 3.1 图构建 (preprocess/ 目录)

| 文件 | 大小 | 输入 | 输出 |
|------|------|------|------|
| `preprocess/graphs/POI数据处理.py` | 8.3 KB | 沈阳市POI完整数据.shp + 街区shp | `data/shenyang/POI graph/raw/` |
| `preprocess/graphs/影像数据处理.py` | 11 KB | 影像特征CSV (DINOv2) | `data/shenyang/Image graph/raw/` |
| `preprocess/graphs/建筑数据处理.py` | 1.6 KB | 建筑轮廓shp | 街区建筑特征CSV |
| `preprocess/carbon/ODIAC空间一致性匹配.py` | 30 KB | ODIAC TIF + 街区shp | `block_carbon_odiac.csv` + `shenyang_edge.csv` + `shenyang_feature.csv` |

### 3.2 特征工程

| 文件 | 大小 | 功能 |
|------|------|------|
| `step1_merge_all_features.py` | 4.6 KB | 合并 POI/建筑/影像/ODIAC 全特征 |
| `step2_prepare_labels.py` | 4.6 KB | 生成训练标签 (碳/温/风) |
| `convert_to_pyg.py` | 6.0 KB | CSV → PyG Data 对象 |
| `process_nc_to_csv.py` | 3.7 KB | NetCDF (ERA5) → CSV |
| `make_node_features.py` | 1.4 KB | 街区节点特征构建 |
| `build_scenario_make.py` | 6.9 KB | 场景仿真参数构建 |
| `build_temp_scenario.py` | 7.7 KB | 温度场景构建 |
| `merge_feature.py` | 673 B | 多源特征横向拼接 |
| `merge_wind.py` | 549 B | 风速数据合并 |
| `calc_wind.py` | 1.2 KB | 风速计算 |

---

## 04_评估与可视化（12 个脚本）

| 文件 | 大小 | 功能 | 产物 |
|------|------|------|------|
| `export_for_frontend.py` | 1.2 KB | 导出前端用碳排JSON | `carbon_data_for_frontend.json` |
| `export_cesium_data.py` | 2.6 KB | 导出Cesium三维数据 | `block_data_for_cesium.json` |
| `export_temp_json.py` | 5.9 KB | 导出温度预测JSON | `temp_prediction_result.json` |
| `export_wind_json.py` | 5.7 KB | 导出风速预测JSON | `wind_prediction_result.json` |
| `visualize_carbon_map.py` | 5.9 KB | 碳排热力图可视化 | — |
| `evaluate_and_visualize.py` | 9.4 KB | 综合评估+可视化 | `CMGNN模型精度评价完整表.xlsx` |
| `evaluate_temp.py` | 9.6 KB | 温度预测评估 | — |
| `calculate_error_grade.py` | 2.5 KB | 误差分级 A/B/C/D | `carbon_with_error.csv` |
| `json2csv.py` | 451 B | JSON→CSV转换 | — |
| `save_output.py` | 862 B | 模型输出保存 | — |
| `check_building_features.py` | 1.4 KB | 建筑特征完整性检查 | — |
| `check_nc_files.py` | 2.1 KB | NetCDF文件校验 | — |

---

## 05_配置文件（5 个）

| 文件 | 大小 | 用途 |
|------|------|------|
| `dataload_config.yaml` | 157 B | 数据加载配置 (target column index等) |
| `mgnn_config.yaml` | 712 B | 模型训练配置 (hidden_channels, lr, target_transform等) |
| `env_cmgnn.yml` | 987 B | Conda环境导出 (torch 2.5.1+cu121 + PyG 2.5.2) |
| `project_config.py` | 1.8 KB | 项目级常量配置 |
| `start_cmgnn_server.bat` | 1.3 KB | 一键启动脚本 (激活conda → 启动FastAPI) |

---

## 06_前端数据文件（7 个 JSON）

| 文件 | 大小 | 内容 | 对应前端模块 |
|------|------|------|-------------|
| `carbon_data_for_frontend.json` | 223 KB | 2886街区碳排 GeoJSON | 碳排热力图 / Leaflet |
| `building_data_for_frontend.json` | 527 KB | 街区建筑参数 GeoJSON | 建筑指标面板 |
| `block_data_for_cesium.json` | 7.1 MB | 碳排+建筑+geometry WKT | Cesium 3D 地球 |
| `temp_prediction_result.json` | 41 MB | 820,512点温度预测 | 温度热力图 |
| `wind_prediction_result.json` | 41 MB | 820,512点风速预测 | 风场可视化 |
| `true_by_uid.json` | 147 KB | 2886街区真实碳排 (UID→value) | 精度对比图表 |
| `pred_by_uid.json` | 147 KB | 2886街区预测碳排 (UID→value) | 精度对比图表 |

---

## 07_训练中间产物（data/shenyang/ 目录）

### 7.1 图数据原始文件 (raw/)

| 路径 | 大小 | 说明 |
|------|------|------|
| `data/shenyang/POI graph/raw/` | 158 MB | POI Delaunay 三角网图 (含备份) |
| ├ `node_features.txt` | 139 MB | POI节点 one-hot 特征 |
| ├ `edges.txt` | 13 MB | POI节点边列表 |
| ├ `graph_indicator.txt` | 1.9 MB | 节点→街区归属 |
| └ `graph_labels.txt` | 15 KB | 占位标签 |

| 路径 | 大小 | 说明 |
|------|------|------|
| `data/shenyang/Image graph/raw/` | 6.5 GB | DINOv2 影像特征图 (含备份) |
| ├ `node_features.txt` | 3.9 GB | DINOv2 影像特征 (29维) |
| ├ `edges.txt` | 745 MB | 影像节点边列表 |
| └ `graph_indicator.txt` | 80 MB | 节点→街区归属 |

### 7.2 PyG 分片缓存 (.pt)

| 路径 | 文件数 | 总大小 | 说明 |
|------|:-----:|--------|------|
| `data/shenyang/POI/` | 17 | ~86 MB | POI 图分片缓存 (每个shard约410KB×12 + 1个82MB) |
| `data/shenyang/Image/` | 75 | ~618 MB | Image 图分片缓存 (每shard 0.6~77MB) |

### 7.3 训练数据文件

| 文件 | 大小 | 说明 |
|------|------|------|
| `shenyang_edge.csv` | 1.4 MB | Street 图邻接边 (街区空间邻接关系) |
| `shenyang_feature.csv` | **5.0 GB** | 街区全特征表 (POI+建筑+影像+碳排+...) |
| `shenyang_feature_with_wind.csv` | **5.0 GB** | 含风场的全特征表 |
| `shenyang_train.csv` | 13 KB | 训练集 UID 索引 |
| `shenyang_test.csv` | 3.3 KB | 测试集 UID 索引 |
| `block_carbon_odiac.csv` | 688 KB | ODIAC碳排分配结果 (23列完整信息) |
| `block_building_features.csv` | 87 KB | 街区建筑统计特征 |
| `node_feature_wind_temp.csv` | 23 MB | 风温分支节点特征 |
| `label_温分支.csv` | 2.7 MB | 温度训练标签 |
| `label_风分支.csv` | 2.1 MB | 风速训练标签 |

### 7.4 训练输出

| 文件 | 大小 | 说明 |
|------|------|------|
| `shenyang_training_report.csv` | 37 KB | 100轮训练全指标日志 |
| `shenyang_regression_results.csv` | 156 KB | 2886街区逐样本预测 |
| `carbon_with_error.csv` | 148 KB | 含误差等级的碳排结果 |

---

## 08_生成文档（6 个）

| 文件 | 大小 | 说明 |
|------|------|------|
| `CMGNN_项目参赛论文.docx` | 66 KB | 8章完整学术论文 (匿名化) |
| `CMGNN_比赛介绍文档.docx` | 50 KB | 比赛介绍文档 (8章 + 附录) |
| `CMGNN_技术路线图.drawio` | 43 KB | 五阶段技术路线图 (draw.io格式) |
| `CMGNN_训练结果展示文档.md` | 当前 | 训练结果完整展示 |
| `CMGNN_项目文件分类整理.md` | 当前 | 本文件 |
| `CMGNN模型精度评价完整表.xlsx` | 5.8 KB | 精度评价Excel |

### 文档生成脚本

| 文件 | 大小 | 功能 |
|------|------|------|
| `generate_paper.py` | 66 KB | 参赛论文字生成脚本 (950行) |
| `generate_competition_doc.py` | 30 KB | 比赛介绍文档生成脚本 |

---

## 09_项目说明文档（8 个）

| 文件 | 大小 | 说明 |
|------|------|------|
| `前端对接文档_陈嘉礡.md` | 27 KB | 前端API对接完整说明 (13端点+TypeScript类型) |
| `docs/多模态图神经网络技术流程.md` | 8.4 KB | 数据流+模型架构技术文档 |
| `docs/node_feature_spec.md` | 1.5 KB | 节点特征说明 |
| `docs/edge_feature_spec.md` | 464 B | 边特征说明 |
| `docs/model_output_spec.md` | 678 B | 模型输出格式说明 |
| `项目速览.txt` | 338 B | 快速上手指引 |
| `环境复现步骤.txt` | 1.9 KB | 环境安装步骤 |
| `汇报工作文档.txt` | 467 B | 项目一句话总结 |
| `edge_feature_spec.md` | 559 B | 边特征规格 |
| `model_result_index.txt` | 96 B | 模型评价指标速查 |
| `fake_output.json` | 1.2 KB | 测试用假数据 |

---

## 10_原始数据集（datasets/ 目录，~13 GB）

| 目录 | 文件数 | 主要内容 | 用途 |
|------|:-----:|----------|------|
| `datasets/urban_block_data/` | 5 | 沈阳市街区边界 shp | 街区空间范围定义 |
| `datasets/poi_data/` | 6 | 沈阳市POI完整数据 shp | POI图节点特征来源 |
| `datasets/image_features/` | 21 | DINOv2 影像特征 CSV | Image图节点特征来源 |
| `datasets/ODIAC_2023/` | 1 | 2023年度ODIAC碳排 TIF | 碳排监督标签来源 |
| `datasets/CMAB/` | 5 | 中国气象局再分析数据 | 温度/风场数据 |
| `datasets/temp/` | 3 | 中间处理数据 | 预处理缓存 |
| `docs/数据备份/` | — | 预处理备份数据 | 数据安全副本 |

---

## 项目启动顺序

```text
1. 解压原始数据
   解压 datasets/* 中的压缩包
   解压 data/shenyang/POI graph/raw/raw.zip
   解压 data/shenyang/Image graph/raw/raw.zip

2. 激活环境
   conda activate cmgnn

3. 启动后端服务器
   双击 start_cmgnn_server.bat
   或 python model_server.py

4. 访问 API 文档
   http://localhost:8802/docs

5. 前端平台
   连接 http://192.168.134.71:8802 获取数据
```

---

## 建议的提交目录结构

```text
CMGNN_比赛提交/
├── 01_论文与文档/
│   ├── CMGNN_项目参赛论文.docx
│   ├── CMGNN_比赛介绍文档.docx
│   ├── CMGNN_技术路线图.drawio
│   └── CMGNN_训练结果展示文档.md
├── 02_模型权重/
│   ├── best_model_regression.pth
│   ├── gcnn_model_temp.pth
│   └── gcnn_model_wind.pth
├── 03_核心代码/
│   ├── MutilGNN.py
│   ├── dataload.py
│   ├── inference_engine.py
│   ├── model_server.py
│   ├── train_model.py
│   ├── target_transform.py
│   └── preprocess/
├── 04_配置与启动/
│   ├── dataload_config.yaml
│   ├── mgnn_config.yaml
│   ├── env_cmgnn.yml
│   └── start_cmgnn_server.bat
├── 05_训练结果/
│   ├── shenyang_training_report.csv
│   ├── shenyang_regression_results.csv
│   ├── carbon_with_error.csv
│   └── CMGNN模型精度评价完整表.xlsx
├── 06_前端数据(示例)/
│   ├── carbon_data_for_frontend.json
│   └── block_data_for_cesium.json
└── 07_环境与说明/
    ├── 环境复现步骤.txt
    ├── 项目速览.txt
    └── 前端对接文档.md
```

---

*整理时间: 2026-06-10 | CMGNN 项目团队*
