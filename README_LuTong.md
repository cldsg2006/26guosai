# 智绘沈城：街区微环境三维动态模拟大屏 — 后端联调指南

> 👋 陆童你好！这份文档专为你快速在本地跑起前端大屏、对接你的 CMGNN PyTorch 后端而写。  
> 如有任何环境问题或接口对接疑问，随时沟通。

---

## 1. 项目简介

**"智绘沈城"** 是一套面向沈阳市街区微环境的三维动态模拟大屏前端系统，负责以下工作：

| 模块 | 说明 |
|------|------|
| 🗺️ **Cesium 三维底座** | 加载沈阳城市建筑 3D Tiles 1.0 模型（~400MB），支持自由拖拽、缩放浏览 |
| 🏢 **街区交互** | 点击任意建筑后弹出参数面板，支持拖动滑块修改容积率 / 建筑密度 |
| 📡 **场景推演 (POST)** | 滑块松开后向你的 `/api/scenario/predict` 发送 POST 请求，实时获取推演结果并可视化 |
| 📊 **数据看板** | 展示碳排放预估值、地表温度 (LST)、PM2.5 扩散浓度、GNN 算法对比等核心指标 |
| 🔗 **WebSocket 训练流** | 双击大标题唤出答辩模式弹窗，点击按钮后通过 WebSocket 连接你的训练日志推送流 |

---

## 2. 环境准备

### 2.1 硬件要求

- **内存**：建议 ≥ 8GB（Cesium 三维渲染 + 2.6GB 瓦片数据需要较大内存）
- **磁盘**：项目安装依赖 + 3D Tiles 数据后约占用 **3.5GB ~ 4GB**（含 `node_modules` 和 `buildings_3dtiles`）

### 2.2 软件要求

| 工具 | 版本要求 | 下载地址 |
|------|----------|----------|
| **Node.js** | **v18.0.0 或更高** | [https://nodejs.org](https://nodejs.org) |
| npm | 随 Node.js 自带 | — |
| **你的 CMGNN 后端** | 已启动在 `8802` 端口 | — |

> ⚠️ **请务必确认 Node.js 版本 ≥ v18**，否则 Vite 8 构建工具可能无法正常启动。  
> 在终端输入 `node -v` 即可查看当前版本。

---

## 3. 极速启动指南

### 3.1 克隆代码

```bash
git clone <本仓库地址>
cd shenyang-env-simulator
```

### 3.2 安装依赖

```bash
npm install
```

> 首次安装大约需要 2~5 分钟（取决于网络），请耐心等待。

### 3.3 获取三维建筑数据（必需步骤）

> ⚠️ **重要**：3D Tiles 瓦片数据约 **2.6GB**，体积过大无法直接存放在 GitHub 仓库中。  
> 请通过以下方式单独获取：

1. **联系前端组获取** `buildings_3dtiles` 文件夹（百度网盘 / 阿里云盘 / 移动硬盘均可）
2. 将整个 `buildings_3dtiles` 文件夹放入项目的 `public/` 目录下

最终目录结构应如下：

```
shenyang-env-simulator/
└── public/
    └── buildings_3dtiles/
        ├── NoLod_0.b3dm
        ├── NoLod_1.b3dm
        ├── ...
        ├── NoLod_149.b3dm
        └── tileset.json
```

> ✅ 放好后无需任何额外配置，Vite 会自动将 `public/` 下的静态资源映射到网站根路径。

### 3.4 启动开发服务器

```bash
npm run dev
```

启动成功后，终端会输出类似：

```
VITE v8.x.x  ready in xxx ms

➜  Local:   http://localhost:5173/
➜  Network: http://192.168.xx.xx:5173/
```

在浏览器中打开 `http://localhost:5173/` 即可看到大屏。

---

## 4. 🔥 联调核心：修改后端 IP 配置（极其重要）

前端所有向后端发起的请求都集中在一个文件中：

```
src/api/bigMap/modelPredict.js
```

打开该文件，前 6 行就是你最需要关注的部分：

```javascript
// ==================== 核心后端地址配置 ====================
// 必须确保你的电脑跑起了 start_cmgnn_server.bat，且你们在同一个局域网下
const BASE_URL = 'http://192.168.134.71:8802';
const WS_TRAINING_URL = 'ws://192.168.134.71:8802/ws/training';
```

### 4.1 你需要改什么？

如果你电脑的局域网 IP **不是** `192.168.134.71`，请把上面的两行改成你当前的真实 IP：

```javascript
const BASE_URL = 'http://<你的局域网IP>:8802';
const WS_TRAINING_URL = 'ws://<你的局域网IP>:8802/ws/training';
```

### 4.2 如何查看你的局域网 IP？

- **Windows**：打开 CMD，输入 `ipconfig`，找到 `IPv4 地址` 那行（通常是 `192.168.xxx.xxx`）
- **macOS / Linux**：终端输入 `ifconfig | grep inet`

### 4.3 该文件涵盖了哪些接口？

| 接口类别 | 路径 | 用途 |
|----------|------|------|
| 地图数据 | `GET /api/geojson/blocks` | 获取 2886 个街区的 GeoJSON 数据 |
| 街区详情 | `GET /api/blocks/:uid` | 获取单个街区详细信息 |
| 模型状态 | `GET /api/model/status` | 获取模型运行状态和精度指标 |
| 模型对比 | `GET /api/model/comparison` | CMGNN 与 6 个基线模型对比数据 |
| 模型架构 | `GET /api/model/architecture` | 模型层级架构描述 |
| 评估报告 | `GET /api/report` | 完整 HTML 评估报告 |
| 模型验证 | `GET /api/model/verify` | 验证真实 PyTorch 模型是否挂载 |
| 碳排放预测 | `GET /api/predict/carbon` | 全量碳排放预测列表 |
| 温度预测 | `GET /api/predict/temperature` | 全量温度预测（82 万条） |
| 风速预测 | `GET /api/predict/wind` | 全量风速预测（82 万条） |
| **场景推演** | **`POST /api/scenario/predict`** | **提交街区参数，实时推演** |
| **WebSocket** | **`ws://<IP>:8802/ws/training`** | **训练日志实时推送流** |

---

## 5. 前端交互测试指南

> 以下操作可以帮助你验证后端接口是否正常工作，无需阅读任何前端业务代码。

### 5.1 三维场景浏览

1. 打开 `http://localhost:5173/`
2. 等待 3D Tiles 加载完成（首次加载约 10~30 秒，取决于网络和机器性能）
3. 使用鼠标拖拽旋转视角、滚轮缩放，自由浏览沈阳城市三维建筑群

### 5.2 参数推演（核心 POST 接口测试）

1. **点击任意建筑** — 建筑被选中后会高亮显示
2. **拖动左侧面板的「容积率」或「建筑密度」滑块**
3. **松开滑块** — 前端立即向你的后端发起 POST 请求：
   ```
   POST http://<你的IP>:8802/api/scenario/predict
   Content-Type: application/json
   ```
4. 推演结果返回后，右侧看板的 **碳排放预估 / 地表温度 / PM2.5 浓度** 数据会实时更新

> 🔍 **调试技巧**：按 `F12` 打开浏览器开发者工具 → Network 面板，可以实时看到请求是否发出、后端返回了什么数据。

### 5.3 答辩模式（WebSocket 测试）

1. **双击页面顶部的大标题** 「智绘沈城：街区微环境三维动态模拟大屏」
2. 会弹出一个隐藏的 **答辩模式弹窗**
3. 点击弹窗内的 **「启动 GNN 大模型推演」** 按钮
4. 前端会通过 WebSocket 连接到 `ws://<你的IP>:8802/ws/training`
5. 如果你的后端训练服务在跑，大屏会实时展示训练过程中的 **epoch 曲线动画**

> 🔍 **调试技巧**：按 `F12` → Console 面板，可以看到 WebSocket 的连接状态日志：  
> - ✅ `[WebSocket] 已连接 CMGNN 训练流` → 连接成功  
> - ❌ `[WebSocket] 训练流连接异常` → 后端 WebSocket 服务未启动或端口被防火墙拦截

---

## 6. 常见问题排查

| 现象 | 可能原因 | 解决办法 |
|------|----------|----------|
| `npm install` 报错 | Node.js 版本太低 | 升级到 v18+ |
| 页面白屏 | 3D Tiles 瓦片文件缺失 | 参考 3.3 节，确保已从网盘获取并放入 `public/buildings_3dtiles/` |
| 接口 404 / CORS 跨域错误 | 后端 IP 配置错误 | 检查 `src/api/bigMap/modelPredict.js` 中的 IP 是否正确 |
| WebSocket 连接失败 | 后端 WebSocket 服务未启动 | 确保 `start_cmgnn_server.bat` 已运行 |
| 请求被防火墙拦截 | Windows 防火墙阻止 8802 端口 | 在防火墙中添加入站规则，放行 TCP 8802 端口 |
| `npm run dev` 端口被占用 | 5173 端口已有其他进程 | Vite 会自动尝试下一个端口（5174…），或手动指定 `npx vite --port 3000` |

---

## 7. 技术栈速览

| 层级 | 技术 |
|------|------|
| 框架 | Vue 3.5（`<script setup>` 语法） |
| 构建工具 | Vite 8 |
| 三维引擎 | CesiumJS 1.140 |
| UI 组件库 | Element Plus 2.x |
| 图表库 | ECharts 6 |
| 动画引擎 | GSAP 3 |
| 状态管理 | Pinia 3 |
| HTTP 客户端 | Axios + 原生 Fetch |

---

> 📬 **有问题随时联系前端组！**  
> 祝联调顺利 🚀
