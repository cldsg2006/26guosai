"""
POI 数据处理脚本
功能：将原始 POI shapefile 处理成 POI 图数据格式
流程：空间连接 → 筛选功能区 → POI分类 → 独热编码 → 构建Delaunay三角网
"""

import geopandas as gpd
import pandas as pd
import numpy as np
from scipy.spatial import Delaunay
from sklearn.preprocessing import OneHotEncoder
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

# 输入：街区 shp，UID 范围与 Image/Street 图保持一致
BLOCK_SHP = str(DATASETS_ROOT / 'urban_block_data' / 'sy_main_260208_resort.shp')

# 输入：POI 点数据 shp，后续会通过空间连接分配到街区
POI_SHP = str(DATASETS_ROOT / 'poi_data' / 'shapefile' / '沈阳市POI完整数据.shp')

# 输出路径
OUTPUT_DIR = str(RUNTIME_DATA_ROOT / 'POI graph' / 'raw')
TEMP_DIR = str(DATASETS_ROOT / 'temp')

# 有效街区列表
VALID_BLOCKS_PATH = str(DATASETS_ROOT / 'temp' / 'valid_blocks_reSort.csv')

# 确保输出目录存在
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

print("=" * 60)
print("POI 数据处理脚本")
print("=" * 60)

# ==================== 步骤1：读取数据 ====================
print("\n[步骤1] 读取街区和POI数据...")

# 读取街区数据
blocks_gdf = gpd.read_file(BLOCK_SHP)
print(f"街区数量：{len(blocks_gdf)}")
print(f"街区列名：{blocks_gdf.columns.tolist()}")

# 读取POI数据（设置环境变量处理编码）
import os
os.environ['SHAPE_ENCODING'] = 'gbk'
poi_gdf = gpd.read_file(POI_SHP)
print(f"POI 数量：{len(poi_gdf)}")

# 确保坐标系一致
if blocks_gdf.crs != poi_gdf.crs:
    print(f"警告：坐标系不一致，正在转换...")
    poi_gdf = poi_gdf.to_crs(blocks_gdf.crs)
    print("坐标系转换完成")

# ==================== 步骤2：空间连接 ====================
print("\n[步骤2] 空间连接：将POI分配到对应街区...")

# 空间连接（POI点落在哪个街区内）
poi_with_block = gpd.sjoin(poi_gdf, blocks_gdf[['value', 'geometry']],
                            how='left', predicate='within')

# 统计每个街区的POI数量
poi_counts = poi_with_block['value'].value_counts()
print(f"有POI的街区数量：{len(poi_counts)}")
print(f"POI数量统计：最小={poi_counts.min()}, 最大={poi_counts.max()}, 平均={poi_counts.mean():.2f}")

# ==================== 步骤3：读取有效街区列表 ====================
print("\n[步骤3] 读取已筛选的有效街区列表...")

# 直接使用已筛选的街区列表（避免重复筛选）
valid_blocks_df = pd.read_csv(VALID_BLOCKS_PATH)
valid_blocks = valid_blocks_df['UID'].astype(int).tolist()
print(f"有效街区数量：{len(valid_blocks)}")
print(f"UID范围：{min(valid_blocks)} - {max(valid_blocks)}")

# 只保留有效街区的POI
poi_filtered = poi_with_block[poi_with_block['value'].isin(valid_blocks)].copy()
print(f"筛选后的POI数量：{len(poi_filtered)}")

# ==================== 步骤4：POI分类 ====================
print("\n[步骤4] POI分类...")

# 提取POI类别（使用中类 - 方案B，~215维）
poi_filtered['category'] = poi_filtered['type'].str.split(';').str[1].fillna('未知')

# 统计类别
category_counts = poi_filtered['category'].value_counts()
print(f"POI类别数量：{len(category_counts)}")

# 保存类别统计
category_counts.to_csv(os.path.join(TEMP_DIR, 'poi_categories.csv'), header=['count'])

# ==================== 步骤5：独热编码 ====================
print("\n[步骤5] POI独热编码...")

# 对类别进行独热编码
encoder = OneHotEncoder(sparse_output=False, handle_unknown='ignore')
poi_categories = poi_filtered[['category']].values
poi_onehot = encoder.fit_transform(poi_categories)

print(f"独热编码维度：{poi_onehot.shape}")

# 将独热编码添加到POI数据
poi_filtered = poi_filtered.reset_index(drop=True)
for i in range(poi_onehot.shape[1]):
    poi_filtered[f'cat_{i}'] = poi_onehot[:, i]

# 保存编码器
import pickle
with open(os.path.join(TEMP_DIR, 'poi_encoder.pkl'), 'wb') as f:
    pickle.dump(encoder, f)

# ==================== 步骤6：构建POI图 ====================
print("\n[步骤6] 构建POI图（Delaunay三角网）...")

# 初始化存储结构
all_edges = []
all_node_features = []
all_node_indicators = []
all_graph_labels = []

node_offset = 0

# 特征列（独热编码列）
feature_cols = [f'cat_{i}' for i in range(poi_onehot.shape[1])]

# 按UID分组处理（使用排序后的UID，确保与Image数据对齐）
unique_uids = sorted(valid_blocks)
print(f"开始处理 {len(unique_uids)} 个街区...")

for graph_idx, uid in enumerate(tqdm(unique_uids, desc="构建图")):
    # 获取当前街区的所有POI
    uid_pois = poi_filtered[poi_filtered['value'] == uid].copy()
    num_nodes = len(uid_pois)

    # ==============================================
    # 【修复】没有POI的街区，自动生成空图，保证数量一致
    # ==============================================
    if num_nodes == 0:
        num_nodes = 1
        node_features = np.zeros((num_nodes, len(feature_cols)))
        all_node_features.append(node_features)
        all_node_indicators.append(np.array([graph_idx]))
        all_graph_labels.append(0.0)
        all_edges.append([node_offset, node_offset])
        node_offset += num_nodes
        continue

    # 提取节点特征
    node_features = uid_pois[feature_cols].values
    all_node_features.append(node_features)

    # 节点到图的映射
    node_indicators = np.full(num_nodes, graph_idx)
    all_node_indicators.append(node_indicators)

    # 图标签（占位符）
    all_graph_labels.append(0.0)

    # 构建图内边（使用Delaunay三角网）
    if num_nodes >= 3:
        coords = np.array([[p.x, p.y] for p in uid_pois.geometry])
        try:
            tri = Delaunay(coords)
            edges_set = set()
            for simplex in tri.simplices:
                edges_set.add(tuple(sorted([simplex[0], simplex[1]])))
                edges_set.add(tuple(sorted([simplex[1], simplex[2]])))
                edges_set.add(tuple(sorted([simplex[2], simplex[0]])))
            for edge in edges_set:
                all_edges.append([node_offset + edge[0], node_offset + edge[1]])
        except Exception as e:
            for i in range(num_nodes):
                for j in range(i + 1, num_nodes):
                    all_edges.append([node_offset + i, node_offset + j])
    elif num_nodes == 2:
        all_edges.append([node_offset, node_offset + 1])
    elif num_nodes == 1:
        all_edges.append([node_offset, node_offset])

    node_offset += num_nodes

print(f"\n图构建完成！")
print(f"总节点数：{node_offset}")
print(f"总边数：{len(all_edges)}")
print(f"总图数：{len(unique_uids)}")

# ==================== 步骤7：保存为PyG格式 ====================
print("\n[步骤7] 保存数据文件...")

# 保存边列表
edges_array = np.array(all_edges)
np.savetxt(os.path.join(OUTPUT_DIR, 'edges.txt'), edges_array, fmt='%d', delimiter=',')
print(f"[OK] 保存边列表：{len(all_edges)} 条边")

# 保存节点特征
node_features_array = np.vstack(all_node_features)
np.savetxt(os.path.join(OUTPUT_DIR, 'node_features.txt'), node_features_array, fmt='%.0f', delimiter=',')
print(f"[OK] 保存节点特征：{node_features_array.shape}")

# 保存节点到图的映射
node_indicators_array = np.concatenate(all_node_indicators)
np.savetxt(os.path.join(OUTPUT_DIR, 'graph_indicator.txt'), node_indicators_array, fmt='%d')
print(f"[OK] 保存节点映射：{len(node_indicators_array)} 个节点")

# 保存图标签
graph_labels_array = np.array(all_graph_labels)
np.savetxt(os.path.join(OUTPUT_DIR, 'graph_labels.txt'), graph_labels_array, fmt='%.1f')
print(f"[OK] 保存图标签：{len(all_graph_labels)} 个图")

print("\n" + "=" * 60)
print("POI 数据处理完成！")
print("=" * 60)