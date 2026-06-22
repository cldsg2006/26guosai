# 节点特征格式规范（项目正式版）

## 1. 节点定义
节点 = 沈阳市城区街区单元

## 2. 特征来源
shenyang_feature.csv

## 3. 节点特征组成
1. 建筑形态特征：建筑面积、建筑密度、街区面积
2. 碳排放基础特征：carbon_emission、adjusted_carbon_emission
3. 空间辅助特征：log_carbon、BD 等

## 4. 格式标准
- 维度：自动适配（当前为 6 维）
- 数据类型：float32
- 存储格式：CSV
- 归一化：已完成
- 形状：[num_nodes, feature_dim]

## 5. 字段顺序（固定）
0: carbon_emission
1: adjusted_carbon_emission
2: area_km2
3: BD
4: log_carbon
5: log_adjusted_carbon