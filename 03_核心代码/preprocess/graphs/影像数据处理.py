"""
影像数据处理脚本
功能：将多个CSV文件中的影像特征数据转换为Image图数据格式
"""

import pandas as pd
import numpy as np
from scipy.spatial import Delaunay
import os
from pathlib import Path
from tqdm import tqdm
import warnings
warnings.filterwarnings('ignore')

# ==================== 配置参数 ====================
# 当前脚本位于 preprocess/graphs/
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# datasets 存放原始/中间数据；data/shenyang 存放模型训练运行时数据
DATASETS_ROOT = PROJECT_ROOT / 'datasets'
RUNTIME_DATA_ROOT = PROJECT_ROOT / 'data' / 'shenyang'

# 输入：影像特征 CSV 文件夹
INPUT_DIR = str(DATASETS_ROOT / 'image_features' / 'features_a')

# 输入：有效街区 UID 列表，保证 Image 图与 POI/Street 图对齐
VALID_BLOCKS_PATH = str(DATASETS_ROOT / 'temp' / 'valid_blocks_reSort.csv')

# 输出：写成 PyG raw 格式，供 dataload.py 的 ImageDatset 读取和缓存。
OUTPUT_DIR = str(RUNTIME_DATA_ROOT / 'Image graph' / 'raw')

# 确保输出目录存在
os.makedirs(OUTPUT_DIR, exist_ok=True)

def normalize_columns(columns):
    return [str(col).strip().replace('\ufeff', '') for col in columns]

def infer_column_layout(columns):
    cleaned_columns = normalize_columns(columns)
    if len(cleaned_columns) < 4:
        raise ValueError(
            "影像特征CSV至少需要4列：前三列为 UID/X/Y，其余列为特征列"
        )
    uid_col, x_col, y_col = cleaned_columns[:3]
    feature_cols = cleaned_columns[3:]
    return cleaned_columns, uid_col, x_col, y_col, feature_cols

print("=" * 60)
print("影像数据处理脚本")
print("=" * 60)

# ==================== 步骤1：读取有效街区列表 ====================
print("\n[步骤1] 读取有效街区列表...")
valid_blocks = pd.read_csv(VALID_BLOCKS_PATH)
valid_uids = set(valid_blocks['UID'].astype(int))
unique_uids = sorted(valid_uids)
print(f"有效街区数量：{len(valid_uids)}")

# ==================== 步骤2：扫描文件与UID范围 ====================
print("\n[步骤2] 扫描CSV文件与UID范围...")

all_files = [f for f in os.listdir(INPUT_DIR) if f.endswith('.csv')]
all_files.sort()

file_infos = []
available_uids = set()
feature_cols = None
reference_prefix_cols = None

for file in all_files:
    file_path = os.path.join(INPUT_DIR, file)
    header_df = pd.read_csv(file_path, nrows=0)
    raw_columns = list(header_df.columns)
    cleaned_columns, uid_col, x_col, y_col, file_feature_cols = infer_column_layout(raw_columns)

    if feature_cols is None:
        feature_cols = file_feature_cols
        reference_prefix_cols = [uid_col, x_col, y_col]
        print(f"检测到列布局：前3列={reference_prefix_cols}，特征列数量={len(feature_cols)}")
    elif file_feature_cols != feature_cols:
        missing_cols = [col for col in feature_cols if col not in file_feature_cols]
        extra_cols = [col for col in file_feature_cols if col not in feature_cols]
        print(
            f"警告：文件 {file} 的特征列与基准不一致，缺少 {len(missing_cols)} 列，新增 {len(extra_cols)} 列；处理时将按基准特征列对齐"
        )

    uid_df = pd.read_csv(file_path, usecols=[raw_columns[0]])
    uid_df.columns = [uid_col]
    uid_series = pd.to_numeric(uid_df[uid_col], errors='coerce').dropna().astype(int)
    file_uids = sorted(set(uid_series.tolist()) & valid_uids)

    if not file_uids:
        continue

    available_uids.update(file_uids)
    file_infos.append({
        'file': file,
        'path': file_path,
        'uids': file_uids,
        'min_uid': file_uids[0],
        'max_uid': file_uids[-1],
    })
    print(f"{file}: UID {file_uids[0]} - {file_uids[-1]} ({len(file_uids)} 个)")

if feature_cols is None:
    raise ValueError(f"在 {INPUT_DIR} 中没有找到可用的影像特征CSV文件")

file_infos.sort(key=lambda item: item['min_uid'])

previous_max_uid = -1
for info in file_infos:
    if info['min_uid'] <= previous_max_uid:
        raise ValueError(
            f"CSV 文件的UID范围存在重叠或乱序，无法安全按文件顺序输出：{info['file']}"
        )
    previous_max_uid = info['max_uid']

missing_uids = set(unique_uids) - available_uids
print(f"找到 {len(available_uids)} 个UID的数据映射")
print(f"将使用 {len(feature_cols)} 个特征列，规则为：前3列是UID/X/Y，后续列全部作为节点特征")
if missing_uids:
    print(f"警告：{len(missing_uids)} 个UID没有影像数据: {sorted(list(missing_uids))[:10]}")

def build_default_graph(feature_dim, graph_idx, node_offset):
    node_features = np.zeros((1, feature_dim), dtype=float)
    node_indicators = np.array([graph_idx], dtype=int)
    graph_labels = np.array([0.0], dtype=float)
    edges = np.array([[node_offset, node_offset]], dtype=int)
    return node_features, node_indicators, graph_labels, edges

def flush_chunks(feature_handle, indicator_handle, label_handle, edge_handle,
                 feature_chunks, indicator_chunks, label_chunks, edge_chunks):
    if feature_chunks:
        np.savetxt(feature_handle, np.vstack(feature_chunks), fmt='%.6f', delimiter=',')
    if indicator_chunks:
        np.savetxt(indicator_handle, np.concatenate(indicator_chunks), fmt='%d')
    if label_chunks:
        np.savetxt(label_handle, np.concatenate(label_chunks), fmt='%.1f')
    if edge_chunks:
        np.savetxt(edge_handle, np.vstack(edge_chunks), fmt='%d', delimiter=',')

def build_edges(coords):
    num_nodes = len(coords)
    if num_nodes >= 3:
        try:
            tri = Delaunay(coords)
            edges_set = set()
            for simplex in tri.simplices:
                edges_set.add(tuple(sorted([simplex[0], simplex[1]])))
                edges_set.add(tuple(sorted([simplex[1], simplex[2]])))
                edges_set.add(tuple(sorted([simplex[2], simplex[0]])))
            return sorted(edges_set)
        except Exception:
            return [(i, j) for i in range(num_nodes) for j in range(i + 1, num_nodes)]
    if num_nodes == 2:
        return [(0, 1)]
    return [(0, 0)]

# ==================== 步骤3：按文件分批处理并直接写盘 ====================
print("\n[步骤3] 按文件分批处理并直接写盘...")

edges_path = os.path.join(OUTPUT_DIR, 'edges.txt')
node_features_path = os.path.join(OUTPUT_DIR, 'node_features.txt')
graph_indicator_path = os.path.join(OUTPUT_DIR, 'graph_indicator.txt')
graph_labels_path = os.path.join(OUTPUT_DIR, 'graph_labels.txt')

graph_idx = 0
uid_cursor = 0
node_offset = 0
total_nodes = 0
total_edges = 0

with open(edges_path, 'w', encoding='utf-8') as edge_handle, \
     open(node_features_path, 'w', encoding='utf-8') as feature_handle, \
     open(graph_indicator_path, 'w', encoding='utf-8') as indicator_handle, \
     open(graph_labels_path, 'w', encoding='utf-8') as label_handle:

    for info in tqdm(file_infos, desc="处理文件"):
        df = pd.read_csv(info['path'])
        cleaned_columns, uid_col, x_col, y_col, file_feature_cols = infer_column_layout(df.columns)
        df.columns = cleaned_columns
        df[uid_col] = pd.to_numeric(df[uid_col], errors='coerce')
        df = df.dropna(subset=[uid_col])
        df[uid_col] = df[uid_col].astype(int)
        df = df[df[uid_col].isin(info['uids'])].copy()

        if df.empty:
            continue

        grouped = df.groupby(uid_col, sort=True)
        file_feature_chunks = []
        file_indicator_chunks = []
        file_label_chunks = []
        file_edge_chunks = []

        for uid, uid_data in grouped:
            while uid_cursor < len(unique_uids) and unique_uids[uid_cursor] < uid:
                default_features, default_indicators, default_labels, default_edges = build_default_graph(
                    len(feature_cols), graph_idx, node_offset
                )
                file_feature_chunks.append(default_features)
                file_indicator_chunks.append(default_indicators)
                file_label_chunks.append(default_labels)
                file_edge_chunks.append(default_edges)
                node_offset += 1
                nodes_added = 1
                edges_added = 1
                total_nodes += nodes_added
                total_edges += edges_added
                graph_idx += 1
                uid_cursor += 1

            if uid_cursor >= len(unique_uids) or unique_uids[uid_cursor] != uid:
                continue

            node_features = (
                uid_data.reindex(columns=feature_cols, fill_value=0.0)
                .apply(pd.to_numeric, errors='coerce')
                .fillna(0.0)
                .values
            )
            coords = (
                uid_data[[x_col, y_col]]
                .apply(pd.to_numeric, errors='coerce')
                .fillna(0.0)
                .values
            )
            local_edges = build_edges(coords)
            global_edges = np.array(
                [[node_offset + src, node_offset + dst] for src, dst in local_edges],
                dtype=int
            )

            file_feature_chunks.append(node_features)
            file_indicator_chunks.append(np.full(len(uid_data), graph_idx, dtype=int))
            file_label_chunks.append(np.array([0.0], dtype=float))
            file_edge_chunks.append(global_edges)

            total_nodes += len(uid_data)
            total_edges += len(local_edges)
            node_offset += len(uid_data)
            graph_idx += 1
            uid_cursor += 1

        flush_chunks(
            feature_handle, indicator_handle, label_handle, edge_handle,
            file_feature_chunks, file_indicator_chunks, file_label_chunks, file_edge_chunks
        )
        del df

    tail_feature_chunks = []
    tail_indicator_chunks = []
    tail_label_chunks = []
    tail_edge_chunks = []
    while uid_cursor < len(unique_uids):
        default_features, default_indicators, default_labels, default_edges = build_default_graph(
            len(feature_cols), graph_idx, node_offset
        )
        tail_feature_chunks.append(default_features)
        tail_indicator_chunks.append(default_indicators)
        tail_label_chunks.append(default_labels)
        tail_edge_chunks.append(default_edges)
        node_offset += 1
        nodes_added = 1
        edges_added = 1
        total_nodes += nodes_added
        total_edges += edges_added
        graph_idx += 1
        uid_cursor += 1

    flush_chunks(
        feature_handle, indicator_handle, label_handle, edge_handle,
        tail_feature_chunks, tail_indicator_chunks, tail_label_chunks, tail_edge_chunks
    )

print(f"\n图构建完成！")
print(f"总节点数：{total_nodes}")
print(f"总边数：{total_edges}")
print(f"总图数：{graph_idx}")

# ==================== 步骤4：输出文件总结 ====================
print("\n[步骤4] 数据文件已直接写出...")
print(f"[OK] 保存边列表：{total_edges} 条边 -> edges.txt")
print(f"[OK] 保存节点特征：{total_nodes} 个节点 -> node_features.txt")
print(f"[OK] 保存节点映射：{total_nodes} 个节点 -> graph_indicator.txt")
print(f"[OK] 保存图标签：{graph_idx} 个图 -> graph_labels.txt")

print("\n" + "=" * 60)
print("影像数据处理完成！")
print("=" * 60)
