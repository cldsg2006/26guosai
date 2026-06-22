# 节点特征格式规范（项目正式版）

## 1. 节点定义
节点 = 沈阳市城区街区单元

## 2. 特征来源
`shenyang_feature.csv`
- 建筑形态特征：由 `建筑数据处理.py` 生成
- 碳排放特征：由 `block_carbon_odiac.csv` 提供
- 影像特征：由 `image_features` 数据生成

## 3. 节点特征组成
1.  **建筑形态特征（核心替换POI）**
    - building_count：街区内建筑数量
    - total_building_area：街区内建筑总面积（㎡）
    - avg_building_height：街区内建筑平均高度（m）
    - building_density：建筑密度（建筑总面积/街区总面积）
    - floor_area_ratio：容积率（建筑总面积/街区用地面积）

2.  **碳排放基础特征**
    - carbon_emission：原始碳排放总量
    - adjusted_carbon_emission：校正后碳排放总量
    - log_carbon：对数变换后的碳排放

3.  **影像特征**
    - 由遥感影像提取的特征向量（维度根据影像数据自动适配）

## 4. 格式标准
- 数据类型：float32
- 存储格式：CSV
- 归一化：已在 `graph_loader.py` 中通过 StandardScaler 完成标准化
- 形状：`[num_nodes, feature_dim]`

## 5. 字段顺序（固定）
0: UID（街区ID）
1: carbon_emission
2: adjusted_carbon_emission
3: building_count
4: total_building_area
5: avg_building_height
6: building_density
7: floor_area_ratio
8~N: 影像特征向量