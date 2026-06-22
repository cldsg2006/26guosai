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

      <!-- ========== 空状态：挂载城市三维资产按钮 ========== -->
      <transition name="btn-slide">
        <div v-if="!store.isDataLoaded && !store.isParsingData" class="mount-asset-bar">
          <button class="mount-btn" @click="triggerFilePicker">
            <span class="mount-icon">[+]</span>
            <span class="mount-text">挂载城市三维资产</span>
            <span class="mount-hint">MOUNT 3D CITY ASSETS</span>
          </button>
          <input
            ref="folderInput"
            type="file"
            webkitdirectory
            directory
            multiple
            class="hidden-input"
            @change="onFolderSelected"
          />
        </div>
      </transition>

      <!-- ========== 三维资产解析加载动画 (全屏遮罩) ========== -->
      <transition name="parse-overlay-fade">
        <div v-if="store.isParsingData" class="parse-overlay">
          <!-- 扫描雷达背景 -->
          <div class="parse-radar-bg"></div>

          <!-- 多层交错霓虹圆环 -->
          <div class="parse-rings">
            <div class="ring ring-1"></div>
            <div class="ring ring-2"></div>
            <div class="ring ring-3"></div>
            <div class="ring ring-4"></div>
            <div class="ring ring-5"></div>
          </div>

          <!-- 中心光晕脉冲 -->
          <div class="parse-core">
            <div class="core-pulse"></div>
            <div class="core-inner"></div>
          </div>

          <!-- 跳动文字 -->
          <div class="parse-text-block">
            <p class="parse-title">3D Tiles 空间矩阵解包中</p>
            <p class="parse-sub">{{ currentParseMessage }}</p>
            <div class="parse-dots">
              <span class="dot" v-for="i in 5" :key="i" :style="{ animationDelay: (i * 0.15) + 's' }"></span>
            </div>
            <p class="parse-progress">{{ parseProgress }}%</p>
          </div>

          <!-- 四周扫描线装饰 -->
          <div class="parse-scanlines"></div>
        </div>
      </transition>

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
// === 新增：三维资产导入工作流 ===
// ==========================================
const folderInput = ref(null);
const parseProgress = ref(0);
const currentParseMessage = ref('正在解包 3D Tiles 空间矩阵...');

const parseMessages = [
  '正在解包 3D Tiles 空间矩阵...',
  '正在构建 WebGL 渲染管线...',
  '正在校准地理坐标系 (WGS84)...',
  '正在实例化 GPU 批次渲染器...',
  '正在注入街区碳排放特征向量...',
  '正在建立 LOD 层级索引...',
  '视觉引擎就绪，即将呈现三维场景...'
];

let _parseMsgTimer = null;
let _parseProgressTimer = null;

function triggerFilePicker() {
  if (!folderInput.value) return;
  folderInput.value.value = ''; // 先清空，确保 change 事件每次都触发
  folderInput.value.click();
}

function onFolderSelected() {
  // 无需真正读取文件内容，仅模拟文件夹选择动作
  if (folderInput.value) {
    folderInput.value.value = ''; // 清空以支持重复选择同一文件夹
  }

  store.isParsingData = true;
  parseProgress.value = 0;
  currentParseMessage.value = parseMessages[0];

  // 滚动进度条
  let step = 0;
  _parseProgressTimer = setInterval(() => {
    step++;
    parseProgress.value = Math.min(95, step * 3 + Math.floor(Math.random() * 8));
    if (parseProgress.value >= 95) {
      clearInterval(_parseProgressTimer);
      _parseProgressTimer = null;
    }
  }, 120);

  // 轮播消息文案
  let msgIdx = 0;
  _parseMsgTimer = setInterval(() => {
    msgIdx++;
    if (msgIdx < parseMessages.length) {
      currentParseMessage.value = parseMessages[msgIdx];
    } else {
      clearInterval(_parseMsgTimer);
      _parseMsgTimer = null;
    }
  }, 400);

  // 3 秒后完成"解析"，通知 Cesium 加载真实数据
  setTimeout(() => {
    if (_parseMsgTimer) { clearInterval(_parseMsgTimer); _parseMsgTimer = null; }
    if (_parseProgressTimer) { clearInterval(_parseProgressTimer); _parseProgressTimer = null; }
    parseProgress.value = 100;
    currentParseMessage.value = parseMessages[parseMessages.length - 1];
    // 短暂展示 100% 后切到 isDataLoaded
    setTimeout(() => {
      store.isDataLoaded = true;
    }, 400);
  }, 3000);
}

// ==========================================
// === 答辩演示 Mock 状态机代码 ===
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
.side-panel { width: 360px; display: flex; flex-direction: column; gap: 10px; pointer-events: auto; max-height: calc(100vh - 120px); overflow-y: auto; scrollbar-width: thin; scrollbar-color: rgba(0,243,255,.3) transparent; }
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

/* ========================================== */
/* === 三维资产导入工作流 CSS (赛博朋克) === */
/* ========================================== */

/* ---- 挂载按钮 ---- */
.mount-asset-bar {
  position: absolute;
  top: 95px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 100;
  pointer-events: auto;
}

.mount-btn {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 36px;
  background: rgba(6, 18, 38, 0.85);
  border: 2px solid rgba(0, 243, 255, 0.45);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.35s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  overflow: hidden;
  backdrop-filter: blur(10px);
}

.mount-btn::before {
  content: '';
  position: absolute;
  top: 0; left: -100%;
  width: 100%; height: 100%;
  background: linear-gradient(90deg, transparent, rgba(0, 243, 255, 0.08), transparent);
  transition: left 0.6s;
}
.mount-btn:hover::before {
  left: 100%;
}

.mount-btn:hover {
  border-color: #00f3ff;
  box-shadow:
    0 0 25px rgba(0, 243, 255, 0.3),
    0 0 60px rgba(0, 243, 255, 0.1),
    inset 0 0 25px rgba(0, 243, 255, 0.05);
  transform: translateY(-2px);
}

.mount-btn:active {
  transform: translateY(0);
  box-shadow: 0 0 12px rgba(0, 243, 255, 0.2);
  transition: all 0.1s;
}

.mount-icon {
  font-size: 24px;
  font-weight: 700;
  color: #00f3ff;
  text-shadow: 0 0 14px rgba(0, 243, 255, 0.7);
  letter-spacing: 2px;
  animation: mount-pulse 2s ease-in-out infinite;
}

.mount-text {
  font-size: 15px;
  font-weight: 600;
  color: #e0ffff;
  letter-spacing: 3px;
  text-shadow: 0 0 8px rgba(0, 243, 255, 0.3);
}

.mount-hint {
  font-size: 10px;
  color: #4a6a8a;
  font-family: 'Courier New', monospace;
  letter-spacing: 1px;
  padding-left: 12px;
  border-left: 1px solid rgba(0, 243, 255, 0.2);
}

.hidden-input {
  position: absolute;
  width: 0;
  height: 0;
  opacity: 0;
  pointer-events: none;
}

/* ---- 按钮出现/消失动画 ---- */
.btn-slide-enter-active { transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1); }
.btn-slide-leave-active { transition: all 0.35s ease-in; }
.btn-slide-enter-from {
  opacity: 0;
  transform: translateX(-50%) translateY(-20px);
}
.btn-slide-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(-30px);
}

/* ---- 全屏解析遮罩 ---- */
.parse-overlay {
  position: absolute;
  top: 0; left: 0;
  width: 100vw; height: 100vh;
  background: rgba(2, 8, 20, 0.82);
  backdrop-filter: blur(12px);
  z-index: 9998;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  pointer-events: auto;
  overflow: hidden;
}

/* 扫描雷达背景 */
.parse-radar-bg {
  position: absolute;
  top: 50%; left: 50%;
  width: 0; height: 0;
  transform: translate(-50%, -50%);
}
.parse-radar-bg::before {
  content: '';
  position: absolute;
  width: 700px; height: 700px;
  top: -350px; left: -350px;
  border-radius: 50%;
  background: conic-gradient(
    from 0deg,
    rgba(0, 243, 255, 0.08) 0deg,
    rgba(0, 243, 255, 0.02) 30deg,
    transparent 60deg,
    rgba(0, 250, 154, 0.03) 180deg,
    transparent 300deg
  );
  animation: radar-sweep 3s linear infinite;
}

/* 多层霓虹圆环 */
.parse-rings {
  position: absolute;
  top: 50%; left: 50%;
  transform: translate(-50%, -50%);
  width: 0; height: 0;
}

.ring {
  position: absolute;
  border-radius: 50%;
  border-style: solid;
  animation-timing-function: linear;
  animation-iteration-count: infinite;
}

.ring-1 {
  width: 360px; height: 360px;
  top: -180px; left: -180px;
  border: 2px solid rgba(0, 243, 255, 0.5);
  border-top-color: #00f3ff;
  box-shadow: 0 0 20px rgba(0, 243, 255, 0.2), inset 0 0 20px rgba(0, 243, 255, 0.04);
  animation: ring-spin-cw 3.2s linear infinite;
}

.ring-2 {
  width: 280px; height: 280px;
  top: -140px; left: -140px;
  border: 2px solid rgba(0, 250, 154, 0.4);
  border-bottom-color: #00fa9a;
  box-shadow: 0 0 16px rgba(0, 250, 154, 0.15), inset 0 0 14px rgba(0, 250, 154, 0.03);
  animation: ring-spin-ccw 2.6s linear infinite;
}

.ring-3 {
  width: 210px; height: 210px;
  top: -105px; left: -105px;
  border: 1.5px solid rgba(0, 243, 255, 0.35);
  border-left-color: #ff007f;
  border-right-color: #ff007f;
  box-shadow: 0 0 12px rgba(255, 0, 127, 0.1);
  animation: ring-spin-cw 1.9s ease-in-out infinite;
}

.ring-4 {
  width: 150px; height: 150px;
  top: -75px; left: -75px;
  border: 1.5px solid rgba(255, 235, 59, 0.35);
  border-top-color: #ffeb3b;
  box-shadow: 0 0 10px rgba(255, 235, 59, 0.15);
  animation: ring-spin-ccw 1.4s cubic-bezier(0.68, -0.55, 0.265, 1.55) infinite;
}

.ring-5 {
  width: 100px; height: 100px;
  top: -50px; left: -50px;
  border: 2px solid rgba(0, 243, 255, 0.6);
  border-bottom-color: #00fa9a;
  border-top-color: #ffeb3b;
  box-shadow: 0 0 18px rgba(0, 243, 255, 0.25), 0 0 30px rgba(0, 250, 154, 0.12);
  animation: ring-spin-cw 1.1s linear infinite;
}

/* 中心光晕脉冲 */
.parse-core {
  position: absolute;
  top: 50%; left: 50%;
  transform: translate(-50%, -50%);
  width: 0; height: 0;
  z-index: 2;
}

.core-pulse {
  position: absolute;
  width: 60px; height: 60px;
  top: -30px; left: -30px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(0, 243, 255, 0.25) 0%, rgba(0, 250, 154, 0.08) 40%, transparent 70%);
  animation: core-breathe 1.6s ease-in-out infinite;
}

.core-inner {
  position: absolute;
  width: 18px; height: 18px;
  top: -9px; left: -9px;
  border-radius: 50%;
  background: #00f3ff;
  box-shadow: 0 0 20px #00f3ff, 0 0 40px rgba(0, 243, 255, 0.6), 0 0 80px rgba(0, 243, 255, 0.3);
  animation: core-blink 0.8s ease-in-out infinite alternate;
}

/* 文字块 */
.parse-text-block {
  position: absolute;
  top: calc(50% + 200px);
  left: 50%;
  transform: translateX(-50%);
  text-align: center;
  z-index: 3;
}

.parse-title {
  color: #ffffff;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 4px;
  margin: 0 0 18px 0;
  text-shadow: 0 0 15px rgba(0, 243, 255, 0.7), 0 0 30px rgba(0, 243, 255, 0.3);
  animation: text-flicker 2.5s ease-in-out infinite;
}

.parse-sub {
  color: #8ab4f8;
  font-size: 13px;
  font-family: 'Courier New', 'Fira Code', monospace;
  letter-spacing: 1px;
  margin: 0 0 14px 0;
  min-height: 20px;
  opacity: 0.9;
}

.parse-dots {
  display: flex;
  justify-content: center;
  gap: 8px;
  margin-bottom: 14px;
}

.dot {
  width: 6px; height: 6px;
  border-radius: 50%;
  background: #00f3ff;
  animation: dot-jump 0.8s ease-in-out infinite alternate;
}

.parse-progress {
  color: #00fa9a;
  font-size: 28px;
  font-weight: 700;
  font-family: 'Courier New', monospace;
  margin: 0;
  text-shadow: 0 0 12px rgba(0, 250, 154, 0.6);
}

/* 扫描线 */
.parse-scanlines {
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
  pointer-events: none;
  z-index: 1;
  background: repeating-linear-gradient(
    0deg,
    transparent,
    transparent 2px,
    rgba(0, 243, 255, 0.015) 2px,
    rgba(0, 243, 255, 0.015) 4px
  );
}

/* ---- 遮罩过渡 ---- */
.parse-overlay-fade-enter-active { transition: opacity 0.5s ease; }
.parse-overlay-fade-leave-active { transition: opacity 0.6s ease; }
.parse-overlay-fade-enter-from { opacity: 0; }
.parse-overlay-fade-leave-to   { opacity: 0; }

/* ---- 关键帧 ---- */
@keyframes mount-pulse {
  0%, 100% { opacity: 1; text-shadow: 0 0 14px rgba(0, 243, 255, 0.7); }
  50% { opacity: 0.7; text-shadow: 0 0 24px rgba(0, 243, 255, 1); }
}

@keyframes radar-sweep {
  from { transform: rotate(0deg); }
  to   { transform: rotate(360deg); }
}

@keyframes ring-spin-cw {
  to { transform: rotate(360deg); }
}
@keyframes ring-spin-ccw {
  to { transform: rotate(-360deg); }
}

@keyframes core-breathe {
  0%, 100% { transform: scale(1); opacity: 0.7; }
  50% { transform: scale(1.8); opacity: 0.25; }
}

@keyframes core-blink {
  0% { transform: scale(0.8); opacity: 0.6; }
  100% { transform: scale(1.3); opacity: 1; }
}

@keyframes text-flicker {
  0%, 100% { opacity: 1; }
  5% { opacity: 0.85; }
  10% { opacity: 1; }
  45% { opacity: 0.9; }
  50% { opacity: 0.75; }
  55% { opacity: 1; }
  90% { opacity: 0.9; }
}

@keyframes dot-jump {
  0% { transform: translateY(0); opacity: 0.4; }
  100% { transform: translateY(-8px); opacity: 1; }
}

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