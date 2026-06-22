"""
ODIAC碳排放数据空间一致性匹配

1. 计算建筑密度(BD) = 建筑物面积 / 街区面积
2. 计算重叠面积比例(OAP) = 重叠面积 / 街区面积
3. 匹配规则：OAP > 0.5 且 BD 最大的街区获得该栅格值
"""

import os
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
from tqdm import tqdm
from datetime import datetime, timedelta

# 尝试导入rasterio，如果失败给出友好提示
try:
    import rasterio
    from rasterio.transform import from_bounds
    from rasterio.warp import reproject, Resampling
    RASTERIO_AVAILABLE = True
except ImportError:
    RASTERIO_AVAILABLE = False
    print("=" * 70)
    print("错误：未安装rasterio库")
    print("=" * 70)
    print("\n请运行以下命令安装：")
    print("  conda install -c conda-forge rasterio")
    print("  或")
    print("  pip install rasterio")
    print("\n然后重新运行此脚本")
    sys.exit(1)

from shapely.geometry import box
from scipy.spatial import cKDTree
import warnings
warnings.filterwarnings('ignore')

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# ==================== 配置参数 ====================
# 当前脚本位于 preprocess/carbon/
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# datasets 存放原始/中间数据；data/shenyang 存放模型训练运行时数据
DATASETS_ROOT = PROJECT_ROOT / 'datasets'
RUNTIME_DATA_ROOT = PROJECT_ROOT / 'data' / 'shenyang'

# 输入：ODIAC 2023 年度碳排栅格，用于分配到街区。
ODIAC_TIF = str(DATASETS_ROOT / 'ODIAC_2023' / '2023_annual_avg.tif')

# 使用已筛选并重排序的街区数据
# 输入：街区 shp，是碳排分配、Street 图和标签输出的空间单元。
BLOCKS_SHP = str(DATASETS_ROOT / 'urban_block_data' / 'sy_main_260208_resort.shp')

# 输入：建筑物面数据，用于计算街区建筑密度 BD 等辅助属性。
BUILDINGS_SHP = str(DATASETS_ROOT / 'CMAB' / 'processed_shenyang20230318.shp')

# 输入：当前实验保留的有效街区 UID 列表，保证与 POI/Image 图数量和顺序一致。
VALID_BLOCKS_CSV = str(DATASETS_ROOT / 'temp' / 'valid_blocks_reSort.csv')

# 输出文件
OUTPUT_DIR = str(RUNTIME_DATA_ROOT)
os.makedirs(OUTPUT_DIR, exist_ok=True)

OUTPUT_CSV = os.path.join(OUTPUT_DIR, 'block_carbon_odiac.csv')
EDGE_CSV = os.path.join(OUTPUT_DIR, 'shenyang_edge.csv')
FEATURE_CSV = os.path.join(OUTPUT_DIR, 'shenyang_feature.csv')
TRAIN_CSV = os.path.join(OUTPUT_DIR, 'shenyang_train.csv')
TEST_CSV = os.path.join(OUTPUT_DIR, 'shenyang_test.csv')

# 匹配参数
OAP_THRESHOLD = 0.5  # 重叠面积比例阈值
NEIGHBOR_DISTANCE_FACTOR = 2.0  # 邻接距离系数（倍平均边长）

# 训练/测试划分比例
TRAIN_RATIO = 0.8
RANDOM_SEED = 42
LABEL_SOURCE = 'pixel_value_mean_per_uid'
SPIKE_HIGH_QUANTILE = 0.995
SPIKE_RATIO_THRESHOLD = 10.0
SPIKE_NEIGHBOR_RADIUS = 1
SPIKE_CAP_MULTIPLIER = 3.0

# ==================== 全局计时器 ====================
class Timer:
    def __init__(self):
        self.start_time = time.time()
        self.stage_times = {}

    def elapsed(self):
        return timedelta(seconds=int(time.time() - self.start_time))

    def print_header(self):
        print("=" * 70)
        print("ODIAC碳排放数据空间一致性匹配")
        print("=" * 70)
        print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 70)

    def print_footer(self):
        print("=" * 70)
        print(f"总运行时间: {self.elapsed()}")
        print("=" * 70)

timer = Timer()
timer.print_header()


def build_group_balanced_split(df, group_col, target_col, train_ratio, random_seed):
    """按 group 切分，避免同一像元同时进入 train/test，并尽量平衡高值样本。"""
    group_df = (
        df.groupby(group_col, as_index=False)
        .agg(
            group_target=(target_col, 'max'),
            sample_count=('UID', 'size'),
        )
        .reset_index(drop=True)
    )

    if len(group_df) < 2:
        raise ValueError("可用于切分的 group 数量不足 2，无法生成 train/test 划分。")

    rng = np.random.default_rng(random_seed)
    group_df['tie_breaker'] = rng.random(len(group_df))
    group_df = group_df.sort_values(
        ['group_target', 'sample_count', 'tie_breaker'],
        ascending=[False, False, True],
    ).reset_index(drop=True)

    total_samples = int(group_df['sample_count'].sum())
    train_target = int(total_samples * train_ratio)
    test_target = total_samples - train_target

    train_groups = []
    test_groups = []
    train_rows = 0
    test_rows = 0

    for row in group_df.itertuples(index=False):
        group_key = row[0]
        sample_count = int(row.sample_count)

        train_gap = train_target - train_rows
        test_gap = test_target - test_rows

        if train_gap <= 0:
            assign_to_train = False
        elif test_gap <= 0:
            assign_to_train = True
        else:
            train_fill = train_rows / max(train_target, 1)
            test_fill = test_rows / max(test_target, 1)
            assign_to_train = train_fill <= test_fill

        if assign_to_train:
            train_groups.append(group_key)
            train_rows += sample_count
        else:
            test_groups.append(group_key)
            test_rows += sample_count

    if not train_groups or not test_groups:
        raise ValueError("group 切分失败：train/test 其中一侧为空。")

    return set(train_groups), set(test_groups), group_df.drop(columns=['tie_breaker'])


def get_neighbor_stats(raster, row, col, nodata=None, radius=1):
    if row < 0 or col < 0:
        return np.nan, np.nan, 0

    row_start = max(row - radius, 0)
    row_end = min(row + radius + 1, raster.shape[0])
    col_start = max(col - radius, 0)
    col_end = min(col + radius + 1, raster.shape[1])

    window = raster[row_start:row_end, col_start:col_end].astype(float).copy()
    center_row = row - row_start
    center_col = col - col_start
    window[center_row, center_col] = np.nan

    if nodata is not None and not np.isnan(nodata):
        window[window == nodata] = np.nan

    valid = window[np.isfinite(window)]
    if valid.size == 0:
        return np.nan, np.nan, 0

    return float(valid.mean()), float(valid.max()), int(valid.size)


# ==================== 检查输入文件 ====================
print("\n【阶段0】检查输入文件...")
print("-" * 70)

required_files = {
    'ODIAC栅格': ODIAC_TIF,
    '街区数据': BLOCKS_SHP,
    '建筑物数据': BUILDINGS_SHP,
    '有效街区列表': VALID_BLOCKS_CSV,
}

all_exist = True
for name, path in required_files.items():
    exists = os.path.exists(path)
    status = "✓" if exists else "✗"
    print(f"  {status} {name}")
    print(f"      {path}")
    if not exists:
        all_exist = False

if not all_exist:
    print("\n[错误] 部分输入文件缺失，请检查路径")
    sys.exit(1)

print("  [OK] 所有输入文件已就绪")

# ==================== 步骤1：读取数据 ====================
print("\n【阶段1】读取数据...")
print("-" * 70)

stage_start = time.time()

# 读取街区数据（已筛选并重排序）
print("  1.1 读取街区数据...")
print(f"      使用: {BLOCKS_SHP}")
blocks_gdf = gpd.read_file(BLOCKS_SHP)
print(f"      ✓ 街区数: {len(blocks_gdf)}")
print(f"      ✓ 坐标系: {blocks_gdf.crs}")
print(f"      ✓ UID范围: {blocks_gdf['UID'].min()} to {blocks_gdf['UID'].max()}")

# 读取有效街区列表（用于验证一致性）
print("  1.2 验证街区数据一致性...")
valid_blocks = pd.read_csv(VALID_BLOCKS_CSV)
valid_uids = set(valid_blocks['UID'].astype(int))
shp_uids = set(blocks_gdf['UID'].astype(int))

if valid_uids == shp_uids:
    print(f"      ✓ 数据一致性验证通过")
    print(f"      ✓ 有效街区数: {len(valid_uids)}")
else:
    print(f"      ! 警告: UID不完全匹配")
    print(f"        CSV独有: {len(valid_uids - shp_uids)}")
    print(f"        SHP独有: {len(shp_uids - valid_uids)}")

# 直接使用已筛选的街区数据
blocks_valid = blocks_gdf.copy()
blocks_valid = blocks_valid.reset_index(drop=True)
print(f"      ✓ 最终使用街区数: {len(blocks_valid)}")

# 读取建筑物数据
print("  1.3 读取建筑物数据...")
buildings_gdf = gpd.read_file(BUILDINGS_SHP)
print(f"      ✓ 建筑物数量: {len(buildings_gdf)}")
print(f"      ✓ 建筑物坐标系: {buildings_gdf.crs}")

# 统一坐标系
if buildings_gdf.crs != blocks_valid.crs:
    print(f"      → 转换建筑物坐标系...")
    buildings_gdf = buildings_gdf.to_crs(blocks_valid.crs)

# 读取ODIAC栅格数据
print("  1.4 读取ODIAC栅格数据...")
with rasterio.open(ODIAC_TIF) as src:
    odiac_data = src.read(1)
    odiac_transform = src.transform
    odiac_crs = src.crs
    odiac_nodata = src.nodata
    odiac_bounds = src.bounds
    odiac_res = src.res
    odiac_res_unit = "°" if getattr(odiac_crs, "is_geographic", False) else "m"

print(f"      ✓ 栅格尺寸: {odiac_data.shape[1]} x {odiac_data.shape[0]}")
print(f"      ✓ 分辨率: {abs(odiac_res[0]):.6f}{odiac_res_unit} x {abs(odiac_res[1]):.6f}{odiac_res_unit}")
print(f"      ✓ 坐标系: {odiac_crs}")
print(f"      ✓ Nodata值: {odiac_nodata}")
print("  1.5 保留街区/建筑物在米制坐标系下用于面积和距离计算")
print(f"      ✓ 街区分析坐标系: {blocks_valid.crs}")
print(f"      ✓ 栅格匹配坐标系: {odiac_crs}")

print(f"\n  阶段1耗时: {timedelta(seconds=int(time.time() - stage_start))}")

# ==================== 步骤2：计算建筑密度(BD) ====================
print("\n【阶段2】计算建筑密度(BD)...")
print("-" * 70)
print("  公式: BD = 建筑物面积 / 街区面积")
print()

stage_start = time.time()

# 为建筑物建立空间索引
print("  2.1 建立建筑物空间索引...")
# 使用geopandas自带的空间索引（无需rtree依赖）
buildings_sindex = buildings_gdf.sindex
print(f"      ✓ 空间索引创建完成（{len(buildings_gdf)}个建筑物）")

# 计算每个街区的BD
print("  2.2 计算每个街区的建筑密度...")
block_bd = []

for idx, block in tqdm(blocks_valid.iterrows(),
                       total=len(blocks_valid),
                       desc="      计算BD",
                       ncols=70,
                       bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'):
    uid = int(block['UID'])
    block_geom = block.geometry
    block_area = block_geom.area

    # 使用空间索引快速查找候选建筑物
    candidate_idxs = list(buildings_sindex.intersection(block_geom.bounds))

    # 精确计算交集面积
    building_area = 0
    for cand_idx in candidate_idxs:
        building_geom = buildings_gdf.iloc[cand_idx].geometry
        if building_geom.intersects(block_geom):
            intersection = building_geom.intersection(block_geom)
            if not intersection.is_empty:
                building_area += intersection.area

    bd = building_area / block_area if block_area > 0 else 0

    block_bd.append({
        'UID': uid,
        'block_area': block_area,
        'building_area': building_area,
        'BD': bd
    })

bd_df = pd.DataFrame(block_bd)

print(f"\n  2.3 BD统计:")
print(f"      最小值: {bd_df['BD'].min():.4f}")
print(f"      最大值: {bd_df['BD'].max():.4f}")
print(f"      平均值: {bd_df['BD'].mean():.4f}")
print(f"      中位数: {bd_df['BD'].median():.4f}")

# 合并BD到街区数据
blocks_valid = blocks_valid.merge(bd_df[['UID', 'BD']], on='UID', how='left')

# 仅为 ODIAC 栅格匹配创建经纬度版本，避免影响面积和距离计算。
print("\n  2.4 准备ODIAC匹配坐标系数据...")
blocks_match = blocks_valid[['UID', 'BD', 'geometry']].copy()
if blocks_match.crs != odiac_crs:
    blocks_match = blocks_match.to_crs(odiac_crs)
print(f"      ✓ 栅格匹配街区数: {len(blocks_match)}")

print(f"\n  阶段2耗时: {timedelta(seconds=int(time.time() - stage_start))}")

# ==================== 步骤3：空间一致性匹配 ====================
print("\n【阶段3】空间一致性匹配...")
print("-" * 70)
print("  匹配规则: OAP > 0.5 且 BD 最大的街区获得该栅格值")
print()

stage_start = time.time()

# 初始化结果
matched_results = []
processed_blocks = set()

# 获取栅格尺寸
pixel_height, pixel_width = odiac_data.shape
print(f"  3.1 栅格信息: {pixel_width} x {pixel_height} = {pixel_width * pixel_height} 个像素")

# 为街区建立空间索引
print("  3.2 建立街区空间索引...")
# 使用geopandas自带的空间索引
blocks_sindex = blocks_match.sindex
print(f"      ✓ 街区空间索引创建完成")

# 遍历每个栅格像素
print("  3.3 遍历栅格像素进行匹配...")
print()

# 统计信息
stats = {
    'total_pixels': 0,
    'valid_pixels': 0,
    'matched_pixels': 0,
    'unmatched_pixels': 0,
    'multi_block_pixels': 0
}

# 创建进度条
pbar = tqdm(total=pixel_height * pixel_width,
            desc="      匹配进度",
            ncols=70,
            bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}] {postfix}')

for row in range(pixel_height):
    for col in range(pixel_width):
        pixel_value = odiac_data[row, col]
        stats['total_pixels'] += 1

        # 跳过nodata值
        if pixel_value == odiac_nodata or np.isnan(pixel_value):
            pbar.update(1)
            continue

        stats['valid_pixels'] += 1

        # 计算像素的地理边界
        x_coords = [
            odiac_transform.c + col * odiac_transform.a,
            odiac_transform.c + (col + 1) * odiac_transform.a
        ]
        y_coords = [
            odiac_transform.f + row * odiac_transform.e,
            odiac_transform.f + (row + 1) * odiac_transform.e
        ]

        pixel_polygon = box(min(x_coords), min(y_coords), max(x_coords), max(y_coords))
        pixel_area = pixel_polygon.area

        # 查找候选街区
        candidate_block_idxs = list(blocks_sindex.intersection(pixel_polygon.bounds))

        if not candidate_block_idxs:
            stats['unmatched_pixels'] += 1
            pbar.update(1)
            continue

        # 计算OAP和BD
        intersecting_blocks = []

        for block_idx_val in candidate_block_idxs:
            block = blocks_match.iloc[block_idx_val]
            block_geom = block.geometry

            # 计算交集
            intersection = block_geom.intersection(pixel_polygon)

            if intersection.is_empty:
                continue

            overlap_area = intersection.area
            block_area = block_geom.area
            oap = overlap_area / block_area if block_area > 0 else 0

            # 只考虑OAP > 0.5的街区
            if oap > OAP_THRESHOLD:
                bd = block['BD']
                intersecting_blocks.append({
                    'UID': int(block['UID']),
                    'OAP': oap,
                    'BD': bd,
                    'pixel_value': float(pixel_value),
                    'pixel_area': pixel_area,
                    'block_area': block_area,
                    'overlap_area': overlap_area,
                    'pixel_row': row,
                    'pixel_col': col
                })

        # 如果有多个街区满足条件，选择BD最大的
        if intersecting_blocks:
            stats['matched_pixels'] += 1
            if len(intersecting_blocks) > 1:
                stats['multi_block_pixels'] += 1

            # 按BD降序排序
            intersecting_blocks.sort(key=lambda x: x['BD'], reverse=True)
            best_match = intersecting_blocks[0]

            matched_results.append(best_match)
            processed_blocks.add(best_match['UID'])
        else:
            stats['unmatched_pixels'] += 1

        # 更新进度条后缀信息
        if stats['total_pixels'] % 100 == 0:
            pbar.set_postfix({
                '已匹配': stats['matched_pixels'],
                '匹配率': f"{stats['matched_pixels']/max(stats['valid_pixels'],1)*100:.1f}%"
            })

        pbar.update(1)

pbar.close()

print(f"\n  3.4 匹配统计:")
print(f"      总像素数: {stats['total_pixels']:,}")
print(f"      有效像素数: {stats['valid_pixels']:,}")
print(f"      已匹配像素: {stats['matched_pixels']:,} ({stats['matched_pixels']/max(stats['valid_pixels'],1)*100:.1f}%)")
print(f"      未匹配像素: {stats['unmatched_pixels']:,}")
print(f"      多街区竞争像素: {stats['multi_block_pixels']:,}")
print(f"      被分配的街区数: {len(processed_blocks)}")

# 处理未匹配的街区
unmatched_blocks = set(blocks_valid['UID'].astype(int)) - processed_blocks
print(f"      未匹配的街区数: {len(unmatched_blocks)}")

if unmatched_blocks:
    print(f"\n  3.5 使用最近邻方法处理未匹配街区...")

    for uid in tqdm(unmatched_blocks,
                    desc="      处理未匹配",
                    ncols=70,
                    bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'):
        block = blocks_match[blocks_match['UID'] == uid].iloc[0]
        centroid = block.geometry.centroid

        # 找到最近的像素
        centroid_row, centroid_col = rasterio.transform.rowcol(
            odiac_transform, centroid.x, centroid.y
        )

        if (0 <= centroid_row < pixel_height and
            0 <= centroid_col < pixel_width):

            pixel_value = odiac_data[centroid_row, centroid_col]

            if pixel_value != odiac_nodata and not np.isnan(pixel_value):
                matched_results.append({
                    'UID': uid,
                    'OAP': 0,  # 标记为最近邻匹配
                    'BD': block['BD'],
                    'pixel_value': float(pixel_value),
                    'pixel_area': abs(odiac_res[0] * odiac_res[1]),
                    'block_area': block.geometry.area,
                    'overlap_area': 0,
                    'pixel_row': centroid_row,
                    'pixel_col': centroid_col
                })

matched_df = pd.DataFrame(matched_results)
print(f"\n      ✓ 处理后总匹配数: {len(matched_df)}")

print(f"\n  阶段3耗时: {timedelta(seconds=int(time.time() - stage_start))}")

# ==================== 步骤4：生成街区碳排放数据 ====================
print("\n【阶段4】生成街区碳排放数据...")
print("-" * 70)

stage_start = time.time()

# 合并到所有有效街区
all_blocks = blocks_valid[['UID', 'BD', 'geometry']].copy()
all_blocks['UID'] = all_blocks['UID'].astype(int)
all_blocks['area_m2'] = all_blocks.geometry.area
all_blocks['area_km2'] = all_blocks['area_m2'] / 1e6

# 按UID聚合（一个街区可能匹配多个像素，取平均）
uid_carbon = matched_df.groupby('UID', as_index=False).agg({
    'pixel_value': 'mean',
    'pixel_row': 'first',
    'pixel_col': 'first',
    'overlap_area': 'max',
})

primary_pixel = (
    matched_df.sort_values(
        ['UID', 'overlap_area', 'pixel_value'],
        ascending=[True, False, False],
    )
    .drop_duplicates('UID')
    [['UID', 'pixel_row', 'pixel_col']]
    .rename(columns={'pixel_row': 'primary_pixel_row', 'pixel_col': 'primary_pixel_col'})
)

match_count_df = matched_df.groupby('UID', as_index=False).agg(
    match_count=('pixel_value', 'size')
)

carbon_df = all_blocks.merge(uid_carbon, on='UID', how='left')
carbon_df = carbon_df.merge(primary_pixel, on='UID', how='left')
carbon_df = carbon_df.merge(match_count_df, on='UID', how='left')

# 处理缺失值（使用平均碳排放填充）
if carbon_df['pixel_value'].isna().any():
    print(f"  4.1 填充缺失值...")
    missing_count = int(carbon_df['pixel_value'].isna().sum())
    mean_carbon = matched_df['pixel_value'].mean()
    carbon_df['pixel_value'] = carbon_df['pixel_value'].fillna(mean_carbon)
    print(f"      ✓ 使用平均值 {mean_carbon:.6f} 填充 {missing_count} 个缺失值")

carbon_df['pixel_row'] = (
    carbon_df['primary_pixel_row']
    .fillna(carbon_df['pixel_row'])
    .fillna(-1)
    .astype(int)
)
carbon_df['pixel_col'] = (
    carbon_df['primary_pixel_col']
    .fillna(carbon_df['pixel_col'])
    .fillna(-1)
    .astype(int)
)
carbon_df['match_count'] = carbon_df['match_count'].fillna(0).astype(int)

# 计算碳排放相关指标
carbon_df['carbon_emission'] = carbon_df['pixel_value']
carbon_df['total_carbon'] = carbon_df['carbon_emission'] * carbon_df['area_km2']
carbon_df['pixel_group'] = carbon_df['pixel_row'].astype(str) + "_" + carbon_df['pixel_col'].astype(str)
carbon_df['pixel_group_count'] = carbon_df.groupby('pixel_group')['UID'].transform('size').astype(int)
neighbor_stats = carbon_df.apply(
    lambda row: pd.Series(
        get_neighbor_stats(
            odiac_data,
            int(row['pixel_row']),
            int(row['pixel_col']),
            nodata=odiac_nodata,
            radius=SPIKE_NEIGHBOR_RADIUS,
        ),
        index=['neighbor_mean_3x3', 'neighbor_max_3x3', 'neighbor_valid_count'],
    ),
    axis=1,
)
carbon_df = pd.concat([carbon_df, neighbor_stats], axis=1)
carbon_df['neighbor_mean_3x3'] = carbon_df['neighbor_mean_3x3'].fillna(carbon_df['carbon_emission'])
carbon_df['neighbor_max_3x3'] = carbon_df['neighbor_max_3x3'].fillna(carbon_df['carbon_emission'])
carbon_df['neighbor_valid_count'] = carbon_df['neighbor_valid_count'].fillna(0).astype(int)
carbon_df['spike_ratio'] = carbon_df['carbon_emission'] / carbon_df['neighbor_mean_3x3'].clip(lower=1e-6)
spike_high_threshold = float(carbon_df['carbon_emission'].quantile(SPIKE_HIGH_QUANTILE))
spike_mask = (
    (carbon_df['carbon_emission'] >= spike_high_threshold)
    & (carbon_df['spike_ratio'] >= SPIKE_RATIO_THRESHOLD)
    & (carbon_df['pixel_group_count'] == 1)
    & (carbon_df['match_count'] == 1)
)
carbon_df['label_flag'] = np.where(spike_mask, 'spike_outlier', 'raw')
carbon_df['adjusted_carbon_emission'] = carbon_df['carbon_emission']
carbon_df.loc[spike_mask, 'adjusted_carbon_emission'] = np.minimum(
    carbon_df.loc[spike_mask, 'carbon_emission'],
    carbon_df.loc[spike_mask, 'neighbor_mean_3x3'] * SPIKE_CAP_MULTIPLIER,
)
carbon_df['adjustment_rule'] = np.where(
    spike_mask,
    f'min(raw, neighbor_mean_3x3*{SPIKE_CAP_MULTIPLIER:g})',
    'none',
)
carbon_df['adjusted_total_carbon'] = carbon_df['adjusted_carbon_emission'] * carbon_df['area_km2']
carbon_df['label_source'] = LABEL_SOURCE

# 保存结果
carbon_df[
    [
        'UID',
        'carbon_emission',
        'adjusted_carbon_emission',
        'area_m2',
        'area_km2',
        'total_carbon',
        'adjusted_total_carbon',
        'BD',
        'pixel_row',
        'pixel_col',
        'pixel_group',
        'pixel_group_count',
        'match_count',
        'neighbor_mean_3x3',
        'neighbor_max_3x3',
        'neighbor_valid_count',
        'spike_ratio',
        'label_flag',
        'adjustment_rule',
        'label_source',
    ]
].to_csv(
    OUTPUT_CSV, index=False
)
print(f"  4.2 ✓ 碳排放数据已保存: {OUTPUT_CSV}")

print(f"\n  碳排放统计:")
print(f"      最小值: {carbon_df['carbon_emission'].min():.6f} ton/km²")
print(f"      最大值: {carbon_df['carbon_emission'].max():.6f} ton/km²")
print(f"      平均值: {carbon_df['carbon_emission'].mean():.6f} ton/km²")
print(f"      中位数: {carbon_df['carbon_emission'].median():.6f} ton/km²")
print(f"      标准差: {carbon_df['carbon_emission'].std():.6f} ton/km²")
print(f"      尖峰高值阈值(p{SPIKE_HIGH_QUANTILE*100:.2f}): {spike_high_threshold:.6f} ton/km²")
print(f"      尖峰样本数: {int(spike_mask.sum())}")

print(f"\n  阶段4耗时: {timedelta(seconds=int(time.time() - stage_start))}")

# ==================== 步骤5：生成街道网络边 ====================
print("\n【阶段5】生成街道网络边...")
print("-" * 70)

stage_start = time.time()

# 重新排序UID（与POI/Image图保持一致）
carbon_df = carbon_df.sort_values('UID').reset_index(drop=True)

# 获取街区中心点
print("  5.1 计算街区中心点...")
centroids = blocks_valid.copy()
centroids['geometry'] = centroids.geometry.centroid
coords = np.column_stack([centroids.geometry.x, centroids.geometry.y])

# 计算自适应距离阈值
avg_area = blocks_valid.geometry.area.mean()
avg_distance = np.sqrt(avg_area) * NEIGHBOR_DISTANCE_FACTOR
print(f"  5.2 邻接距离阈值: {avg_distance:.2f} m ({NEIGHBOR_DISTANCE_FACTOR}倍平均边长)")

# 查询邻居
print("  5.3 查询空间邻接关系...")
tree = cKDTree(coords)
edges = tree.query_pairs(r=avg_distance, output_type='ndarray')

print(f"      ✓ 生成的边数: {len(edges)}")

# 保存边数据
edge_df = pd.DataFrame(edges, columns=['source', 'target'])
edge_df.to_csv(EDGE_CSV, index=False, header=False)
print(f"  5.4 ✓ 边数据已保存: {EDGE_CSV}")

print(f"\n  阶段5耗时: {timedelta(seconds=int(time.time() - stage_start))}")

# ==================== 步骤6：生成特征和标签文件 ====================
print("\n【阶段6】生成特征和标签文件...")
print("-" * 70)

stage_start = time.time()

# 使用平方根变换（与dataload.py中的变换一致）
# y = sqrt(y_tons * 1e6)
print("  6.1 计算标签（平方根变换）...")
carbon_df['label'] = np.sqrt(carbon_df['carbon_emission'] * 1e6)
print(f"      ✓ 标签定义: {LABEL_SOURCE}")

# 第一列保留原始标签，第二列写入修正标签，训练时可按列切换。
feature_df = carbon_df[['carbon_emission', 'adjusted_carbon_emission', 'area_km2', 'BD']].copy()
feature_df['log_carbon'] = np.log1p(carbon_df['carbon_emission'])
feature_df['log_adjusted_carbon'] = np.log1p(carbon_df['adjusted_carbon_emission'])

feature_df.to_csv(FEATURE_CSV, index=False, header=False)
print(f"  6.2 ✓ 特征数据已保存: {FEATURE_CSV}")
print(f"      特征维度: {feature_df.shape[1]}")

print(f"\n  阶段6耗时: {timedelta(seconds=int(time.time() - stage_start))}")

# ==================== 步骤7：训练/测试划分 ====================
print("\n【阶段7】训练/测试划分...")
print("-" * 70)

stage_start = time.time()

n_samples = len(carbon_df)
train_groups, test_groups, group_stats = build_group_balanced_split(
    carbon_df,
    group_col='pixel_group',
    target_col='carbon_emission',
    train_ratio=TRAIN_RATIO,
    random_seed=RANDOM_SEED,
)

train_mask = carbon_df['pixel_group'].isin(train_groups)
test_mask = carbon_df['pixel_group'].isin(test_groups)
train_indices = carbon_df.index[train_mask].to_numpy()
test_indices = carbon_df.index[test_mask].to_numpy()

high_value_threshold = 5000
train_high_count = int((carbon_df.loc[train_mask, 'carbon_emission'] > high_value_threshold).sum())
test_high_count = int((carbon_df.loc[test_mask, 'carbon_emission'] > high_value_threshold).sum())

print(f"  7.1 划分统计:")
print(f"      总样本数: {n_samples}")
print(f"      训练集: {len(train_indices)} ({len(train_indices)/n_samples*100:.1f}%)")
print(f"      测试集: {len(test_indices)} ({len(test_indices)/n_samples*100:.1f}%)")
print(f"      像元group总数: {len(group_stats)}")
print(f"      训练group数: {len(train_groups)}")
print(f"      测试group数: {len(test_groups)}")
print(f"      随机种子: {RANDOM_SEED}")
print(f"      高值样本阈值: carbon_emission > {high_value_threshold}")
print(f"      训练高值样本数: {train_high_count}")
print(f"      测试高值样本数: {test_high_count}")

# 保存划分结果
pd.DataFrame(train_indices).to_csv(TRAIN_CSV, index=False, header=False)
pd.DataFrame(test_indices).to_csv(TEST_CSV, index=False, header=False)
print(f"\n  7.2 ✓ 训练集索引: {TRAIN_CSV}")
print(f"  7.3 ✓ 测试集索引: {TEST_CSV}")

print(f"\n  阶段7耗时: {timedelta(seconds=int(time.time() - stage_start))}")

# ==================== 步骤8：生成汇总报告 ====================
print("\n" + "=" * 70)
print("处理完成！")
print("=" * 70)

print(f"\n【输出文件汇总】")
print("-" * 70)
print(f"  1. 碳排放数据: {OUTPUT_CSV}")
print(
    "     包含字段: UID, carbon_emission, adjusted_carbon_emission, area_m2, area_km2, "
    "total_carbon, adjusted_total_carbon, BD, pixel_row, pixel_col, pixel_group, "
    "pixel_group_count, match_count, neighbor_mean_3x3, neighbor_max_3x3, "
    "neighbor_valid_count, spike_ratio, label_flag, adjustment_rule, label_source"
)
print(f"     样本数: {len(carbon_df)}")
print()
print(f"  2. 街道网络边: {EDGE_CSV}")
print(f"     边数: {len(edges)}")
print()
print(f"  3. 节点特征: {FEATURE_CSV}")
print(f"     特征维度: {feature_df.shape[1]}")
print("     第1列=carbon_emission, 第2列=adjusted_carbon_emission")
print()
print(f"  4. 训练集索引: {TRAIN_CSV}")
print(f"     样本数: {len(train_indices)}")
print()
print(f"  5. 测试集索引: {TEST_CSV}")
print(f"     样本数: {len(test_indices)}")

print(f"\n【方法参数】")
print("-" * 70)
print(f"  OAP阈值: {OAP_THRESHOLD}")
print(f"  邻接距离系数: {NEIGHBOR_DISTANCE_FACTOR}")
print(f"  训练集比例: {TRAIN_RATIO}")
print(f"  随机种子: {RANDOM_SEED}")
print(f"  标签定义: {LABEL_SOURCE}")

print(f"\n【数据质量检查】")
print("-" * 70)
print(f"  输入街区文件: sy_main_260208_resort.shp")
print(f"  有效街区数: {len(carbon_df)}")
print(f"  与POI图数量匹配: {len(carbon_df)} == 2886")
print(f"  与Image图数量匹配: {len(carbon_df)} == 2886")
print(f"  UID范围: {carbon_df['UID'].min()} to {carbon_df['UID'].max()}")
print(f"  建筑密度范围: [{carbon_df['BD'].min():.4f}, {carbon_df['BD'].max():.4f}]")
print(f"  碳排放范围: [{carbon_df['carbon_emission'].min():.6f}, {carbon_df['carbon_emission'].max():.6f}]")
print(f"  像元group重叠(train/test): 0（由 group 切分保证）")

timer.print_footer()

print("\n【下一步操作】")
print("-" * 70)
print("  1. 检查 block_carbon_odiac.csv 中的 area/pixel_group 是否符合预期")
print("  2. 重新训练 MutilGNN.py 并观察高值样本是否不再集中于测试集")
print("  3. 如需更新缓存，执行 build_graph_cache.py")
print()
print(f"  所有文件已保存到: {RUNTIME_DATA_ROOT}")
print()
