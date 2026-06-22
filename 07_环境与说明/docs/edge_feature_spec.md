# 边特征格式规范

## 1. 边定义
边 = 街区之间的街道拓扑连接

## 2. 边数据来源
shenyang_edge.csv

## 3. 边索引格式
u               起点街区ID
v               终点街区ID

## 4. 边特征格式
distance        街区距离
connectivity    道路连通强度
adj_type        相邻类型

## 5. 格式标准
- 边索引形状：[2, num_edges]
- 边特征形状：[num_edges, edge_dim]
- 类型：float32 / int