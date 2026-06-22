# -*- coding: utf-8 -*-
"""
CMGNN → ArcGIS 产品文件导出脚本
输出: 评委评委可在 ArcGIS / QGIS 中打开的 .shp 和 .tif 文件

使用方法:
    conda activate cmgnn
    python export_gis_products.py

依赖: geopandas, fiona, rasterio (cmgnn 环境已安装)
"""

import csv
import json
import os
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "GIS产品文件"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ===================== 输入文件路径 =====================
BLOCK_SHP = BASE_DIR / "datasets" / "urban_block_data" / "sy_main_260208_resort.shp"
REGRESSION_CSV = BASE_DIR / "data" / "shenyang" / "shenyang_regression_results.csv"
CARBON_ERROR_CSV = BASE_DIR / "data" / "shenyang" / "carbon_with_error.csv"
TRUE_JSON = BASE_DIR / "true_by_uid.json"
PRED_JSON = BASE_DIR / "pred_by_uid.json"
TEMP_JSON = BASE_DIR / "temp_prediction_result.json"
WIND_JSON = BASE_DIR / "wind_prediction_result.json"


# ===================== 辅助函数 =====================
def classify_error(abs_err: float) -> str:
    """误差分级"""
    if abs_err < 100:
        return "A_优"
    elif abs_err < 500:
        return "B_良"
    elif abs_err < 2000:
        return "C_中"
    else:
        return "D_差"


def truncate_field(name: str, max_len: int = 10) -> str:
    """SHP 的 DBF 格式字段名最长 10 字符"""
    return name[:max_len]


# ====================================================================
# 产品 1: 街区碳排预测 Shapefile（最重要）
# ====================================================================
def export_carbon_shapefile():
    """将 CMGNN 预测结果合并到街区 geometry, 导出为 SHP"""
    print("=" * 60)
    print("产品 1: 沈阳市街区碳排预测 Shapefile")
    print("=" * 60)

    # 1. 加载街区 geometry
    print("[1/4] 加载街区边界 shapefile...")
    gdf = gpd.read_file(BLOCK_SHP)
    gdf["UID"] = gdf["UID"].astype(int)
    print(f"  街区数: {len(gdf)}, CRS: {gdf.crs}")

    # 2. 加载预测结果
    print("[2/4] 加载 CMGNN 预测结果...")
    pred_rows = {}
    with open(REGRESSION_CSV, "r") as f:
        for row in csv.DictReader(f):
            uid = int(row["UID"])
            pred_rows[uid] = {
                "Split": row["Split"],
                "Pred_C": round(float(row["Predicted_CarbonEmission"]), 2),
                "True_C": round(float(row["True_CarbonEmission"]), 2),
                "Abs_Err": round(float(row["Absolute_Error"]), 2),
            }
    print(f"  预测结果: {len(pred_rows)} 条")

    # 3. 合并
    print("[3/4] 合并属性...")
    pred_df = pd.DataFrame.from_dict(pred_rows, orient="index")
    pred_df.index.name = "UID"

    gdf = gdf.merge(pred_df, left_on="UID", right_index=True, how="left")

    # 计算误差等级
    gdf["ErrClass"] = gdf["Abs_Err"].apply(lambda x: classify_error(x) if pd.notna(x) else "")

    # 计算 RMSE 贡献 (per block)
    gdf["SE"] = gdf["Abs_Err"] ** 2  # Squared Error

    # 保留需要的列 (SHP 字段名不超过 10 字符)
    gdf = gdf[["UID", "Split", "True_C", "Pred_C", "Abs_Err", "ErrClass", "SE", "geometry"]]

    # 4. 导出 (两个坐标系)
    print("[4/4] 导出 shapefile...")

    # 4a. EPSG:3857 (原始投影 - Web墨卡托)
    shp_3857 = OUT_DIR / "Shenyang_Carbon_Prediction_3857.shp"
    gdf.to_file(shp_3857, encoding="utf-8")
    print(f"  [OK] {shp_3857}")

    # 4b. EPSG:4326 (WGS84 经纬度 - 推荐, ArcGIS 直接打开)
    gdf_wgs84 = gdf.to_crs("EPSG:4326")
    shp_4326 = OUT_DIR / "Shenyang_Carbon_Prediction_WGS84.shp"
    gdf_wgs84.to_file(shp_4326, encoding="utf-8")
    print(f"  [OK] {shp_4326} (WGS84, 推荐)")

    # 4c. 同时导出 GeoJSON 作为备用
    geojson_path = OUT_DIR / "Shenyang_Carbon_Prediction.geojson"
    gdf_wgs84.to_file(geojson_path, driver="GeoJSON", encoding="utf-8")
    print(f"  [OK] {geojson_path}")

    # 统计
    n_total = len(gdf)
    n_train = (gdf["Split"] == "train").sum()
    n_test = (gdf["Split"] == "test").sum()
    n_unknown = n_total - n_train - n_test
    print(f"\n  总计: {n_total} 街区 (Train={n_train}, Test={n_test}, Unknown={n_unknown})")

    return gdf_wgs84


# ====================================================================
# 产品 2: 碳排预测栅格 TIF
# ====================================================================
def export_carbon_raster():
    """将街区碳排预测值栅格化, 导出为 GeoTIFF"""
    print("\n" + "=" * 60)
    print("产品 2: 沈阳市碳排预测栅格 TIF")
    print("=" * 60)

    try:
        import rasterio
        from rasterio.features import rasterize
        from rasterio.transform import from_bounds
    except ImportError:
        print("  [SKIP] rasterio 不可用")
        return

    print("[1/3] 加载街区数据...")
    gdf = gpd.read_file(BLOCK_SHP)
    gdf["UID"] = gdf["UID"].astype(int)

    # 加载预测
    pred_map = {}
    with open(REGRESSION_CSV, "r") as f:
        for row in csv.DictReader(f):
            pred_map[int(row["UID"])] = float(row["Predicted_CarbonEmission"])

    gdf["Pred_C"] = gdf["UID"].map(pred_map)
    gdf = gdf[gdf["Pred_C"].notna()]

    # 转为 WGS84 经纬度
    gdf = gdf.to_crs("EPSG:4326")

    print("[2/3] 创建栅格...")
    # 栅格参数
    resolution = 0.002  # 约 200m/像素
    bounds = gdf.total_bounds  # [minx, miny, maxx, maxy]
    width = int((bounds[2] - bounds[0]) / resolution) + 1
    height = int((bounds[3] - bounds[1]) / resolution) + 1
    transform = from_bounds(bounds[0], bounds[1], bounds[2], bounds[3], width, height)

    # 准备几何和值
    shapes = ((geom, val) for geom, val in zip(gdf.geometry, gdf["Pred_C"]))

    # 栅格化
    raster = rasterize(
        shapes=shapes,
        out_shape=(height, width),
        transform=transform,
        fill=-9999,
        dtype="float32",
        all_touched=True,
    )

    # 写 GeoTIFF
    print("[3/3] 写 GeoTIFF...")
    tif_path = OUT_DIR / "Shenyang_Carbon_Prediction.tif"
    with rasterio.open(
        tif_path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
        nodata=-9999,
        compress="lzw",
    ) as dst:
        dst.write(raster, 1)
        dst.set_band_description(1, "Predicted Carbon Emission (tCO2)")

    print(f"  [OK] {tif_path}")
    print(f"  分辨率: {width}x{height} ({resolution:.4f} deg/pixel)")
    print(f"  范围: {bounds}")


# ====================================================================
# 产品 3: 温度/风速预测统计
# ====================================================================
def report_temp_wind_stats():
    """温度/风速数据统计 (网格点数据无经纬度, 无法生成点 SHP)"""
    print("\n" + "=" * 60)
    print("产品 3: 温度/风速预测统计")
    print("=" * 60)

    for label, json_path in [
        ("温度预测", TEMP_JSON),
        ("风速预测", WIND_JSON),
    ]:
        if not json_path.exists():
            print(f"  [SKIP] {json_path} 不存在")
            continue

        print(f"\n  {label}:")
        with open(json_path, "r") as f:
            data = json.load(f)

        values = [item["Value"] for item in data]
        vals = np.array(values)
        print(f"    数据量: {len(data):,} 个网格点")
        print(f"    范围: {vals.min():.2f} ~ {vals.max():.2f}")
        print(f"    均值: {vals.mean():.2f}")
        print(f"    标准差: {vals.std():.2f}")
        print(f"    [NOTE] 网格点数据无经纬度坐标, 未生成 SHP")


# ====================================================================
# 产品 4: 多模型对比结果（街区级属性表）
# ====================================================================
def export_model_comparison_shp():
    """导出含多模型指标的完整属性 shapefile"""
    print("\n" + "=" * 60)
    print("产品 4: 街区详细属性 Shapefile（含建筑特征）")
    print("=" * 60)

    # 尝试读取建筑特征
    building_csv = BASE_DIR / "data" / "shenyang" / "block_building_features.csv"
    odiac_csv = BASE_DIR / "data" / "shenyang" / "block_carbon_odiac.csv"

    print("[1/4] 加载几何...")
    gdf = gpd.read_file(BLOCK_SHP)
    gdf["UID"] = gdf["UID"].astype(int)

    # 加载预测
    print("[2/4] 合并预测...")
    pred_map = {}
    with open(REGRESSION_CSV, "r") as f:
        for row in csv.DictReader(f):
            uid = int(row["UID"])
            pred_map[uid] = {
                "PredC": round(float(row["Predicted_CarbonEmission"]), 2),
                "TrueC": round(float(row["True_CarbonEmission"]), 2),
                "AbsErr": round(float(row["Absolute_Error"]), 2),
                "Split": row["Split"],
            }

    pred_df = pd.DataFrame.from_dict(pred_map, orient="index")
    pred_df.index.name = "UID"
    gdf = gdf.merge(pred_df, left_on="UID", right_index=True, how="left")
    gdf["ErrClass"] = gdf["AbsErr"].apply(lambda x: classify_error(x) if pd.notna(x) else "")

    # 加载建筑特征
    if building_csv.exists():
        print("[3/4] 合并建筑特征...")
        bld = pd.read_csv(building_csv)
        bld.columns = [c.strip() for c in bld.columns]
        if "UID" in bld.columns:
            bld["UID"] = bld["UID"].astype(int)
            # 只取数值列
            bld_cols = ["UID"] + [c for c in bld.columns if c != "UID" and bld[c].dtype in ["float64", "int64"]]
            bld = bld[bld_cols]
            # 重命名以符合 SHP 10 字符限制
            rename_map = {}
            for c in bld.columns:
                if len(c) > 10:
                    rename_map[c] = c[:10]
            bld = bld.rename(columns=rename_map)
            gdf = gdf.merge(bld, on="UID", how="left")

    # 转 WGS84
    gdf = gdf.to_crs("EPSG:4326")

    # 简化字段名
    gdf = gdf.rename(columns={
        "PredC": "PredCarbon",
        "TrueC": "TrueCarbon",
        "AbsErr": "AbsError",
        "ErrClass": "ErrClass",
    })

    # 只保留关键字段
    key_cols = [c for c in gdf.columns if c not in ["rUID", "area_m2", "lwr", "compact", "min_angle", "area"]]
    gdf = gdf[key_cols]

    print("[4/4] 导出...")
    shp_path = OUT_DIR / "Shenyang_Detailed_Blocks_WGS84.shp"
    gdf.to_file(shp_path, encoding="utf-8")

    geojson_path = OUT_DIR / "Shenyang_Detailed_Blocks.geojson"
    # 对于大型geojson, 分块保存
    gdf.to_file(geojson_path, driver="GeoJSON", encoding="utf-8")

    print(f"  [OK] {shp_path}")
    print(f"  [OK] {geojson_path}")
    print(f"  字段数: {len(gdf.columns)}")
    print(f"  字段列表: {list(gdf.columns)}")


# ====================================================================
# 产品 5: 碳排差值（残差）空间分布 Shapefile
# ====================================================================
def export_residual_shapefile():
    """导出预测残差的空间分布 (用于分析模型在哪些区域偏差大)"""
    print("\n" + "=" * 60)
    print("产品 5: 预测残差空间分布 Shapefile")
    print("=" * 60)

    gdf = gpd.read_file(BLOCK_SHP)
    gdf["UID"] = gdf["UID"].astype(int)

    pred_map = {}
    with open(REGRESSION_CSV, "r") as f:
        for row in csv.DictReader(f):
            uid = int(row["UID"])
            pred_map[uid] = {
                "Pred": float(row["Predicted_CarbonEmission"]),
                "True": float(row["True_CarbonEmission"]),
                "AbsErr": float(row["Absolute_Error"]),
            }

    pred_df = pd.DataFrame.from_dict(pred_map, orient="index")
    pred_df.index.name = "UID"
    gdf = gdf.merge(pred_df, left_on="UID", right_index=True, how="left")

    # 计算残差 (pred - true, 正值=高估, 负值=低估)
    gdf["Residual"] = gdf["Pred"] - gdf["True"]
    gdf["RelErr_pct"] = ((gdf["Pred"] - gdf["True"]) / gdf["True"].replace(0, np.nan) * 100).round(1)
    gdf["AbsErr"] = gdf["AbsErr"].round(2)

    gdf = gdf.to_crs("EPSG:4326")
    gdf = gdf[["UID", "Pred", "True", "Residual", "RelErr_pct", "AbsErr", "geometry"]]
    # Rename for SHP compatibility
    gdf = gdf.rename(columns={
        "Residual": "Residual",
        "RelErr_pct": "RelErrPct",
        "AbsErr": "AbsError",
    })

    shp_path = OUT_DIR / "Shenyang_Carbon_Residuals_WGS84.shp"
    gdf.to_file(shp_path, encoding="utf-8")
    print(f"  [OK] {shp_path}")
    print(f"  残差范围: {gdf['Residual'].min():.2f} ~ {gdf['Residual'].max():.2f} tCO2")
    print(f"  平均绝对误差: {gdf['AbsError'].mean():.2f} tCO2")

    # 统计高估/低估分布
    over = (gdf["Residual"] > 0).sum()
    under = (gdf["Residual"] < 0).sum()
    print(f"  高估街区: {over}, 低估街区: {under}")


# ====================================================================
# 主入口
# ====================================================================
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding='utf-8')
    print("╔══════════════════════════════════════════════╗")
    print("║   CMGNN → ArcGIS 产品文件导出工具          ║")
    print("║   输出目录: GIS产品文件/                    ║")
    print("╚══════════════════════════════════════════════╝")
    print()

    # 产品 1: 碳排预测 SHP
    export_carbon_shapefile()

    # 产品 2: 碳排预测栅格 TIF
    export_carbon_raster()

    # 产品 3: 温度/风速统计 (无坐标, 仅统计)
    report_temp_wind_stats()

    # 产品 4: 详细属性
    export_model_comparison_shp()

    # 产品 5: 预测残差
    export_residual_shapefile()

    # 汇总
    print("\n" + "=" * 60)
    print("导出完成! 生成的文件:")
    print("=" * 60)
    for f in sorted(OUT_DIR.iterdir()):
        size_kb = f.stat().st_size / 1024
        if size_kb > 1024:
            size_str = f"{size_kb/1024:.2f} MB"
        else:
            size_str = f"{size_kb:.1f} KB"
        print(f"  {size_str:>10s}  {f.name}")

    print(f"\n所有文件在: {OUT_DIR.absolute()}")
    print("\n使用方法:")
    print("  1. 打开 ArcGIS → Add Data → 选择 .shp 文件")
    print("  2. 打开 ArcGIS → Add Data → 选择 .tif 文件(栅格)")
    print("  3. 也可用免费 QGIS 打开 → https://qgis.org/")
    print("  4. SHP 用 WGS84 版本, ArcGIS 直接叠加底图")
