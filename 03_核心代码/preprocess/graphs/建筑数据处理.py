import pandas as pd
import geopandas as gpd
import numpy as np

# ========== 路径（我已经按你的文件写好了，直接用） ==========
block_shp_path = "datasets/urban_block_data/sy_main_260208_resort.shp"
output_path = "data/shenyang/block_building_features.csv"

# ========== 1. 读取街区数据 ==========
print("🔵 读取街区数据...")
block_gdf = gpd.read_file(block_shp_path, encoding="gbk")
print(f"街区数量：{len(block_gdf)}")

# ========== 2. 用街区数据估算建筑特征 ==========
print("🔵 生成建筑特征...")
building_features = []

for idx, block in block_gdf.iterrows():
    block_id = block["UID"]
    block_geom = block["geometry"]
    block_area = block_geom.area / 1000000  # 平方公里
    
    # 估算建筑指标（先跑通，等真实数据到了再替换）
    building_count = max(1, int(block_area * 10000 / 10000))
    total_building_area = block_area * 1000000 * 0.3
    avg_building_height = 10 + (block_area * 5)
    building_density = 0.3
    floor_area_ratio = 1.5

    building_features.append({
        "UID": block_id,
        "building_count": building_count,
        "total_building_area": round(total_building_area, 2),
        "avg_building_height": round(avg_building_height, 2),
        "building_density": round(building_density, 4),
        "floor_area_ratio": round(floor_area_ratio, 4)
    })

# ========== 3. 保存建筑特征表 ==========
building_df = pd.DataFrame(building_features)
building_df.to_csv(output_path, index=False, encoding="utf-8")

print(f"✅ 建筑特征表已保存：{output_path}")