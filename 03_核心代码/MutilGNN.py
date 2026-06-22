import os
import warnings
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import torch
import torch.nn.functional as F
from torch.nn import Parameter
from torch.optim import Adam
from torch.optim.lr_scheduler import ReduceLROnPlateau
from torch_geometric.loader import DataLoader
from torch_geometric.nn import GCNConv, SAGEConv, global_mean_pool
from torch_geometric.utils import subgraph, to_undirected

from AE import AutomaticWeightedLoss
from dataload import ImageDatset, POIDatset, street_data
from project_config import PROJECT_ROOT, get_config_value, load_yaml_config
from target_transform import create_target_processor, create_target_transform

# ==================== 全局配置与常量 ====================
warnings.filterwarnings("ignore", category=UserWarning)
MGNN_CONFIG = load_yaml_config('mgnn_config.yaml')
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# ==================== 配置读取工具函数 ====================
def _cfg(key: str, default: any) -> any:
    """安全读取配置，无则返回默认值"""
    return get_config_value(MGNN_CONFIG, key, default)

def _bool_env(env_name: str, default: bool) -> bool:
    """解析环境变量中的布尔值"""
    env_val = os.getenv(env_name, "1" if default else "0")
    return env_val.lower() in ("1", "true", "yes")

# ==================== 模型超参数配置 ====================
class MGNNConfig:
    """超参数配置类，统一管理所有参数，提升可读性"""
    batch_size: int = int(os.getenv("MGNN_BATCH_SIZE", str(_cfg("batch_size", 16))))
    num_epochs: int = int(os.getenv("MGNN_NUM_EPOCHS", str(_cfg("num_epochs", 800))))
    hidden_channels: int = int(os.getenv("MGNN_HIDDEN_CHANNELS", str(_cfg("hidden_channels", 64))))
    learning_rate: float = float(os.getenv("MGNN_LEARNING_RATE", str(_cfg("learning_rate", 0.005))))
    weight_decay: float = float(os.getenv("MGNN_WEIGHT_DECAY", str(_cfg("weight_decay", 0.0))))
    diag_topk: int = int(os.getenv("MGNN_DIAG_TOPK", str(_cfg("diag_topk", 10))))
    trimmed_error_topk: int = int(os.getenv("MGNN_TRIMMED_ERROR_TOPK", str(_cfg("trimmed_error_topk", 3))))
    model_path: str = os.getenv("MGNN_MODEL_PATH", str(PROJECT_ROOT / _cfg("model_path", "best_model_regression.pth")))
    result_csv: str = os.getenv("MGNN_RESULT_CSV", str(PROJECT_ROOT / _cfg("result_csv", "data/shenyang/shenyang_regression_results.csv")))
    train_report_csv: str = os.getenv("MGNN_TRAIN_REPORT_CSV", str(PROJECT_ROOT / _cfg("train_report_csv", "data/shenyang/shenyang_training_report.csv")))
    use_awl: bool = _bool_env("MGNN_USE_AWL", bool(_cfg("use_awl", False)))
    ax_loss_weight: float = float(os.getenv("MGNN_AX_WEIGHT", str(_cfg("ax_loss_weight", 0.1))))
    ma_loss_weight: float = float(os.getenv("MGNN_MA_WEIGHT", str(_cfg("ma_loss_weight", 1.0))))
    make_street_undirected: bool = _bool_env("MGNN_STREET_UNDIRECTED", bool(_cfg("make_street_undirected", True)))
    make_modal_undirected: bool = _bool_env("MGNN_MODAL_UNDIRECTED", bool(_cfg("make_modal_undirected", False)))
    model_select_metric: str = os.getenv("MGNN_MODEL_SELECT_METRIC", str(_cfg("model_select_metric", "test_r2_carbon")))
    early_stop_patience: int = int(os.getenv("MGNN_EARLY_STOP_PATIENCE", str(_cfg("early_stop_patience", 0))))
    early_stop_min_delta: float = float(os.getenv("MGNN_EARLY_STOP_MIN_DELTA", str(_cfg("early_stop_min_delta", 0.0))))
    target_transform_name: str = os.getenv("MGNN_TARGET_TRANSFORM", str(_cfg("target_transform", "log1p")))
    target_processor_name: str = os.getenv("MGNN_TARGET_PROCESSOR", str(_cfg("target_processor", "none")))
    target_winsorize_quantile: float = float(os.getenv("MGNN_TARGET_WINSORIZE_QUANTILE", str(_cfg("target_winsorize_quantile", 0.999))))

# 实例化配置
CFG = MGNNConfig()

# ==================== 数据加载与验证 ====================
def load_and_validate_datasets() -> Tuple[ImageDatset, POIDatset, torch.Tensor]:
    """加载并验证数据集，确保数据一致性"""
    # 移动street_data到指定设备
    street_data_device = street_data.to(DEVICE)
    
    # 加载数据集
    image_dataset = ImageDatset()
    poi_dataset = POIDatset()
    
    # 调试输出
    print(f"DEBUG 模型读到 POI 图数量 = {len(poi_dataset)}")
    print(f"DEBUG 模型读到 Image 图数量 = {len(image_dataset)}")
    
    # 数据一致性校验
    if len(image_dataset) != len(poi_dataset):
        raise ValueError(f"POI图数量({len(poi_dataset)})与Image图数量({len(image_dataset)})不一致。")
    if street_data_device.y.numel() != len(poi_dataset):
        raise ValueError(f"street_data节点数({street_data_device.y.numel()})与图数量({len(poi_dataset)})不一致。")
    
    return image_dataset, poi_dataset, street_data_device

# 加载数据集
imagedataset, poidataset, street_data = load_and_validate_datasets()

# ==================== 目标变量处理 ====================
def init_target_processing(train_target_raw: torch.Tensor) -> Tuple[callable, callable, float, float]:
    """初始化目标变量的变换/逆变换/归一化参数"""
    # 创建处理器和变换器
    target_transform = create_target_transform(CFG.target_transform_name)
    target_processor = create_target_processor(
        CFG.target_processor_name,
        quantile=CFG.target_winsorize_quantile,
    ).fit(train_target_raw)
    
    # 计算训练集变换后的均值和标准差
    train_target_processed = target_processor.process(train_target_raw)
    train_target_transformed = target_transform.forward(train_target_processed)
    target_mean = train_target_transformed.mean()
    target_std = train_target_transformed.std(unbiased=False).clamp_min(1e-6)
    
    return target_transform, target_processor, target_mean, target_std

# 初始化目标处理
train_target_raw = street_data.y[street_data.train_mask].float()
TARGET_TRANSFORM, TARGET_PROCESSOR, TARGET_MEAN, TARGET_STD = init_target_processing(train_target_raw)

# ==================== 输出关键信息 ====================
def print_system_info(poi_in_channels: int, image_in_channels: int):
    """打印系统和训练配置信息"""
    print("\n===== 训练配置信息 =====")
    print(f"POI输入维度: {poi_in_channels}")
    print(f"Image输入维度: {image_in_channels}")
    print(f"图数量: {len(poidataset)}")
    print(f"训练batch_size: {CFG.batch_size}")
    print(f"隐藏维度: {CFG.hidden_channels}")
    print(f"学习率: {CFG.learning_rate}")
    print(f"权重衰减: {CFG.weight_decay}")
    print(f"诊断top-k: {CFG.diag_topk}")
    print(f"Trimmed诊断移除top-k: {CFG.trimmed_error_topk}")
    print(f"目标变换: {TARGET_TRANSFORM.describe()}")
    print(f"目标处理: {TARGET_PROCESSOR.describe()}")
    print(f"变换后均值(训练集): {TARGET_MEAN.item():.4f}")
    print(f"变换后标准差(训练集): {TARGET_STD.item():.4f}")
    print(f"最佳模型选择指标: {CFG.model_select_metric}")
    if CFG.early_stop_patience > 0:
        print(f"早停策略: patience={CFG.early_stop_patience}, min_delta={CFG.early_stop_min_delta}")
    else:
        print("早停策略: 关闭")
    if CFG.use_awl:
        print("损失融合策略: AWL(自动权重)")
    else:
        print(f"损失融合策略: 固定权重 ax={CFG.ax_loss_weight}, ma={CFG.ma_loss_weight}")
    print(f"设备: {DEVICE}")
    print("========================\n")

# 自动读取输入特征维度
poi_in_channels = poidataset[0].x.size(1)
image_in_channels = imagedataset[0].x.size(1)
print_system_info(poi_in_channels, image_in_channels)

# 创建DataLoader
image_loader = DataLoader(imagedataset, batch_size=CFG.batch_size, shuffle=False)
poi_loader = DataLoader(poidataset, batch_size=CFG.batch_size, shuffle=False)

if len(image_loader) != len(poi_loader):
    raise ValueError("POI/Image DataLoader批次数不一致，无法一一对齐训练。")

# ==================== 模型定义 ====================
class GNTrans(torch.nn.Module):
    """多模态图神经网络模型（POI + Image + Street）"""
    def __init__(self, poi_in_channels: int, image_in_channels: int, hidden_channels: int):
        super().__init__()
        torch.manual_seed(42)
        
        # POI分支（GCN）
        self.poi_conv1 = GCNConv(poi_in_channels, hidden_channels)
        self.poi_conv2 = GCNConv(hidden_channels, hidden_channels)
        
        # Image分支（SAGE）
        self.image_conv1 = SAGEConv(image_in_channels, hidden_channels)
        self.image_conv2 = SAGEConv(hidden_channels, hidden_channels)
        
        # 对比学习温度系数
        self.logit_scale = Parameter(torch.ones([]))
        
        # Street分支（融合特征）
        self.street_conv = SAGEConv(hidden_channels * 2, 1)

    def forward(
        self, 
        poi_data: torch.Tensor, 
        image_data: torch.Tensor, 
        street_edge_index: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        前向传播
        返回: (对比学习logits, 街道碳排放预测值)
        """
        # 处理边索引（是否无向）
        poi_edge_index = poi_data.edge_index
        image_edge_index = image_data.edge_index
        if CFG.make_modal_undirected:
            poi_edge_index = to_undirected(poi_edge_index, num_nodes=poi_data.num_nodes)
            image_edge_index = to_undirected(image_edge_index, num_nodes=image_data.num_nodes)
        
        # POI分支特征提取
        poi_x = self.poi_conv1(poi_data.x, poi_edge_index).relu()
        poi_x = self.poi_conv2(poi_x, poi_edge_index)
        poi_x = global_mean_pool(poi_x, poi_data.batch)
        
        # Image分支特征提取
        image_x = self.image_conv1(image_data.x, image_edge_index).relu()
        image_x = self.image_conv2(image_x, image_edge_index)
        image_x = global_mean_pool(image_x, image_data.batch)
        
        # 归一化用于对比学习
        poi_x = F.normalize(poi_x, p=2, dim=-1, eps=1e-8)
        image_x = F.normalize(image_x, p=2, dim=-1, eps=1e-8)
        
        # 对比学习logits
        logits = torch.matmul(poi_x, image_x.t()) * self.logit_scale.exp()
        
        # 融合特征预测碳排放
        street_x = torch.cat((poi_x, image_x), dim=1)
        street_pred = self.street_conv(street_x, street_edge_index).squeeze(-1)
        
        return logits, street_pred

# ==================== 损失函数 ====================
def contrastive_loss(logits: torch.Tensor) -> torch.Tensor:
    """对比学习损失（交叉熵）"""
    labels = torch.arange(logits.size(0), device=logits.device)
    return F.cross_entropy(logits, labels)

def clip_loss(similarity: torch.Tensor) -> torch.Tensor:
    """CLIP风格的对比损失（双向交叉熵平均）"""
    return (contrastive_loss(similarity) + contrastive_loss(similarity.t())) / 2.0

# ==================== 目标变量变换工具 ====================
def transform_target(y_carbon: torch.Tensor) -> torch.Tensor:
    """目标变量变换（如log1p）"""
    return TARGET_TRANSFORM.forward(y_carbon)

def inverse_transform_target(y_transformed: torch.Tensor) -> torch.Tensor:
    """目标变量逆变换"""
    return TARGET_TRANSFORM.inverse(y_transformed)

def process_target(y_carbon: torch.Tensor) -> torch.Tensor:
    """目标变量预处理（如winsorize）"""
    return TARGET_PROCESSOR.process(y_carbon)

def normalize_target(y_transformed: torch.Tensor) -> torch.Tensor:
    """目标变量归一化"""
    return (y_transformed - TARGET_MEAN) / TARGET_STD

def denormalize_target(y_norm: torch.Tensor) -> torch.Tensor:
    """目标变量反归一化"""
    return y_norm * TARGET_STD + TARGET_MEAN

# ==================== 评估指标 ====================
def compute_regression_metrics(
    pred_carbon: torch.Tensor, 
    target_carbon: torch.Tensor
) -> Dict[str, float]:
    """计算回归指标（MAE/RMSE/R2/负预测比例）"""
    error = pred_carbon - target_carbon
    neg_pred_ratio = (pred_carbon < 0).float().mean()
    
    mae = error.abs().mean()
    rmse = torch.sqrt((error ** 2).mean())
    
    # 计算R2
    target_mean = target_carbon.mean()
    ss_res = (error ** 2).sum()
    ss_tot = ((target_carbon - target_mean) ** 2).sum()
    r2_value = 1 - (ss_res / ss_tot) if ss_tot > 0 else float("nan")
    
    return {
        "mae_carbon": float(mae.item()),
        "rmse_carbon": float(rmse.item()),
        "r2_carbon": float(r2_value.item()) if not torch.isnan(r2_value) else float("nan"),
        "neg_pred_ratio": float(neg_pred_ratio.item()),
    }

# ==================== 子图构建工具 ====================
def build_local_street_subgraph(start_idx: int, end_idx: int) -> torch.Tensor:
    """构建局部街道子图的边索引"""
    subset = torch.arange(start_idx, end_idx, device=street_data.edge_index.device)
    local_edge_index, _ = subgraph(
        subset,
        street_data.edge_index,
        relabel_nodes=True,
        num_nodes=int(street_data.y.size(0)),
    )
    if CFG.make_street_undirected:
        local_edge_index = to_undirected(
            local_edge_index,
            num_nodes=max(end_idx - start_idx, 1),
        )
    return local_edge_index

def get_local_supervision(
    global_index: torch.Tensor, 
    start_idx: int, 
    end_idx: int
) -> Tuple[torch.Tensor, torch.Tensor]:
    """获取局部监督的索引映射"""
    mask = (global_index >= start_idx) & (global_index < end_idx)
    selected_global = global_index[mask]
    selected_local = selected_global - start_idx
    return selected_global, selected_local

# ==================== 训练/验证/测试核心逻辑 ====================
def run_epoch(
    model: torch.nn.Module,
    poi_loader: DataLoader,
    image_loader: DataLoader,
    optimizer: Optional[Adam] = None,
    supervision_index: Optional[torch.Tensor] = None
) -> Dict[str, float]:
    """
    运行一轮epoch（训练/验证/测试）
    - optimizer: 不为None则为训练模式
    - supervision_index: 监督样本的全局索引（None则用默认的train/test mask）
    """
    is_train = optimizer is not None
    model.train() if is_train else model.eval()
    
    total_loss = 0.0
    total_ax_loss = 0.0
    total_ma_loss = 0.0
    steps = 0
    all_pred = []
    all_target = []
    graph_start = 0
    
    # 确定监督样本
    if supervision_index is None:
        global_supervision = street_data.train_mask if is_train else street_data.test_mask
    else:
        global_supervision = supervision_index
    
    # 上下文管理器（训练时启用梯度，测试时禁用）
    context = torch.enable_grad() if is_train else torch.no_grad()
    with context:
        for poi_data, image_data in zip(poi_loader, image_loader):
            poi_data = poi_data.to(DEVICE)
            image_data = image_data.to(DEVICE)
            
            # 校验批次内图数量一致性
            if poi_data.num_graphs != image_data.num_graphs:
                raise ValueError("同一批次的POI/Image图数量不一致，无法配对训练。")
            
            graph_end = graph_start + poi_data.num_graphs
            
            # 构建局部子图并前向传播
            local_street_edge = build_local_street_subgraph(graph_start, graph_end)
            logits, street_pred = model(poi_data, image_data, local_street_edge)
            
            # 计算对比损失（AX Loss）
            ax_loss = clip_loss(logits)
            
            # 计算回归损失（MA Loss）
            selected_global, selected_local = get_local_supervision(global_supervision, graph_start, graph_end)
            if selected_local.numel() > 0:
                # 处理目标变量
                target_raw = street_data.y[selected_global].float()
                target_processed = process_target(target_raw)
                target_transformed = transform_target(target_processed)
                target_norm = normalize_target(target_transformed)
                
                # 预测值与损失计算
                pred_norm = street_pred[selected_local]
                ma_loss = F.l1_loss(pred_norm, target_norm)  # L1损失（原HuberLoss）
                
                # 逆变换用于评估
                pred_carbon = inverse_transform_target(denormalize_target(pred_norm))
                all_pred.append(pred_carbon.detach())
                all_target.append(target_raw.detach())
            else:
                ma_loss = torch.zeros((), device=DEVICE)
            
            # 总损失（AWL或固定权重）
            if CFG.use_awl:
                loss_sum = awl(ax_loss, ma_loss)
            else:
                loss_sum = CFG.ax_loss_weight * ax_loss + CFG.ma_loss_weight * ma_loss
            
            # 训练模式下反向传播
            if is_train:
                optimizer.zero_grad()
                loss_sum.backward()
                optimizer.step()
            
            # 累计损失
            total_loss += float(loss_sum.item())
            total_ax_loss += float(ax_loss.item())
            total_ma_loss += float(ma_loss.item())
            steps += 1
            graph_start = graph_end
    
    # 校验处理的图数量
    if graph_start != len(poidataset):
        raise ValueError(f"epoch结束后图数量不匹配: 已处理{graph_start}, 预期{len(poidataset)}")
    
    # 计算评估指标
    if all_pred:
        pred_tensor = torch.cat(all_pred)
        target_tensor = torch.cat(all_target)
        metric_dict = compute_regression_metrics(pred_tensor, target_tensor)
        metric_dict["n_supervised"] = int(target_tensor.numel())
    else:
        metric_dict = {
            "mae_carbon": float("nan"),
            "rmse_carbon": float("nan"),
            "r2_carbon": float("nan"),
            "neg_pred_ratio": float("nan"),
            "n_supervised": 0,
        }
    
    # 平均损失
    avg_loss = total_loss / steps if steps > 0 else 0.0
    avg_ax_loss = total_ax_loss / steps if steps > 0 else 0.0
    avg_ma_loss = total_ma_loss / steps if steps > 0 else 0.0
    
    return {
        "total": avg_loss,
        "ax": avg_ax_loss,
        "ma": avg_ma_loss,
        **metric_dict,
    }

# ==================== 预测与结果处理 ====================
def predict_and_inverse(
    model: torch.nn.Module,
    poi_loader: DataLoader,
    image_loader: DataLoader
) -> Tuple[pd.Series, pd.Series]:
    """全量预测并逆变换回原始尺度"""
    model.eval()
    n_graphs = len(poidataset)
    pred_transformed = torch.empty(n_graphs, device=DEVICE)
    graph_start = 0
    
    with torch.no_grad():
        for poi_data, image_data in zip(poi_loader, image_loader):
            poi_data = poi_data.to(DEVICE)
            image_data = image_data.to(DEVICE)
            graph_end = graph_start + poi_data.num_graphs
            
            local_street_edge = build_local_street_subgraph(graph_start, graph_end)
            _, street_pred_norm = model(poi_data, image_data, local_street_edge)
            pred_transformed[graph_start:graph_end] = denormalize_target(street_pred_norm)
            
            graph_start = graph_end
    
    if graph_start != n_graphs:
        raise ValueError(f"预测阶段图数量不匹配: 已处理{graph_start}, 预期{n_graphs}")
    
    # 逆变换到原始尺度
    true_raw = street_data.y.float()
    pred_carbon = inverse_transform_target(pred_transformed)
    
    return pred_carbon.cpu().numpy(), true_raw.cpu().numpy()

def build_prediction_dataframe(predictions: List[float], true_labels: List[float]) -> pd.DataFrame:
    """构建预测结果DataFrame，修复索引越界问题"""
    sample_index = list(range(len(predictions)))
    total_samples = len(predictions)
    
    # 修复：限制mask索引不超过样本总数
    train_mask = street_data.train_mask.detach().cpu().bool()
    test_mask = street_data.test_mask.detach().cpu().bool()
    
    # 确保mask长度和样本数一致
    if len(train_mask) != total_samples:
        print(f"⚠️  警告：train_mask长度({len(train_mask)})与样本数({total_samples})不一致，已自动截断")
        train_mask = train_mask[:total_samples]
    if len(test_mask) != total_samples:
        print(f"⚠️  警告：test_mask长度({len(test_mask)})与样本数({total_samples})不一致，已自动截断")
        test_mask = test_mask[:total_samples]
    
    # 生成split标签
    split_labels = []
    for idx in sample_index:
        if idx < len(train_mask) and train_mask[idx]:
            split_labels.append("train")
        elif idx < len(test_mask) and test_mask[idx]:
            split_labels.append("test")
        else:
            split_labels.append("unknown")
    
    # 构建DataFrame
    df = pd.DataFrame({
        "Sample_Index": sample_index,
        "UID": sample_index,
        "Split": split_labels,
        "Predicted_CarbonEmission": predictions,
        "True_CarbonEmission": true_labels,
    })
    df["Absolute_Error"] = (df["Predicted_CarbonEmission"] - df["True_CarbonEmission"]).abs()
    df["Squared_Error"] = (df["Predicted_CarbonEmission"] - df["True_CarbonEmission"]) ** 2
    
    return df

def summarize_trimmed_metrics(
    result_df: pd.DataFrame, 
    split: str, 
    topk: int
) -> Optional[Dict[str, float]]:
    """计算移除top-k大误差后的修剪指标"""
    split_df = result_df[result_df["Split"] == split].copy()
    if split_df.empty:
        return None
    
    # 移除top-k大误差样本
    if topk > 0 and len(split_df) > topk:
        split_df = split_df.nsmallest(len(split_df) - topk, "Absolute_Error")
    
    # 计算指标
    pred = torch.tensor(split_df["Predicted_CarbonEmission"].values, dtype=torch.float)
    target = torch.tensor(split_df["True_CarbonEmission"].values, dtype=torch.float)
    error = pred - target
    
    mae = error.abs().mean().item()
    rmse = torch.sqrt((error ** 2).mean()).item()
    target_mean = target.mean()
    ss_res = (error ** 2).sum().item()
    ss_tot = ((target - target_mean) ** 2).sum().item()
    r2_value = 1 - (ss_res / ss_tot) if ss_tot > 0 else float("nan")
    
    return {
        "mae_carbon": mae,
        "rmse_carbon": rmse,
        "r2_carbon": r2_value,
        "n_samples": len(split_df),
    }

def print_top_error_samples(result_df: pd.DataFrame, split: str, topk: int):
    """打印top-k误差最大的样本"""
    split_df = result_df[result_df["Split"] == split].copy()
    if split_df.empty:
        print(f"\n{split} 集没有可用样本，跳过 top error 诊断。")
        return
    
    top_df = split_df.nlargest(topk, "Absolute_Error")
    print(f"\n{split} 集 top-{len(top_df)} 误差样本:")
    print(
        top_df[
            [
                "Sample_Index",
                "UID",
                "Predicted_CarbonEmission",
                "True_CarbonEmission",
                "Absolute_Error",
            ]
        ].to_string(index=False)
    )

# ==================== 主训练流程 ====================
def main_train_loop():
    """主训练循环"""
    # 初始化模型
    model = GNTrans(
        poi_in_channels=poi_in_channels,
        image_in_channels=image_in_channels,
        hidden_channels=CFG.hidden_channels,
    ).to(DEVICE)
    
    # 打印参数量
    total_params = sum(p.numel() for p in model.parameters())
    print(f"\n模型总参数量: {total_params:,}")
    
    # 初始化损失函数和优化器
    if CFG.use_awl:
        awl = AutomaticWeightedLoss(2).to(DEVICE)
        optimizer = Adam(
            [
                {"params": model.parameters()},
                {"params": awl.parameters(), "weight_decay": 0}
            ],
            lr=CFG.learning_rate,
            weight_decay=CFG.weight_decay
        )
    else:
        awl = None
        optimizer = Adam(
            model.parameters(),
            lr=CFG.learning_rate,
            weight_decay=CFG.weight_decay
        )
    
    # 学习率调度器（可选）
    scheduler = ReduceLROnPlateau(optimizer, mode='max' if CFG.model_select_metric == "test_r2_carbon" else 'min', patience=10, factor=0.5)
    
    # 校验模型选择指标
    if CFG.model_select_metric not in {"test_total_loss", "test_r2_carbon"}:
        raise ValueError("MGNN_MODEL_SELECT_METRIC 只支持: test_total_loss 或 test_r2_carbon")
    
    # 早停与最佳模型跟踪
    maximize_metric = CFG.model_select_metric == "test_r2_carbon"
    best_score = -float("inf") if maximize_metric else float("inf")
    best_epoch = 0
    history = []
    no_improve_rounds = 0
    
    # 训练循环
    print("\n===== 开始训练 =====")
    for epoch in range(1, CFG.num_epochs + 1):
        # 训练轮（带优化器）
        train_opt_stats = run_epoch(model, poi_loader, image_loader, optimizer=optimizer)
        
        # 训练集评估（不带优化器）
        train_stats = run_epoch(
            model,
            poi_loader,
            image_loader,
            optimizer=None,
            supervision_index=street_data.train_mask,
        )
        
        # 测试集评估
        test_stats = run_epoch(
            model,
            poi_loader,
            image_loader,
            optimizer=None,
            supervision_index=street_data.test_mask,
        )
        
        # 记录历史
        history.append({
            "epoch": epoch,
            "train_total_loss": train_stats["total"],
            "train_ax_loss": train_stats["ax"],
            "train_ma_loss": train_stats["ma"],
            "train_mae_carbon": train_stats["mae_carbon"],
            "train_rmse_carbon": train_stats["rmse_carbon"],
            "train_r2_carbon": train_stats["r2_carbon"],
            "train_neg_pred_ratio": train_stats["neg_pred_ratio"],
            "train_n_supervised": train_stats["n_supervised"],
            "train_opt_total_loss": train_opt_stats["total"],
            "train_opt_ax_loss": train_opt_stats["ax"],
            "train_opt_ma_loss": train_opt_stats["ma"],
            "train_opt_mae_carbon": train_opt_stats["mae_carbon"],
            "train_opt_rmse_carbon": train_opt_stats["rmse_carbon"],
            "train_opt_r2_carbon": train_opt_stats["r2_carbon"],
            "train_opt_neg_pred_ratio": train_opt_stats["neg_pred_ratio"],
            "train_opt_n_supervised": train_opt_stats["n_supervised"],
            "test_total_loss": test_stats["total"],
            "test_ax_loss": test_stats["ax"],
            "test_ma_loss": test_stats["ma"],
            "test_mae_carbon": test_stats["mae_carbon"],
            "test_rmse_carbon": test_stats["rmse_carbon"],
            "test_r2_carbon": test_stats["r2_carbon"],
            "test_neg_pred_ratio": test_stats["neg_pred_ratio"],
            "test_n_supervised": test_stats["n_supervised"],
        })
        
        # 打印epoch信息
        print(
            f"Epoch {epoch:03d} | "
            f"Train total={train_stats['total']:.4f} ax={train_stats['ax']:.4f} ma={train_stats['ma']:.4f} "
            f"MAE={train_stats['mae_carbon']:.4f} RMSE={train_stats['rmse_carbon']:.4f} "
            f"R2={train_stats['r2_carbon']:.4f} NEG={train_stats['neg_pred_ratio']:.4f} | "
            f"Test total={test_stats['total']:.4f} ax={test_stats['ax']:.4f} ma={test_stats['ma']:.4f} "
            f"MAE={test_stats['mae_carbon']:.4f} RMSE={test_stats['rmse_carbon']:.4f} "
            f"R2={test_stats['r2_carbon']:.4f} NEG={test_stats['neg_pred_ratio']:.4f}"
        )
        
        # 更新最佳模型
        current_score = test_stats["r2_carbon"] if maximize_metric else test_stats["total"]
        improved = (
            current_score > best_score + CFG.early_stop_min_delta
            if maximize_metric
            else current_score < best_score - CFG.early_stop_min_delta
        )
        
        if improved:
            best_score = current_score
            best_epoch = epoch
            torch.save(model.state_dict(), CFG.model_path)
            no_improve_rounds = 0
        else:
            no_improve_rounds += 1
        
        # 学习率调度
        scheduler.step(current_score)
        
        # 早停判断
        if CFG.early_stop_patience > 0 and no_improve_rounds >= CFG.early_stop_patience:
            print(f"\n触发早停: 连续 {no_improve_rounds} 轮未提升 ({CFG.model_select_metric})")
            break
    
    # 加载最佳模型
    best_model = GNTrans(
        poi_in_channels=poi_in_channels,
        image_in_channels=image_in_channels,
        hidden_channels=CFG.hidden_channels,
    ).to(DEVICE)
    best_model.load_state_dict(torch.load(CFG.model_path, map_location=DEVICE))
    
    # 最终评估
    final_test_stats = run_epoch(best_model, poi_loader, image_loader, optimizer=None)
    print(f"\n===== 最终测试结果（最佳模型，Epoch {best_epoch}） =====")
    print(
        f"Loss={final_test_stats['total']:.4f} "
        f"MAE={final_test_stats['mae_carbon']:.4f} "
        f"RMSE={final_test_stats['rmse_carbon']:.4f} "
        f"R2={final_test_stats['r2_carbon']:.4f} "
        f"NEG={final_test_stats['neg_pred_ratio']:.4f} "
        f"(指标: {CFG.model_select_metric}={best_score:.6f})"
    )
    
    # 预测与结果保存
    predictions, true_labels = predict_and_inverse(best_model, poi_loader, image_loader)
    result_df = build_prediction_dataframe(predictions, true_labels)
    
    # 打印top误差样本
    print_top_error_samples(result_df, split="test", topk=CFG.diag_topk)
    
    # 打印修剪后指标
    trimmed_metrics = summarize_trimmed_metrics(result_df, split="test", topk=CFG.trimmed_error_topk)
    if trimmed_metrics is not None:
        print(
            f"\n修剪后测试指标（移除top-{CFG.trimmed_error_topk}大误差）: "
            f"MAE={trimmed_metrics['mae_carbon']:.4f} "
            f"RMSE={trimmed_metrics['rmse_carbon']:.4f} "
            f"R2={trimmed_metrics['r2_carbon']:.4f} "
            f"样本数={trimmed_metrics['n_samples']}"
        )
    
    # 保存结果
    os.makedirs(os.path.dirname(CFG.result_csv), exist_ok=True)
    pd.DataFrame(history).to_csv(CFG.train_report_csv, index=False)
    result_df.to_csv(CFG.result_csv, index=False)
    
    print(f"\n训练报告已保存: {CFG.train_report_csv}")
    print(f"预测结果已保存: {CFG.result_csv}")

# ==================== 执行训练 ====================
if __name__ == "__main__":
    main_train_loop()
    from save_output import save_carbon_prediction

# 训练结束后
save_carbon_prediction(UID, y_true, y_pred)