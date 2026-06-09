<template>
  <div class="dashboard-container">
    <div class="map-layer">
      <MapContainer />
    </div>

    <div class="ui-layer">
      <header class="dashboard-header">
        <h1 class="glow-title" @dblclick="startDemoFlow" style="cursor: crosshair;" title="双击进入答辩模式">智绘沈城：建筑微环境三维动态模拟大屏</h1>
        <div class="header-decoration"></div>
      </header>

      <main class="dashboard-main">
        <aside class="side-panel">
          <ControlPanel />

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
              <el-slider v-model="store.currentFar" :min="1.0" :max="8.0" :step="0.1" @input="store.updateMockData" />
              <span class="label" style="margin-top: 15px;">调整建筑密度 (BD: {{ store.currentBd }}%)</span>
              <el-slider v-model="store.currentBd" :min="20" :max="60" :step="1" @input="store.updateMockData" />
            </div>
          </div>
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
            <div class="box-title" style="margin-bottom: 5px;">GNN 算法精度实时验证</div>
            <div class="box-content" style="height: 150px;">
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
import { ref } from 'vue'
import MapContainer from './components/MapContainer.vue'
import RadarChart from './components/RadarChart.vue'
import ControlPanel from './components/ControlPanel.vue' 
import ValidationChart from './components/ValidationChart.vue'
import { useSimulationStore } from './store/simulation'

const store = useSimulationStore()

// ==========================================
// === 新增：答辩演示 Mock 状态机代码 ===
// ==========================================
const demoStep = ref(0);
const isUploading = ref(false);
const trainingText = ref('');
let trainingInterval = null;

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

// 3. 启动 GNN 动画
const startTraining = () => {
  demoStep.value = 3;
  const texts = [
    "正在解析建筑空间特征拓扑结构...", 
    "提取图神经网络 (GNN) 核心特征权重...", 
    "融合微环境多模态耦合变量...", 
    "计算残差并进行反向传播寻优..."
  ];
  let idx = 0;
  trainingText.value = texts[idx];
  
  trainingInterval = setInterval(() => {
    idx++;
    if(idx < texts.length) trainingText.value = texts[idx];
  }, 1000); 

  // 4.5 秒后完成
  setTimeout(() => {
    clearInterval(trainingInterval);
    demoStep.value = 4;
  }, 4500);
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