import torch
import pandas as pd
from torch_geometric.data import Data
from torch_geometric.loader import DataLoader
from sklearn.preprocessing import StandardScaler, MinMaxScaler

def load_block_graph(
    feature_path="data/shenyang/shenyang_feature.csv",
    edge_path="data/shenyang/shenyang_edge.csv",
    carbon_path="data/shenyang/block_carbon_odiac.csv",
    scaler_type="standard"  # 可选 "standard" 或 "minmax"
):
    print("=" * 60)
    print("📦 统一图数据加载接口（含标准化 + DataLoader）")
    print("=" * 60)

    # ==================== 1. 加载节点特征 ====================
    print("[1/4] 加载节点特征...")
    feat_df = pd.read_csv(feature_path)
    UID = torch.arange(0, len(feat_df), dtype=torch.long)

    # ==================== 特征归一化/标准化（千问要求必须加） ====================
    if scaler_type == "standard":
        scaler = StandardScaler()
        print("✅ 使用 StandardScaler 标准化")
    elif scaler_type == "minmax":
        scaler = MinMaxScaler()
        print("✅ 使用 MinMaxScaler 归一化")
    else:
        scaled_features = feat_df.values
        x = torch.tensor(scaled_features, dtype=torch.float32)
        print("⚠️  未使用缩放")
        scaler = None

    if scaler is not None:
        scaled_features = scaler.fit_transform(feat_df.values)
        x = torch.tensor(scaled_features, dtype=torch.float32)

    # ==================== 2. 加载边拓扑 ====================
    print("[2/4] 加载街道拓扑边...")
    edge_df = pd.read_csv(edge_path, header=None)
    edge_index = torch.tensor(
        [edge_df[0].values, edge_df[1].values],
        dtype=torch.long
    )

    # ==================== 3. 边特征 ====================
    print("[3/4] 构建边特征...")
    edge_attr = torch.ones(edge_index.shape[1], 3, dtype=torch.float32)

    # ==================== 4. 加载标签 ====================
    print("[4/4] 加载碳排放标签...")
    carbon_df = pd.read_csv(carbon_path)
    y = torch.tensor(carbon_df["adjusted_carbon_emission"].values, dtype=torch.float32)

    # ==================== 构建图数据 ====================
    data = Data(
        x=x,
        edge_index=edge_index,
        edge_attr=edge_attr,
        y=y,
        UID=UID
    )

    # ==================== 直接生成 DataLoader ====================
    print("[5/5] 生成 DataLoader...")
    loader = DataLoader([data], batch_size=1, shuffle=False)

    print("✅ 图数据 + DataLoader 构建完成！")
    print(f"节点数：{data.num_nodes}")
    print(f"边数：{data.num_edges}")
    print(f"特征维度：{data.num_node_features}")
    print("=" * 60)

    return data, loader

# ---------------------------------------------------------------------
# 测试运行（直接运行这个文件即可）
# ---------------------------------------------------------------------
if __name__ == "__main__":
    data, loader = load_block_graph(scaler_type="standard")

    print("\n最终图结构：")
    print(data)

    print("\n✅ DataLoader 已准备好，可直接用于训练！")
    for batch in loader:
        print("批次数据:", batch)
        break