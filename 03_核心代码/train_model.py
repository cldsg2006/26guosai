# -*- coding: utf-8 -*-
"""
✅ Step 4 (路径终极修复版)：CMGNN 通用训练脚本
🔧 功能：
    1. 修正了图文件加载路径 (指向 pyg_data 子文件夹)。
    2. 支持通过顶部开关灵活切换预测【风速】或【温度】。
    3. 包含完整的数据对齐与训练逻辑。
"""

import os
import torch
import torch.nn.functional as F
from torch_geometric.data import Data
from torch_geometric.nn import GCNConv
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# ==================== ⚙️ 核心配置区 (在这里切换任务) ====================
# 任务选择：'WIND' (预测风速) 或 'TEMP' (预测温度)
TASK_MODE = 'TEMP'

# 路径配置 (根据你的最新截图修正)
BASE_DIR = r'D:\Survey02\CMGNN\CMGNN\data\shenyang'
GRAPH_FILE = os.path.join(BASE_DIR, 'pyg_data', 'shenyang_graph.pt')  # <--- 重点修正：指向 pyg_data 文件夹
CSV_FEATURES = os.path.join(BASE_DIR, 'node_feature_wind_temp.csv')   # 真实标签来源

# 模型保存路径
MODEL_SAVE_PATH = os.path.join(BASE_DIR, f'gcnn_model_{TASK_MODE.lower()}.pth')
# ==========================================================================

print(f"🎯 当前任务模式：预测 {TASK_MODE}")
print(f"💾 模型将保存为：{os.path.basename(MODEL_SAVE_PATH)}")
print(f"🖥️ 使用设备：{'cuda' if torch.cuda.is_available() else 'cpu'}")

# ------------------- 检查文件是否存在 -------------------
if not os.path.exists(GRAPH_FILE):
    print(f"\n❌ 致命错误：找不到图结构文件！")
    print(f"   程序正在寻找：{GRAPH_FILE}")
    print(f"   请确认 convert_to_pyg.py 是否已成功运行并生成了该文件。")
    exit()

if not os.path.exists(CSV_FEATURES):
    print(f"\n❌ 致命错误：找不到特征 CSV 文件！")
    print(f"   程序正在寻找：{CSV_FEATURES}")
    exit()

# ------------------- 1. 定义简单的 GCN 模型 -------------------
class SimpleGCN(torch.nn.Module):
    def __init__(self, num_features, hidden_channels, num_classes=1):
        super(SimpleGCN, self).__init__()
        self.conv1 = GCNConv(num_features, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)
        self.out = torch.nn.Linear(hidden_channels, num_classes)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index).relu()
        x = F.dropout(x, p=0.2, training=self.training)
        x = self.conv2(x, edge_index).relu()
        return self.out(x)

# ------------------- 2. 数据加载与对齐函数 -------------------
def load_and_align_data():
    print("🔄 正在加载图结构和气象数据...")

    # 1. 加载 PyG 图对象 (只取结构，不取里面的旧属性)
    graph_data = torch.load(GRAPH_FILE)

    # 2. 加载真实的 CSV 数据作为标签
    df = pd.read_csv(CSV_FEATURES)

    # 确定目标列名
    target_col = 'wind_speed' if TASK_MODE == 'WIND' else 'temperature'
    if target_col not in df.columns:
        raise ValueError(f"CSV 中缺少目标列 '{target_col}'，请检查 node_feature_wind_temp.csv 内容")

    # 3. 数据对齐 (最关键的一步)
    # 假设 graph_data.x 的行顺序对应节点 ID 0 -> N
    # 我们直接用 graph_data 的形状来截取 CSV 数据，确保一一对应
    num_nodes_in_graph = graph_data.num_nodes
    num_nodes_in_csv = len(df)

    print(f"   - 图结构节点数: {num_nodes_in_graph}")
    print(f"   - CSV 数据行数: {num_nodes_in_csv}")

    if num_nodes_in_graph != num_nodes_in_csv:
        print(f"⚠️ 警告：节点数量不一致！将按最小数量截断对齐。")
        min_nodes = min(num_nodes_in_graph, num_nodes_in_csv)
        # 截取 CSV 数据以匹配图结构
        y_true = torch.tensor(df[target_col].values[:min_nodes], dtype=torch.float).view(-1, 1)
        # 同时也需要确保 x 是对齐的（虽然通常 graph_data.x 已经是完整的）
        x_aligned = graph_data.x[:min_nodes]
        edge_index = graph_data.edge_index
        # 过滤掉超出范围的边
        mask = (edge_index[0] < min_nodes) & (edge_index[1] < min_nodes)
        edge_index = edge_index[:, mask]
    else:
        y_true = torch.tensor(df[target_col].values, dtype=torch.float).view(-1, 1)
        x_aligned = graph_data.x
        edge_index = graph_data.edge_index

    # 归一化标签 (可选，有助于收敛)
    y_mean = y_true.mean()
    y_std = y_true.std()
    y_norm = (y_true - y_mean) / (y_std + 1e-8)

    print(f"✅ 数据对齐完成。目标均值: {y_mean.item():.4f}, 标准差: {y_std.item():.4f}")
    return x_aligned, edge_index, y_norm, y_mean, y_std, num_nodes_in_graph

# ------------------- 3. 训练主循环 -------------------
def train():
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    # 获取数据
    x, edge_index, y_norm, y_mean, y_std, num_nodes = load_and_align_data()

    # 移动到 GPU
    x = x.to(device)
    edge_index = edge_index.to(device)
    y_norm = y_norm.to(device)

    # 初始化模型
    model = SimpleGCN(
        num_features=x.shape[1],
        hidden_channels=64
    ).to(device)

    optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=5e-4)
    criterion = torch.nn.MSELoss()

    # 划分训练集/验证集 (简单的前 80% 训练，后 20% 验证)
    split_idx = int(num_nodes * 0.8)
    train_mask = torch.zeros(num_nodes, dtype=torch.bool, device=device)
    val_mask = torch.zeros(num_nodes, dtype=torch.bool, device=device)
    train_mask[:split_idx] = True
    val_mask[split_idx:] = True

    print(f"🚀 开始训练 (Epochs: 200)...")
    best_loss = float('inf')

    for epoch in range(200):
        model.train()
        optimizer.zero_grad()

        # 前向传播
        out = model(x, edge_index)

        # 计算损失 (只在训练集上计算)
        loss = criterion(out[train_mask], y_norm[train_mask])

        # 反向传播
        loss.backward()
        optimizer.step()

        # 验证
        if (epoch + 1) % 10 == 0:
            model.eval()
            with torch.no_grad():
                val_out = model(x, edge_index)
                val_loss = criterion(val_out[val_mask], y_norm[val_mask])

            print(f"Epoch {epoch+1:03d} | Train Loss: {loss.item():.6f} | Val Loss: {val_loss.item():.6f}")

            # 保存最佳模型
            if val_loss < best_loss:
                best_loss = val_loss
                torch.save(model.state_dict(), MODEL_SAVE_PATH)
                print(f"   💾 模型已更新保存！")

    print("\n🎉 训练完成！")
    print(f"📊 最佳验证 Loss: {best_loss.item():.6f}")
    print(f"📁 模型保存在: {MODEL_SAVE_PATH}")

# ------------------- 启动入口 -------------------
if __name__ == "__main__":
    train()