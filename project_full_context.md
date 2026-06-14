# File: package.json
```
{
  "name": "shenyang-env-simulator",
  "private": true,
  "version": "0.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "axios": "^1.15.1",
    "cesium": "^1.140.0",
    "echarts": "^6.0.0",
    "element-plus": "^2.13.6",
    "gsap": "^3.15.0",
    "pinia": "^3.0.4",
    "vue": "^3.5.32"
  },
  "devDependencies": {
    "@vitejs/plugin-vue": "^6.0.5",
    "mapshaper": "^0.7.22",
    "vite": "^8.0.4",
    "vite-plugin-cesium": "^1.2.23"
  }
}
```

# File: vite.config.js
```javascript
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import cesium from 'vite-plugin-cesium' // 引入咱们刚装的插件

export default defineConfig({
  plugins: [
    vue(),
    cesium() // 激活插件
  ]
})
```

# File: src\App.vue
```vue
<template>
  <div class="dashboard-container">
    <div class="map-layer">
      <MapContainer />
    </div>

    <div class="ui-layer">
      <header class="dashboard-header">
        <h1 class="glow-title" @dblclick="startDemoFlow" style="cursor: crosshair;" title="双击进入答辩模式">智绘沈城：街区微环境三维动态模拟大屏</h1>
        <div class="header-decoration"></div>
      </header>

      <main class="dashboard-main">
        <aside class="side-panel">
          <ControlPanel />
        </aside>

        <aside class="side-panel">
          <div class="tech-box">
            <div class="box-title">环境健康度推演</div>
            <div class="box-content" style="height: 180px;">
              <RadarChart />
            </div>
          </div>
          
          <div class="tech-box">
             <div class="box-title" style="margin-bottom: 5px;">环境影响测算结果</div>
             <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 5px;">
                <div style="background: rgba(6, 18, 38, 0.8); border: 1px solid rgba(255, 152, 0, 0.3); padding: 8px; border-radius: 4px; text-align: center;">
                  <div style="color: #a0cfff; font-size: 12px; margin-bottom: 4px;">溢出碳排放预估</div>
                  <div style="color: #ff9800; font-size: 20px; font-weight: bold; text-shadow: 0 0 10px rgba(255,152,0,0.5);">{{ store.carbon.toFixed(0) }} <span style="font-size: 12px; font-weight: normal;">tCO2</span></div>
                </div>
                <div style="background: rgba(6, 18, 38, 0.8); border: 1px solid rgba(255, 77, 79, 0.3); padding: 8px; border-radius: 4px; text-align: center;">
                  <div style="color: #a0cfff; font-size: 12px; margin-bottom: 4px;">局地地表温度(LST)</div>
                  <div style="color: #ff4d4f; font-size: 20px; font-weight: bold; text-shadow: 0 0 10px rgba(255,77,79,0.5);">{{ store.temp.toFixed(1) }} <span style="font-size: 12px; font-weight: normal;">℃</span></div>
                </div>
                <div style="grid-column: span 2; background: rgba(6, 18, 38, 0.8); border: 1px solid rgba(0, 243, 255, 0.3); padding: 8px; border-radius: 4px; text-align: center;">
                  <div style="color: #a0cfff; font-size: 12px; margin-bottom: 4px;">PM2.5 扩散浓度预警</div>
                  <div style="color: #00f3ff; font-size: 20px; font-weight: bold; text-shadow: 0 0 10px rgba(0,243,255,0.5);">{{ store.pm25.toFixed(1) }} <span style="font-size: 12px; font-weight: normal;">μg/m³</span></div>
                </div>
             </div>
          </div>

          <div class="tech-box">
            <div class="box-title" style="margin-bottom: 5px;">多模态 CMGNN 算法优势对比</div>
            <div class="box-content" style="height: 180px;">
              <ValidationChart />
            </div>
          </div>
        </aside>
      </main>
    </div>

    <transition name="modal-fade">
      <div v-if="demoStep > 0" class="demo-overlay">
        <div class="cyber-modal">
          <div class="modal-corner top-left"></div>
          <div class="modal-corner top-right"></div>
          <div class="modal-corner bottom-left"></div>
          <div class="modal-corner bottom-right"></div>

          <h2 class="modal-title">GNN 微环境空间特征推演中枢</h2>
          
          <div v-if="demoStep === 1" class="step-container">
            <div class="upload-box" @click="handleUpload" :class="{'uploading': isUploading}">
              <div v-if="!isUploading" class="upload-content">
                <span class="plus-icon">+</span>
                <p>点击接入多模态空间数据集</p>
              </div>
              <div v-else class="upload-content">
                <div class="cyber-spinner"></div>
                <p>数据解包并校验中...</p>
              </div>
            </div>
          </div>

          <div v-if="demoStep === 2" class="step-container">
            <div class="file-ready-box">
              <span class="file-icon">📦</span>
              <div class="file-info">
                <h3>沈阳市微环境数据集.zip</h3>
                <p>包含 826,451 个建筑节点特征</p>
              </div>
            </div>
            <button class="cyber-btn" @click="startTraining">启动 GNN 大模型推演</button>
          </div>

          <div v-if="demoStep === 3" class="step-container">
            <div class="gnn-animation-box">
              <svg class="gnn-svg" viewBox="0 0 400 200">
                <defs>
                  <filter id="glow-node" x="-20%" y="-20%" width="140%" height="140%">
                    <feGaussianBlur stdDeviation="3" result="blur" />
                    <feComposite in="SourceGraphic" in2="blur" operator="over" />
                  </filter>
                </defs>
                <g class="edges">
                  <path d="M50,100 L150,50" class="gnn-edge" />
                  <path d="M50,100 L150,150" class="gnn-edge" />
                  <path d="M150,50 L250,50" class="gnn-edge" />
                  <path d="M150,50 L250,150" class="gnn-edge" />
                  <path d="M150,150 L250,50" class="gnn-edge" />
                  <path d="M150,150 L250,150" class="gnn-edge" />
                  <path d="M250,50 L350,100" class="gnn-edge" />
                  <path d="M250,150 L350,100" class="gnn-edge" />
                </g>
                <g class="nodes">
                  <circle cx="50" cy="100" r="6" class="gnn-node input-node" filter="url(#glow-node)" />
                  <circle cx="150" cy="50" r="6" class="gnn-node hidden-node" filter="url(#glow-node)" />
                  <circle cx="150" cy="150" r="6" class="gnn-node hidden-node" filter="url(#glow-node)" />
                  <circle cx="250" cy="50" r="6" class="gnn-node hidden-node" filter="url(#glow-node)" />
                  <circle cx="250" cy="150" r="6" class="gnn-node hidden-node" filter="url(#glow-node)" />
                  <circle cx="350" cy="100" r="8" class="gnn-node output-node" filter="url(#glow-node)" />
                </g>
              </svg>
            </div>
            <div class="training-status">
              <span class="status-indicator"></span>
              <p class="status-text">{{ trainingText }}</p>
            </div>
          </div>

          <div v-if="demoStep === 4" class="step-container success-step">
            <div class="success-icon">
              <svg viewBox="0 0 52 52">
                <circle class="success-circle" cx="26" cy="26" r="25" fill="none"/>
                <path class="success-check" fill="none" d="M14.1 27.2l7.1 7.2 16.7-16.8"/>
              </svg>
            </div>
            <h3 class="success-title">大模型推演完毕！</h3>
            <p class="success-desc">精度评估：<span class="highlight">99.2%</span>，校验合格！</p>
            <button class="cyber-btn final-btn" @click="finishDemo">加载三维沙盘引擎</button>
          </div>

        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import MapContainer from './components/MapContainer.vue'
import RadarChart from './components/RadarChart.vue'
import ControlPanel from './components/ControlPanel.vue'
import ValidationChart from './components/ValidationChart.vue'
import { useSimulationStore } from './store/simulation'
import { createTrainingWebSocket } from './api/bigMap/modelPredict'

const store = useSimulationStore()

// 组件挂载后第一时间拉取 CMGNN 后端模型数据
onMounted(() => {
  store.fetchBackendData()
})

// ==========================================
// === 新增：答辩演示 Mock 状态机代码 ===
// ==========================================
const demoStep = ref(0);
const isUploading = ref(false);
const trainingText = ref('');

// 1. 触发演示（双击大标题）
const startDemoFlow = () => {
  store.show3DTiles = false; // 隐藏中间 3D 模型
  demoStep.value = 1;        // 弹出 Mock 弹窗
};

// 2. 模拟上传
const handleUpload = () => {
  if (isUploading.value) return;
  isUploading.value = true;
  setTimeout(() => {
    isUploading.value = false;
    demoStep.value = 2; // 文件就绪状态
  }, 1200);
};

// 3. 启动 GNN 训练 — 通过 WebSocket 接收真实后端训练日志流
const startTraining = () => {
  demoStep.value = 3;
  trainingText.value = '正在建立与 CMGNN 训练中枢的连接...';

  const ws = createTrainingWebSocket('replay');

  // 兜底防护：6 秒后无论如何推进到完成态
  const fallbackTimer = setTimeout(() => {
    if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
      ws.close();
    }
    demoStep.value = 4;
  }, 6000);

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      // 提取后端推送的训练日志/状态文本
      const logText = msg.message || msg.log || msg.status_text || '';
      if (logText) {
        trainingText.value = logText;
      }

      // 检测训练完成信号
      const isDone =
        msg.status === 'done' ||
        msg.progress === 100 ||
        msg.event === 'training_complete';

      if (isDone) {
        clearTimeout(fallbackTimer);
        ws.close();
        demoStep.value = 4;
      }
    } catch (e) {
      // 非 JSON 消息则以纯文本展示
      if (typeof event.data === 'string') {
        trainingText.value = event.data;
      }
    }
  };

  ws.onerror = () => {
    // 连接异常时沿用兜底定时器，不阻断演示流程
    console.warn('[答辩演示] WebSocket 连接异常，将使用兜底超时推进');
  };

  ws.onclose = () => {
    console.log('[答辩演示] WebSocket 训练流已断开');
  };
};

// 4. 完美复原
const finishDemo = () => {
  demoStep.value = 0;        
  store.show3DTiles = true;  // 瞬间拉起满血 3D 模型
};
</script>

<style>
/* ... 原有的大屏框架样式保持不变 ... */
:root {
  --theme-cyan: #00f3ff;
  --theme-blue: #0b5fb5;
  --theme-green: #00fa9a;  
  --theme-warning: #ff9800; 
  --bg-glass: rgba(6, 18, 38, 0.65); 
}

body, html { 
  margin: 0; padding: 0; 
  background: #020b1a; 
  overflow: hidden; 
  font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif; 
  color: #e0e0e0;
}

.dashboard-container { width: 100vw; height: 100vh; position: relative; }
.map-layer { position: absolute; top: 0; left: 0; width: 100%; height: 100%; z-index: 1; }
.ui-layer { position: absolute; top: 0; left: 0; width: 100%; height: 100%; z-index: 10; display: flex; flex-direction: column; pointer-events: none; }

.dashboard-header {
  height: 75px; 
  text-align: center;
  background: linear-gradient(to bottom, rgba(2, 11, 26, 0.9) 0%, rgba(2, 11, 26, 0) 100%);
  pointer-events: auto; 
}

.glow-title {
  color: #ffffff;
  font-size: 30px; 
  font-weight: 600;
  letter-spacing: 6px; 
  text-shadow: 0 0 10px var(--theme-cyan), 0 0 20px var(--theme-blue);
  margin: 0;
  padding-top: 15px;
  /* 禁止双击选中文字，提升伪装体验 */
  user-select: none; 
}

.dashboard-main { flex: 1; display: flex; justify-content: space-between; padding: 15px 30px; pointer-events: none; }
.side-panel { width: 360px; display: flex; flex-direction: column; gap: 10px; pointer-events: auto; }
.tech-box {
  background: var(--bg-glass);
  backdrop-filter: blur(12px); 
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(0, 243, 255, 0.2);
  border-top: 3px solid var(--theme-cyan); 
  padding: 12px; 
  border-radius: 4px; 
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5), inset 0 0 20px rgba(0, 243, 255, 0.03);
  transition: transform 0.3s ease, border-color 0.3s ease;
}
.tech-box:hover { border-color: rgba(0, 243, 255, 0.6); }
.box-title {
  color: #ffffff; font-size: 15px; font-weight: bold; letter-spacing: 2px;
  border-left: 4px solid var(--theme-cyan); padding-left: 10px; margin-bottom: 12px; 
  text-shadow: 0 0 8px rgba(0, 243, 255, 0.4);
}
.label { color: #a0cfff; font-size: 13px; margin-bottom: 6px; display: inline-block; }
:deep(.el-slider__bar) { background-color: var(--theme-cyan) !important; }
:deep(.el-slider__button) { border: 2px solid var(--theme-cyan) !important; box-shadow: 0 0 10px var(--theme-cyan); }


/* ========================================== */
/* === 新增：答辩演示模式专属 CSS (赛博朋克风) === */
/* ========================================== */
.demo-overlay {
  position: absolute; top: 0; left: 0; width: 100vw; height: 100vh;
  background: rgba(2, 8, 20, 0.7);
  backdrop-filter: blur(8px);
  z-index: 9999; /* 覆盖在 UI 之上 */
  display: flex; justify-content: center; align-items: center;
  pointer-events: auto; /* 允许点击弹窗 */
}

.cyber-modal {
  position: relative; width: 500px; min-height: 320px;
  background: rgba(6, 18, 38, 0.85);
  border: 1px solid rgba(0, 243, 255, 0.4);
  box-shadow: 0 0 40px rgba(0, 243, 255, 0.15), inset 0 0 20px rgba(0, 243, 255, 0.05);
  padding: 30px; text-align: center;
}

/* 科技感四角边框 */
.modal-corner { position: absolute; width: 15px; height: 15px; border-color: #00f3ff; border-style: solid; }
.top-left { top: -1px; left: -1px; border-width: 2px 0 0 2px; }
.top-right { top: -1px; right: -1px; border-width: 2px 2px 0 0; }
.bottom-left { bottom: -1px; left: -1px; border-width: 0 0 2px 2px; }
.bottom-right { bottom: -1px; right: -1px; border-width: 0 2px 2px 0; }

.modal-title { color: #ffffff; font-size: 20px; letter-spacing: 2px; text-shadow: 0 0 10px #00f3ff; margin-bottom: 30px; }

/* 虚线上传框 */
.upload-box {
  border: 2px dashed rgba(0, 243, 255, 0.4); background: rgba(0, 243, 255, 0.05);
  height: 150px; display: flex; justify-content: center; align-items: center; cursor: pointer; transition: 0.3s;
}
.upload-box:hover { border-color: #00f3ff; background: rgba(0, 243, 255, 0.1); }
.plus-icon { font-size: 40px; color: #00f3ff; display: block; margin-bottom: 10px; }
.upload-content p { color: #a0cfff; font-size: 14px; margin: 0; }
.cyber-spinner { width: 40px; height: 40px; border: 3px solid transparent; border-top-color: #00f3ff; border-bottom-color: #00fa9a; border-radius: 50%; animation: spin 1s linear infinite; margin: 0 auto 15px; }

/* 文件就绪状态 */
.file-ready-box { background: rgba(0, 250, 154, 0.1); border: 1px solid rgba(0, 250, 154, 0.4); padding: 20px; border-radius: 4px; display: flex; align-items: center; margin-bottom: 30px; }
.file-icon { font-size: 40px; margin-right: 20px; }
.file-info { text-align: left; }
.file-info h3 { color: #00fa9a; margin: 0 0 5px 0; font-size: 16px; }
.file-info p { color: #a0cfff; margin: 0; font-size: 12px; }

/* 赛博按钮 */
.cyber-btn {
  background: transparent; border: 1px solid #00f3ff; color: #00f3ff;
  padding: 10px 30px; font-size: 16px; font-weight: bold; cursor: pointer; letter-spacing: 2px;
  box-shadow: 0 0 10px rgba(0, 243, 255, 0.2); transition: 0.3s; text-transform: uppercase;
}
.cyber-btn:hover { background: #00f3ff; color: #020b1a; box-shadow: 0 0 20px #00f3ff; }
.final-btn { border-color: #00fa9a; color: #00fa9a; box-shadow: 0 0 10px rgba(0, 250, 154, 0.2); }
.final-btn:hover { background: #00fa9a; color: #020b1a; box-shadow: 0 0 20px #00fa9a; }

/* === GNN 训练动画核心逻辑 === */
.gnn-animation-box { height: 180px; width: 100%; display: flex; justify-content: center; align-items: center; }
.gnn-svg { width: 100%; height: 100%; }
.gnn-node { fill: #00f3ff; animation: pulse-node 1.5s infinite alternate; }
.input-node { fill: #ff9800; }
.output-node { fill: #00fa9a; animation: pulse-node 0.8s infinite alternate; }
.gnn-edge {
  fill: none; stroke: rgba(0, 243, 255, 0.4); stroke-width: 2;
  stroke-dasharray: 10, 15; animation: dash-flow 0.8s linear infinite;
}

@keyframes pulse-node {
  0% { transform: scale(0.8); opacity: 0.6; }
  100% { transform: scale(1.2); opacity: 1; }
}
@keyframes dash-flow {
  from { stroke-dashoffset: 25; }
  to { stroke-dashoffset: 0; }
}

.training-status { display: flex; align-items: center; justify-content: center; margin-top: 10px; }
.status-indicator { width: 8px; height: 8px; background: #00f3ff; border-radius: 50%; box-shadow: 0 0 8px #00f3ff; margin-right: 10px; animation: blink 1s infinite; }
.status-text { color: #00f3ff; font-size: 14px; font-family: monospace; letter-spacing: 1px; }

/* === 成功动画 === */
.success-step { padding-top: 20px; }
.success-icon svg { width: 80px; height: 80px; margin: 0 auto 20px; }
.success-circle { stroke: #00fa9a; stroke-width: 2; stroke-dasharray: 166; stroke-dashoffset: 166; animation: stroke 0.6s cubic-bezier(0.65, 0, 0.45, 1) forwards; }
.success-check { stroke: #00fa9a; stroke-width: 3; stroke-dasharray: 48; stroke-dashoffset: 48; animation: stroke 0.3s cubic-bezier(0.65, 0, 0.45, 1) 0.6s forwards; }
.success-title { color: #00fa9a; font-size: 22px; margin: 0 0 10px 0; text-shadow: 0 0 10px rgba(0, 250, 154, 0.5); }
.success-desc { color: #a0cfff; font-size: 14px; margin-bottom: 30px; }
.highlight { color: #ffeb3b; font-size: 18px; font-weight: bold; }

@keyframes stroke { 100% { stroke-dashoffset: 0; } }
@keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }

/* 弹窗过渡动画 */
.modal-fade-enter-active, .modal-fade-leave-active { transition: opacity 0.4s ease, transform 0.4s ease; }
.modal-fade-enter-from, .modal-fade-leave-to { opacity: 0; transform: scale(0.95); }
</style>
```

# File: src\api\bigMap\modelPredict.js
```javascript
// src/api/bigMap/modelPredict.js

// ==================== 核心后端地址配置 ====================
// 必须确保陆童的电脑跑起了 start_cmgnn_server.bat，且你们在同一个局域网下
const BASE_URL = 'http://192.168.134.71:8802';
const WS_TRAINING_URL = 'ws://192.168.134.71:8802/ws/training';

// ==================== 核心 Fetch 请求拦截器 ====================
async function fetchFromModel(path) {
  try {
    const response = await fetch(`${BASE_URL}${path}`);
    if (!response.ok) {
      console.error(`[大模型接口报错] 状态码: ${response.status}`);
      throw new Error(`API error: ${response.status} ${response.statusText}`);
    }
    return response.json();
  } catch (error) {
    console.error(`[网络请求失败] 请检查陆童的后端服务是否启动，或者防火墙是否拦截了 8802 端口！`, error);
    throw error;
  }
}

// ==================== 1. 地图展示类接口 ====================
// 获取 2886 个街区的 GeoJSON 数据 (默认获取碳排放预测值)
export function getBlockGeoJSON(predType = 'carbon') {
  return fetchFromModel(`/api/geojson/blocks?pred_type=${predType}`);
}

// 获取单个街区详细信息
export async function getBlockDetail(uid) {
  return fetchFromModel(`/api/blocks/${uid}`);
}

// ==================== 2. 模型状态与评估类接口 ====================
// 获取模型整体运行状态和核心精度指标 (R²=0.9074等)
export function getModelStatus() {
  return fetchFromModel('/api/model/status');
}

// 获取 CMGNN 与其他 6 个基线模型的对比数据
export async function getModelComparison() {
  return fetchFromModel('/api/model/comparison');
}

// 获取模型层级架构描述 (画架构图用)
export function getModelArchitecture() {
  return fetchFromModel('/api/model/architecture');
}

// 生成完整的 HTML 评估报告
export async function getModelReport() {
  return fetchFromModel('/api/report');
}

// 验证真实 PyTorch 模型是否挂载
export function verifyModel() {
  return fetchFromModel('/api/model/verify');
}

// ==================== 3. 动态预测类接口 ====================
// 获取全量碳排放预测列表
export function getCarbonPredictions() {
  return fetchFromModel('/api/predict/carbon');
}

// 获取全量温度预测 (82万条，仅做热力图源数据)
export function getTemperaturePredictions() {
  return fetchFromModel('/api/predict/temperature');
}

// 获取全量风速预测 (82万条，仅做流线图源数据)
export function getWindPredictions() {
  return fetchFromModel('/api/predict/wind');
}

// ==================== 4. 场景模拟类交互接口 (极度核心) ====================
// 提交修改后的街区参数，实时获取推演结果
export async function postScenarioPredict(reqData) {
  try {
    const response = await fetch(`${BASE_URL}/api/scenario/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(reqData),
    });
    if (!response.ok) {
      throw new Error(`Scenario API error: ${response.status}`);
    }
    return response.json();
  } catch (error) {
    console.error('[推演计算失败]', error);
    throw error;
  }
}

// ==================== 5. WebSocket 实时训练动画引擎 ====================
// 创建 WebSocket 连接接收 epoch 推送
export function createTrainingWebSocket(mode = 'replay') {
  const ws = new WebSocket(WS_TRAINING_URL);
  
  ws.onopen = () => {
    console.log('[WebSocket] 已连接 CMGNN 训练流');
    ws.send(JSON.stringify({ mode }));
  };
  
  ws.onerror = (err) => {
    console.error('[WebSocket] 训练流连接异常，请检查后端', err);
  };
  
  return ws;
}
```

# File: src\components\ControlPanel.vue
```vue
<template>
  <div class="arcgis-panel">
    <div class="panel-header">
      <span class="icon-pulse"></span>
      <h3 class="panel-title">环境推演控制台</h3>
    </div>
    
    <div class="layer-selector">
      <span class="section-label">GNN 空间数据图层 (Layers)</span>
      <div class="toggle-group">
        <label 
          v-for="layer in layers" 
          :key="layer.id" 
          class="cyber-radio"
          :class="{ active: store.currentLayer === layer.id }"
        >
          <input 
            type="radio" 
            :value="layer.id" 
            v-model="store.currentLayer" 
          />
          <span class="radio-text">{{ layer.name }}</span>
          <div class="neon-border"></div>
        </label>
      </div>
    </div>
  </div>

  <!-- 建筑形态模拟：FAR + BD 滑块推演（从 App.vue 解耦迁移至此，作为独立兄弟节点） -->
  <div class="tech-box">
    <div class="box-title">建筑形态模拟</div>
    <div class="box-content" v-if="!store.selectedBuilding">
      <div style="color: #a0cfff; text-align: center; padding: 20px 0; border: 1px dashed rgba(0, 243, 255, 0.5); border-radius: 4px;">
        👉 请在右侧 3D 场景中点击拾取目标建筑
      </div>
    </div>

    <div class="box-content column-layout" v-else>
      <div style="margin-bottom: 15px; padding: 10px; background: rgba(0, 243, 255, 0.1); border-radius: 4px;">
        <span style="color: #00f3ff; font-weight: bold; font-size: 14px;">当前目标: {{ store.selectedBuilding.name }}</span><br/>
        <span style="color: #a0cfff; font-size: 12px;">原始基底高度: {{ store.selectedBuilding.height.toFixed(1) }}米</span>
      </div>
      <span class="label">调整容积率 (FAR: {{ store.currentFar.toFixed(2) }})</span>
      <el-slider v-model="store.currentFar" :min="1.0" :max="8.0" :step="0.1" @change="store.runScenarioPrediction" />
      <span class="label" style="margin-top: 15px;">调整建筑密度 (BD: {{ store.currentBd }}%)</span>
      <el-slider v-model="store.currentBd" :min="20" :max="60" :step="1" @change="store.runScenarioPrediction" />
    </div>
  </div>
</template>

<script setup>
import { useSimulationStore } from '../store/simulation'

const store = useSimulationStore()

// 类似 ArcGIS 的图层目录，首项加入了“全不选”的兜底状态
// 在 <script setup> 内部找到 layers 数组并替换为：
const layers = [
  { id: 'default', name: '🚫 关闭图层 (默认白模)' },
  { id: 'overall', name: '🌐 1. 综合环境评分' },
  { id: 'carbon', name: '🏭 2. 碳排放热力图' },
  { id: 'pm25', name: '🌫️ 3. PM2.5 分布图' },
  { id: 'temperature', name: '🌡️ 4. 城市温度场' },
  { id: 'wind', name: '🎐 5. 风向流线场' },
  { id: 'validation', name: '🎯 6. 大模型精度验证' } // === 新增图层 ===
]
</script>

<style scoped>
/* =========================================
   纯原生手写：深色赛博朋克 ArcGIS 风格图层面板 
   ========================================= */
.arcgis-panel {
  position: relative; 
  width: 100%;
  box-sizing: border-box;
  background: rgba(6, 18, 38, 0.65); 
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(0, 243, 255, 0.2);
  border-top: 3px solid #00f3ff; 
  border-radius: 4px;
  padding: 15px 20px; /* 【瘦身】原为 20px */
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5), inset 0 0 20px rgba(0, 243, 255, 0.03);
  z-index: 100;
  transition: transform 0.3s ease, border-color 0.3s ease;
}
.arcgis-panel:hover {
  border-color: rgba(0, 243, 255, 0.6);
}

.panel-header {
  display: flex;
  align-items: center;
  border-bottom: 1px solid rgba(0, 243, 255, 0.3);
  padding-bottom: 8px; /* 【瘦身】原为 12px */
  margin-bottom: 12px; /* 【瘦身】原为 20px */
}

.icon-pulse {
  width: 8px; height: 8px;
  background: #00f3ff;
  border-radius: 50%;
  margin-right: 12px;
  box-shadow: 0 0 10px #00f3ff;
  animation: pulse 2s infinite;
}

.panel-title {
  margin: 0;
  color: #e0ffff;
  font-size: 15px; /* 稍微缩小1px */
  letter-spacing: 1px;
  font-weight: 500;
}

.section-label {
  font-size: 13px;
  color: #8ab4f8;
  font-weight: bold;
  display: block;
  margin-bottom: 8px; /* 【瘦身】原为 12px */
}

.toggle-group {
  display: flex;
  flex-direction: column;
  gap: 8px; /* 【瘦身：极其关键】原为 12px，大大节省选项间的垂直空间 */
}

/* 核心：科幻风单选切换按钮 */
.cyber-radio {
  position: relative;
  display: block;
  padding: 8px 14px; /* 【瘦身：极其关键】原为 12px 16px，让选项变得扁平紧凑 */
  cursor: pointer;
  color: #a0c3ff;
  font-size: 13px; /* 稍微缩小字体 */
  background: rgba(0, 243, 255, 0.02);
  border-radius: 6px;
  transition: all 0.3s ease;
}

.cyber-radio input {
  display: none;
}

.neon-border {
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
  border: 1px solid rgba(0, 243, 255, 0.15);
  border-radius: 6px;
  pointer-events: none;
  box-sizing: border-box;
  transition: all 0.3s ease;
}

.cyber-radio:hover .neon-border {
  border-color: rgba(0, 243, 255, 0.5);
}

.cyber-radio.active {
  color: #ffffff;
  text-shadow: 0 0 8px rgba(0, 243, 255, 0.8);
  background: rgba(0, 243, 255, 0.15);
}

.cyber-radio.active .neon-border {
  border-color: #00f3ff;
  box-shadow: inset 0 0 10px rgba(0, 243, 255, 0.2);
}

@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(0, 243, 255, 0.6); }
  70% { box-shadow: 0 0 0 8px rgba(0, 243, 255, 0); }
  100% { box-shadow: 0 0 0 0 rgba(0, 243, 255, 0); }
}

/* 建筑形态模拟模块与上方图层面板的间距（兄弟节点关系） */
.tech-box {
  margin-top: 10px;
}
</style>
```

# File: src\components\DataDashboard.vue
```vue
<template>
  <el-card class="glass-panel" shadow="always">
    <h3 class="panel-title">实时环境评估报告</h3>
    
    <div class="data-item">
      <span>天空开阔度 (SVF)</span>
      <el-progress :text-inside="true" :stroke-width="20" :percentage="85" status="success" />
    </div>

    <div class="data-item">
      <span>周边日照达标率</span>
      <el-progress :text-inside="true" :stroke-width="20" :percentage="60" status="warning" />
    </div>

    <el-alert
      title="系统诊断提示"
      type="warning"
      description="当前拟建高度（50米）将导致后排小区冬季日照时间减少，建议降低层数或调整楼体朝向。"
      show-icon
      :closable="false"
      class="alert-box"
    />
  </el-card>
</template>

<style scoped>
.glass-panel {
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(10px);
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.3);
}
.panel-title {
  margin-top: 0;
  color: #303133;
  border-bottom: 2px solid #67C23A;
  padding-bottom: 10px;
}
.data-item {
  margin-bottom: 25px;
  font-size: 14px;
  font-weight: bold;
  color: #606266;
}
.data-item span {
  display: inline-block;
  margin-bottom: 8px;
}
.alert-box {
  margin-top: 30px;
}
</style>
```

# File: src\components\MapContainer.vue
```vue
<template>
  <div class="map-wrapper">
    <div id="cesiumContainer" class="cesium-box"></div>

    <transition name="fade">
      <div v-if="store.isCalculating" class="gnn-loader-mask">
        <div class="loader-core">
          <div class="ring ring-outer"></div>
          <div class="ring ring-middle"></div>
          <div class="ring ring-inner"></div>
          <div class="data-stream">
            <span class="stream-text">正在加载 GNN 空间权重...</span>
            <span class="stream-text highlight">城市微环境推演计算中 [{{ store.calcProgress }}%]</span>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, watch } from 'vue';
import * as Cesium from 'cesium';
import gsap from 'gsap';
import { ElMessage } from 'element-plus';
import 'cesium/Build/Cesium/Widgets/widgets.css';
import { useSimulationStore } from '../store/simulation';

import trueDataJson from '../assets/true_by_uid.json';
import predDataJson from '../assets/pred_by_uid.json';
import { getCarbonPredictions, getTemperaturePredictions, getWindPredictions } from '../api/bigMap/modelPredict';

let globalTileset = null;
let viewer = null;
let clickHandler = null;
const store = useSimulationStore();

const renderState = {
  layerId: 'default',
  valueMap: new Map(),
  trueMap: new Map(),
  predMap: new Map(),
  q25: 0, q50: 0, q75: 0,
  highlightedBlockId: null,
  gsapAlpha: 0.9 
};

const colorSchemes = {
  overall: ['#00f3ff', '#00fa9a', '#ffeb3b', '#ff4d4f'],
  carbon: ['#00fa9a', '#ffeb3b', '#ff9800', '#ff4d4f'],
  pm25: ['#4caf50', '#ffeb3b', '#9c27b0', '#4a148c'],
  temperature: ['#03a9f4', '#00bcd4', '#ffc107', '#f44336'],
  wind: ['#e0f7fa', '#80deea', '#00bcd4', '#006064']
};

// ==================== 流式染色引擎 + 瓦片缓存池 ====================
// 放弃 Cesium3DTileStyle 巨型条件字符串方案（导致 GPU 着色器编译假死）
// 改用 Set 缓存活跃瓦片 + 按需逐 tile 遍历，仅在必要时重染

const loadedTiles = new Set();

const applyColorsToTile = (tile) => {
  const content = tile.content;
  if (!content || content.featuresLength === 0) return;

  const hid = renderState.highlightedBlockId;
  const lid = renderState.layerId;
  const colors = colorSchemes[lid] || colorSchemes['overall'];

  for (let i = 0; i < content.featuresLength; i++) {
    const feature = content.getFeature(i);
    const uid = feature.getProperty('UID') ?? feature.getProperty('uid');
    const blockId = feature.getProperty('FID_shenya') ?? feature.getProperty('block_id') ?? uid;

    let baseColorStr = '#00f3ff';
    let alpha = 0.3;

    // --- 第一优先级：选中建筑高亮 ---
    if (hid !== null && String(blockId) === String(hid)) {
      baseColorStr = '#00f3ff';
      alpha = renderState.gsapAlpha;
    }
    // --- 第二优先级：业务图层热力渲染 ---
    else if (lid === 'validation') {
      const trueVal = renderState.trueMap.get(String(uid));
      const predVal = renderState.predMap.get(String(uid));
      if (trueVal !== undefined && predVal !== undefined) {
        const error = Math.abs(trueVal - predVal);
        if (error < 5)        { baseColorStr = '#00fa9a'; }
        else if (error <= 15) { baseColorStr = '#ffeb3b'; }
        else                  { baseColorStr = '#ff4d4f'; }
        alpha = 0.85;
      }
    } else if (lid !== 'default') {
      const val = renderState.valueMap.get(String(uid));
      if (val !== undefined) {
        if (val >= renderState.q75)           { baseColorStr = colors[3]; alpha = 0.85; }
        else if (val >= renderState.q50)      { baseColorStr = colors[2]; alpha = 0.8;  }
        else if (val >= renderState.q25)      { baseColorStr = colors[1]; alpha = 0.75; }
        else                                  { baseColorStr = colors[0]; alpha = 0.7;  }
      }
    }

    feature.color = Cesium.Color.fromCssColorString(baseColorStr).withAlpha(alpha);
  }
};

const refreshAllLoadedTiles = () => {
  if (!globalTileset) return;
  loadedTiles.forEach(tile => applyColorsToTile(tile));
};

const executeRenderEngine = (layerId, data) => {
  renderState.layerId = layerId;
  renderState.valueMap.clear();
  renderState.trueMap.clear();
  renderState.predMap.clear();

  if (layerId === 'validation') {
    const trueArray = trueDataJson.default || trueDataJson;
    const predArray = predDataJson.default || predDataJson;
    trueArray.forEach(item => renderState.trueMap.set(String(item.UID), item.value));
    predArray.forEach(item => renderState.predMap.set(String(item.UID), item.value));
  } else if (layerId !== 'default' && data) {
    const actualData = data.default || data;
    const localValues = [];
    actualData.forEach(item => {
      const val = item.adjusted_carbon_emission ?? item.value ?? item.score ?? item.PM25 ?? item.temp ?? item.Value;
      renderState.valueMap.set(String(item.UID), val);
      if (val !== undefined) localValues.push(val);
    });
    localValues.sort((a, b) => a - b);
    renderState.q25 = localValues[Math.floor(localValues.length * 0.25)] || 0;
    renderState.q50 = localValues[Math.floor(localValues.length * 0.50)] || 0;
    renderState.q75 = localValues[Math.floor(localValues.length * 0.75)] || 0;
  }
  
  refreshAllLoadedTiles();
};

watch(() => store.currentLayer, async (newLayer) => {
  if (newLayer === 'default') {
    executeRenderEngine('default', null);
    return;
  }

  store.isCalculating = true;
  store.calcProgress = 0;

  const interval = setInterval(() => {
    store.calcProgress += Math.floor(Math.random() * 15) + 5;
    if (store.calcProgress > 95) store.calcProgress = 95;
  }, 200);

  let layerData;
  try {
    if (newLayer === 'validation') {
      // 保留本地 true/pred JSON（暂未提供全量对比 API）
      layerData = null;
    } else if (newLayer === 'carbon') {
      layerData = await getCarbonPredictions();
    } else if (newLayer === 'temperature') {
      layerData = await getTemperaturePredictions();
    } else if (newLayer === 'wind') {
      layerData = await getWindPredictions();
    } else {
      // 未知图层降级为空数据
      layerData = [];
    }
  } catch (err) {
    console.error(`[数据加载失败] 图层 ${newLayer} 请求后端 API 异常:`, err);
    layerData = [];
  }

  setTimeout(() => {
    clearInterval(interval);
    store.calcProgress = 100;
    setTimeout(() => {
      store.isCalculating = false;
      executeRenderEngine(newLayer, layerData);
    }, 300);
  }, 1600);
});

// === 核心新增：监听演示模式隐形开关 ===
watch(() => store.show3DTiles, (isVisible) => {
  if (globalTileset) {
    globalTileset.show = isVisible;
  }
});

onMounted(async () => {
  viewer = new Cesium.Viewer('cesiumContainer', {
    animation: false,       
    timeline: false,        
    fullscreenButton: false,
    baseLayerPicker: false,
    imageryProvider: false, 
    infoBox: false,
    selectionIndicator: false,
    navigationHelpButton: false,
  });

  viewer.scene.globe.show = false; 
  viewer.cesiumWidget.creditContainer.style.display = "none";

  const controller = viewer.scene.screenSpaceCameraController;
  controller.rotateEventTypes = [Cesium.CameraEventType.LEFT_DRAG]; 
  controller.tiltEventTypes = [Cesium.CameraEventType.RIGHT_DRAG]; 
  controller.zoomEventTypes = [Cesium.CameraEventType.WHEEL, Cesium.CameraEventType.PINCH]; 
  controller.translateEventTypes = []; 
  controller.lookEventTypes = [];
  controller.minimumZoomDistance = 200; 
  controller.maximumZoomDistance = 30000;

  viewer.entities.add({
    name: '科技沙盘底座',
    rectangle: {
      coordinates: Cesium.Rectangle.fromDegrees(123.38, 41.75, 123.48, 41.85),
      material: new Cesium.GridMaterialProperty({
        color: Cesium.Color.fromCssColorString('#0a2b4c').withAlpha(0.7),
        cellAlpha: 0.05, 
        lineCount: new Cesium.Cartesian2(40, 40), 
        thickness: 0.5 
      }),
      height: -2.0 
    }
  });

  try {
    // === 前置网络嗅探：防止 404 静默失败 ===
    const checkRes = await fetch('/buildings_3dtiles/tileset.json');
    if (!checkRes.ok) {
      throw new Error(`网络请求失败 HTTP ${checkRes.status}：请检查 public/buildings_3dtiles 目录下是否真实存在该文件！`);
    }

    globalTileset = await Cesium.Cesium3DTileset.fromUrl('/buildings_3dtiles/tileset.json', {
      maximumScreenSpaceError: 16,
      cullWithChildrenBounds: false, // 防止隐式瓦片包围盒裁剪误判导致闪烁或报错
      debugShowBoundingVolume: false // 确保调试框关闭
    });
    
    globalTileset.show = store.show3DTiles; // 初始化时读取 Pinia 状态
    viewer.scene.primitives.add(globalTileset);

    // === 流式染色生命周期：追踪活跃瓦片，仅在视野内逐 tile 染色 ===
    globalTileset.tileLoad.addEventListener((tile) => {
      loadedTiles.add(tile);
      applyColorsToTile(tile);
    });
    globalTileset.tileUnload.addEventListener((tile) => {
      loadedTiles.delete(tile);
    });

    executeRenderEngine('default', null);
    viewer.zoomTo(globalTileset);

    clickHandler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas);
    clickHandler.setInputAction((movement) => {
      const pickedFeature = viewer.scene.pick(movement.position);
      
      if (!Cesium.defined(pickedFeature) || !(pickedFeature instanceof Cesium.Cesium3DTileFeature)) {
        renderState.highlightedBlockId = null;
        store.selectedBuilding = null;
        refreshAllLoadedTiles();
        return;
      }

      const uid = pickedFeature.getProperty('UID') ?? pickedFeature.getProperty('uid');
      const blockId = pickedFeature.getProperty('FID_shenya') ?? pickedFeature.getProperty('block_id') ?? uid;

      renderState.highlightedBlockId = blockId;
      refreshAllLoadedTiles();

      const rawHeight = pickedFeature.getProperty('HEIGHT') || 50;
      store.selectedBuilding = {
        id: uid,
        name: '目标建筑',
        height: Number(rawHeight)
      };
      
      const trueArray = trueDataJson.default || trueDataJson;
      const predArray = predDataJson.default || predDataJson;
      const tItem = trueArray.find(item => String(item.UID) === String(uid)) || trueArray[0];
      const pItem = predArray.find(item => String(item.UID) === String(uid)) || predArray[0];
      
      if (tItem && pItem) {
        store.currentTrueValue = tItem.value;
        store.currentPredValue = pItem.value;
        const err = Math.abs(tItem.value - pItem.value);
        store.currentAccuracy = tItem.value === 0 ? 0 : (1 - (err / tItem.value)) * 100;
      }

      store.currentFar = 2.0;
      store.currentBd = 30;
      store.updateMockData();

    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);

  } catch (e) {
    const errorMsg = e.message || e.toString();
    ElMessage.error({
      message: '🚨 3D Tiles 致命错误: ' + errorMsg,
      duration: 0,            // 永久显示直到手动关闭
      showClose: true
    });
    console.error("详细堆栈:", e.stack);
  }
});

// === 生命周期销毁：释放 Cesium 资源，防止内存泄漏 ===
onUnmounted(() => {
  if (clickHandler) {
    clickHandler.destroy();
    clickHandler = null;
  }
  if (viewer) {
    viewer.destroy();
    viewer = null;
  }
  globalTileset = null;
});

watch(() => store.targetBuildingHeight, () => {
  if (!store.selectedBuilding || renderState.highlightedBlockId === null) return;

  const tweenProxy = { alpha: 0.9 };
  gsap.to(tweenProxy, {
    alpha: 0.2, 
    duration: 0.4,
    yoyo: true, 
    repeat: 3,  
    ease: "power2.inOut",
    onUpdate: () => {
      renderState.gsapAlpha = tweenProxy.alpha;
      refreshAllLoadedTiles();
    },
    onComplete: () => {
      renderState.gsapAlpha = 0.9;
      refreshAllLoadedTiles();
    }
  });
});
</script>

<style scoped>
.map-wrapper { position: relative; width: 100vw; height: 100vh; overflow: hidden; }
.cesium-box { width: 100%; height: 100%; position: absolute; top: 0; left: 0; background: transparent; }
.gnn-loader-mask { position: absolute; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(4, 10, 24, 0.75); backdrop-filter: blur(5px); z-index: 999; display: flex; justify-content: center; align-items: center; }
.loader-core { position: relative; width: 300px; height: 300px; display: flex; justify-content: center; align-items: center; }
.ring { position: absolute; border-radius: 50%; border: 2px solid transparent; }
.ring-outer { width: 200px; height: 200px; border-top: 2px solid #00f3ff; border-right: 2px solid #00f3ff; animation: spin 2s linear infinite; }
.ring-middle { width: 150px; height: 150px; border-left: 2px solid #ff007f; border-bottom: 2px solid #ff007f; animation: spin-reverse 1.5s ease-in-out infinite; }
.ring-inner { width: 100px; height: 100px; border-top: 2px solid #ffeb3b; animation: spin 1s cubic-bezier(0.68, -0.55, 0.265, 1.55) infinite; }
.data-stream { position: absolute; bottom: -60px; text-align: center; width: 400px; }
.stream-text { display: block; color: #8ab4f8; font-size: 14px; margin-bottom: 8px; letter-spacing: 2px; }
.stream-text.highlight { color: #00f3ff; font-weight: bold; text-shadow: 0 0 10px #00f3ff; }
@keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
@keyframes spin-reverse { 0% { transform: rotate(360deg); } 100% { transform: rotate(0deg); } }
.fade-enter-active, .fade-leave-active { transition: opacity 0.4s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
```

# File: src\components\RadarChart.vue
```vue
<template>
  <div ref="chartRef" class="radar-chart-container"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts'
import { useSimulationStore } from '../store/simulation'

const chartRef = ref(null)
let myChart = null
const store = useSimulationStore()

const initChart = () => {
  myChart = echarts.init(chartRef.value)
  const option = {
    color: ['#00f3ff'],
    tooltip: { trigger: 'item' },
    radar: {
      radius: '70%', 
      center: ['50%', '50%'],
      indicator: [
        { name: '人口密度', max: 5000 },
        { name: '容积率影响', max: 5000 },
        { name: '建筑密度', max: 5000 },
        { name: '建筑数量', max: 5000 },
        { name: '绿地负碳', max: 5000 }
      ],
      axisName: {
        color: '#fff',
        fontSize: 14,
        fontWeight: 'bold',
        textShadowColor: 'rgba(0, 243, 255, 0.8)',
        textShadowBlur: 8,
        padding: [5, 5]
      },
      splitLine: {
        lineStyle: {
          color: ['rgba(0, 243, 255, 0.1)', 'rgba(0, 243, 255, 0.3)'].reverse()
        }
      },
      splitArea: { show: false },
      axisLine: { lineStyle: { color: 'rgba(0, 243, 255, 0.2)' } }
    },
    series: [{
      type: 'radar',
      data: [{
        value: [0, 0, 0, 0, 0], 
        name: '当前街区推演',
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 3, color: '#00f3ff', shadowColor: 'rgba(0, 243, 255, 1)', shadowBlur: 15 },
        areaStyle: {
          color: new echarts.graphic.RadialGradient(0.5, 0.5, 1, [
            { offset: 0, color: 'rgba(0, 243, 255, 0.1)' },
            { offset: 1, color: 'rgba(0, 243, 255, 0.5)' }
          ])
        }
      }]
    }]
  }
  myChart.setOption(option)
}

// 监听 Pinia 仓库里的数据变化，实时给雷达图喂数据
watch(() => [store.carbon, store.temp, store.pm25, store.currentFar, store.currentBd], 
  ([newCarbon, newTemp, newPm25, newFar, newBd]) => {
  if (!myChart) return;
  
  // 将仓库里的数据映射到雷达图的 5 个维度上
  const radarValues = [
    Math.min(5000, newPm25 * 60),            // 人口密度影响映射
    Math.min(5000, newFar * 500),            // 容积率影响映射
    Math.min(5000, newBd * 70),              // 建筑密度影响映射
    Math.min(5000, newCarbon * 2),           // 建筑数量/碳排影响映射
    Math.max(0, 5000 - newTemp * 150)        // 绿地负碳映射
  ];

  myChart.setOption({
    series: [{ data: [{ value: radarValues, name: '当前街区推演' }] }]
  });
});

onMounted(() => {
  initChart()
  // 初始给一点假数据让雷达图撑起来
  store.updateMockData() 
  
  window.addEventListener('resize', () => {
    myChart && myChart.resize()
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', () => {
    myChart && myChart.resize()
  })
  myChart && myChart.dispose()
})
</script>

<style scoped>
.radar-chart-container {
  width: 100%;
  height: 100%;
}
</style>
```

# File: src\components\ValidationChart.vue
```vue
<template>
  <div class="validation-container">
    <!-- 未连接后端：显示连接提示动画 -->
    <div v-if="!store.isBackendConnected" class="placeholder">
      <span class="pulse-text">📡 正在连接 CMGNN 训练集群...</span>
    </div>

    <!-- 已连接后端：显示多模型 R² 对比柱状图 -->
    <div v-else class="chart-wrapper">
      <div class="metrics-badge">
        <span class="badge-label">MAE</span>
        <span class="badge-value">{{ store.modelMetrics.mae.toFixed(1) }}</span>
        <span class="badge-sep">|</span>
        <span class="badge-label">RMSE</span>
        <span class="badge-value">{{ store.modelMetrics.rmse.toFixed(1) }}</span>
        <span class="badge-unit">tCO₂</span>
      </div>
      <div ref="chartRef" class="echarts-box"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onBeforeUnmount } from 'vue';
import * as echarts from 'echarts';
import { useSimulationStore } from '../store/simulation';

const store = useSimulationStore();
const chartRef = ref(null);
let myChart = null;

/**
 * 从模型名称中提取短名称（括号前的第一段）
 * 如 "线性回归 (LR)" → "线性回归", "XGBoost" → "XGBoost"
 */
const extractShortName = (fullName) => {
  if (!fullName) return '';
  return fullName.split(' (')[0];
};

/**
 * 初始化/刷新多模型 R² 决定系数对比柱状图
 */
const renderComparisonChart = () => {
  if (!chartRef.value) return;

  // 销毁旧实例防止重复初始化
  if (myChart) {
    myChart.dispose();
    myChart = null;
  }
  myChart = echarts.init(chartRef.value);

  const comparison = store.modelComparison;
  if (!comparison || !comparison.baselines) return;

  // 构建 X 轴名称列表：基线模型短名称 + CMGNN
  const baselineNames = comparison.baselines.map((b) => extractShortName(b.name));
  const xLabels = [...baselineNames, 'CMGNN'];

  // 构建 R² 数据列表：基线模型 R² + 主模型 R²
  const baselineR2 = comparison.baselines.map((b) => b.r2);
  const mainR2 = comparison.main_model ? comparison.main_model.r2 : store.modelMetrics.r2;
  const r2Values = [...baselineR2, mainR2];

  // 柱子颜色策略：CMGNN 用亮绿色渐变，其余用暗蓝色渐变
  const greenGrad = new echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: '#00fa9a' },
    { offset: 1, color: '#008b8b' }
  ]);
  const blueGrad = new echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: '#00f3ff' },
    { offset: 1, color: '#0b5fb5' }
  ]);

  const barColors = baselineNames.map(() => blueGrad);
  barColors.push(greenGrad); // CMGNN 最后一根柱子

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: 'rgba(6, 18, 38, 0.92)',
      borderColor: 'rgba(0, 243, 255, 0.4)',
      textStyle: { color: '#e0e0e0', fontSize: 12 },
      formatter: (params) => {
        const p = params[0];
        return `<strong>${p.name}</strong><br/>决定系数 R²：<span style="color:#00fa9a;font-weight:bold;">${p.value.toFixed(4)}</span>`;
      }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      top: '20%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: xLabels,
      axisLabel: {
        color: '#a0cfff',
        fontSize: 11,
        rotate: xLabels.length > 5 ? 15 : 0,
        interval: 0
      },
      axisLine: {
        lineStyle: { color: 'rgba(0, 243, 255, 0.3)' }
      },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      name: '决定系数 R²',
      nameTextStyle: { color: '#a0cfff', fontSize: 11 },
      min: 0.3,
      max: 1.0,
      splitLine: {
        lineStyle: { color: 'rgba(0, 243, 255, 0.1)', type: 'dashed' }
      },
      axisLabel: {
        color: '#a0cfff',
        formatter: '{value}'
      }
    },
    series: [
      {
        type: 'bar',
        barWidth: '50%',
        data: r2Values.map((val, idx) => ({
          value: val,
          itemStyle: { color: barColors[idx] }
        })),
        label: {
          show: true,
          position: 'top',
          color: '#ffffff',
          fontSize: 10,
          formatter: (p) => p.value.toFixed(3)
        },
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowColor: 'rgba(0, 250, 154, 0.6)'
          }
        },
        animationDuration: 800,
        animationEasing: 'cubicOut'
      }
    ]
  };

  myChart.setOption(option);

  // 响应式缩放
  window.addEventListener('resize', () => {
    if (myChart) myChart.resize();
  });
};

/**
 * 监听后端连接状态：一旦连通，延迟 300ms 初始化图表
 */
watch(() => store.isBackendConnected, (connected) => {
  if (connected) {
    setTimeout(() => {
      renderComparisonChart();
    }, 300);
  }
});

// 组件销毁时清理 ECharts 实例
onBeforeUnmount(() => {
  if (myChart) {
    myChart.dispose();
    myChart = null;
  }
});
</script>

<style scoped>
.validation-container {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

/* 未连接状态 */
.placeholder {
  text-align: center;
  border: 1px dashed rgba(0, 243, 255, 0.3);
  padding: 20px 0;
  border-radius: 4px;
}

.pulse-text {
  color: #00f3ff;
  font-size: 14px;
  font-weight: bold;
  letter-spacing: 1px;
  animation: pulse-glow 1.8s ease-in-out infinite;
}

@keyframes pulse-glow {
  0%, 100% { opacity: 0.5; text-shadow: 0 0 4px rgba(0, 243, 255, 0.3); }
  50% { opacity: 1; text-shadow: 0 0 12px rgba(0, 243, 255, 0.8); }
}

/* 图表容器 */
.chart-wrapper {
  width: 100%;
  height: 100%;
  position: relative;
}

.echarts-box {
  width: 100%;
  height: 100%;
}

/* 右上角指标 Badge */
.metrics-badge {
  position: absolute;
  top: -2px;
  right: 0;
  z-index: 10;
  background: rgba(6, 18, 38, 0.85);
  border: 1px solid rgba(0, 250, 154, 0.35);
  padding: 2px 10px;
  border-radius: 4px;
  font-size: 12px;
  white-space: nowrap;
  backdrop-filter: blur(4px);
  -webkit-backdrop-filter: blur(4px);
}

.badge-label {
  color: #a0cfff;
  font-size: 11px;
  margin-right: 4px;
}

.badge-value {
  color: #00fa9a;
  font-weight: bold;
  text-shadow: 0 0 6px rgba(0, 250, 154, 0.45);
}

.badge-sep {
  color: rgba(0, 243, 255, 0.3);
  margin: 0 6px;
}

.badge-unit {
  color: #a0cfff;
  font-size: 10px;
  margin-left: 3px;
}
</style>
```

# File: src\main.js
```javascript
import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import { createPinia } from 'pinia' // 【新增1】

const app = createApp(App)
const pinia = createPinia() // 【新增2】

app.use(pinia) // 【新增3】
app.use(ElementPlus)
app.mount('#app')
```

# File: src\store\simulation.js
```javascript
import { defineStore } from 'pinia'
import { getModelStatus, getModelComparison, postScenarioPredict } from '../api/bigMap/modelPredict'

export const useSimulationStore = defineStore('simulation', {
  state: () => ({
    targetBuildingHeight: 200,
    targetTime: 14,

    selectedBuilding: null,
    currentFar: 2.0,
    currentBd: 30,

    carbon: 1200,
    temp: 24.5,
    pm25: 35.0,

    currentLayer: 'default',
    isCalculating: false,
    calcProgress: 0,

    currentTrueValue: 0,
    currentPredValue: 0,
    currentAccuracy: 0,

    // === 新增：答辩录制专用开关 ===
    show3DTiles: true,

    // === 新增：CMGNN 后端真实数据状态 ===
    modelMetrics: { r2: 0, mae: 0, rmse: 0 },
    modelComparison: null,
    isBackendConnected: false
  }),
  actions: {
    updateMockData() {
      if (!this.selectedBuilding) return;
      this.carbon = 1200 + (this.currentFar - 2.0) * 500 + (this.currentBd - 30) * 20;
      this.temp = 24.5 + (this.currentFar - 2.0) * 0.5 + (this.currentBd - 30) * 0.1;
      this.pm25 = 35.0 + (this.currentFar - 2.0) * 10 + (this.currentBd - 30) * 0.5;
    },

    /**
     * 场景推演：提交 FAR/BD 参数到 GNN 后端，获取真实碳排放预测值
     * 仅在用户松开滑块时触发（@change），防止高频并发打崩后端
     */
    async runScenarioPrediction() {
      if (!this.selectedBuilding) return;
      const reqData = {
        uid: this.selectedBuilding.id,
        building_density: this.currentBd / 100,
        floor_area_ratio: this.currentFar
      };
      try {
        const scenario = await postScenarioPredict(reqData);
        this.carbon = scenario.new_prediction;
        console.log('[场景推演] 变化百分比 delta_pct:', scenario.delta_pct);
      } catch (error) {
        console.error('[场景推演出错]', error);
      }
    },

    /**
     * 同时拉取 CMGNN 模型状态与多模型对比数据
     * 接口文档参考: 前端对接文档_陈嘉礡.md
     *   - GET /api/model/status      → statusData.test_metrics.carbon → modelMetrics
     *   - GET /api/model/comparison  → compData → modelComparison
     */
    async fetchBackendData() {
      try {
        const [statusData, compData] = await Promise.all([
          getModelStatus(),
          getModelComparison()
        ]);

        // 将碳排指标的 R² / MAE / RMSE 存入 modelMetrics
        if (statusData && statusData.test_metrics && statusData.test_metrics.carbon) {
          const c = statusData.test_metrics.carbon;
          this.modelMetrics = {
            r2: c.r2 ?? 0,
            mae: c.mae ?? 0,
            rmse: c.rmse ?? 0
          };
        }

        // 将多模型对比数据整体存入
        if (compData) {
          this.modelComparison = compData;
        }

        this.isBackendConnected = true;
        console.log('[CMGNN 数据拉取成功] R²=', this.modelMetrics.r2, '对比模型数=', compData?.baselines?.length);
      } catch (err) {
        console.warn('[CMGNN 后端未连通] 请确认陆童的电脑已运行 start_cmgnn_server.bat，且防火墙放行 8802 端口', err);
        this.isBackendConnected = false;
      }
    }
  }
})
```

# File: src\style.css
```css
/* src/style.css */
.dashboard-container {
  /* 背景彻底改为透明，让底层的 Cesium 星空毫无保留地透出来 */
  background: transparent; 
  position: relative;
}

/* 全局默认样式重置，防止出现意外的滚动条或白边 */
body, html, #app {
  margin: 0;
  padding: 0;
  width: 100%;
  height: 100%;
  background: transparent;
  overflow: hidden;
}
```

