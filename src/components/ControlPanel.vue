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