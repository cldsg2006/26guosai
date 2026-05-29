<template>
  <div class="dashboard-container">
    <div class="map-layer">
      <MapContainer />
    </div>

    <div class="ui-layer">
      <header class="dashboard-header">
        <h1 class="glow-title">智绘沈城：建筑微环境三维动态模拟大屏</h1>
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
            <div class="box-content">
              <RadarChart />
            </div>
          </div>
          
          <div class="tech-box">
             <div class="box-title">环境影响测算结果</div>
             <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-top: 10px;">
                <div style="background: rgba(6, 18, 38, 0.8); border: 1px solid rgba(255, 152, 0, 0.3); padding: 15px 10px; border-radius: 4px; text-align: center;">
                  <div style="color: #a0cfff; font-size: 13px; margin-bottom: 8px;">溢出碳排放预估</div>
                  <div style="color: #ff9800; font-size: 24px; font-weight: bold; text-shadow: 0 0 10px rgba(255,152,0,0.5);">{{ store.carbon.toFixed(0) }} <span style="font-size: 12px; font-weight: normal;">tCO2</span></div>
                </div>
                <div style="background: rgba(6, 18, 38, 0.8); border: 1px solid rgba(255, 77, 79, 0.3); padding: 15px 10px; border-radius: 4px; text-align: center;">
                  <div style="color: #a0cfff; font-size: 13px; margin-bottom: 8px;">局地地表温度(LST)</div>
                  <div style="color: #ff4d4f; font-size: 24px; font-weight: bold; text-shadow: 0 0 10px rgba(255,77,79,0.5);">{{ store.temp.toFixed(1) }} <span style="font-size: 12px; font-weight: normal;">℃</span></div>
                </div>
                <div style="grid-column: span 2; background: rgba(6, 18, 38, 0.8); border: 1px solid rgba(0, 243, 255, 0.3); padding: 15px 10px; border-radius: 4px; text-align: center;">
                  <div style="color: #a0cfff; font-size: 13px; margin-bottom: 8px;">PM2.5 扩散浓度预警</div>
                  <div style="color: #00f3ff; font-size: 24px; font-weight: bold; text-shadow: 0 0 10px rgba(0,243,255,0.5);">{{ store.pm25.toFixed(1) }} <span style="font-size: 12px; font-weight: normal;">μg/m³</span></div>
                </div>
             </div>
          </div>
        </aside>
      </main>
    </div>
  </div>
</template>

<script setup>
// === 修复缺失：正式引入 ControlPanel 图层面板 ===
import MapContainer from './components/MapContainer.vue'
import RadarChart from './components/RadarChart.vue'
import ControlPanel from './components/ControlPanel.vue' 
import { useSimulationStore } from './store/simulation'

const store = useSimulationStore()
</script>

<style>
/* 这里完美保留了你所有的全局样式，仅缩小了布局间距 */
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
  height: 75px; /* 【瘦身】原为 85px，给下方留出更多空间 */
  text-align: center;
  background: linear-gradient(to bottom, rgba(2, 11, 26, 0.9) 0%, rgba(2, 11, 26, 0) 100%);
  pointer-events: auto; 
}

.glow-title {
  color: #ffffff;
  font-size: 30px; /* 稍微缩小标题 */
  font-weight: 600;
  letter-spacing: 6px; 
  text-shadow: 0 0 10px var(--theme-cyan), 0 0 20px var(--theme-blue);
  margin: 0;
  padding-top: 15px;
}

/* 【瘦身】减小了 padding（顶部留白从 25px 压缩到 15px） */
.dashboard-main { flex: 1; display: flex; justify-content: space-between; padding: 15px 30px; pointer-events: none; }

/* 【瘦身】组件之间的间距 gap 从 25px 压缩到 15px */
.side-panel { width: 360px; display: flex; flex-direction: column; gap: 15px; pointer-events: auto; }

.tech-box {
  background: var(--bg-glass);
  backdrop-filter: blur(12px); 
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(0, 243, 255, 0.2);
  border-top: 3px solid var(--theme-cyan); 
  padding: 15px; /* 【瘦身】内边距从 20px 压缩到 15px */
  border-radius: 4px; 
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5), inset 0 0 20px rgba(0, 243, 255, 0.03);
  transition: transform 0.3s ease, border-color 0.3s ease;
}

.tech-box:hover { border-color: rgba(0, 243, 255, 0.6); }

.box-title {
  color: #ffffff;
  font-size: 15px;
  font-weight: bold;
  letter-spacing: 2px;
  border-left: 4px solid var(--theme-cyan);
  padding-left: 10px;
  margin-bottom: 12px; /* 【瘦身】原为 20px */
  text-shadow: 0 0 8px rgba(0, 243, 255, 0.4);
}

.label { color: #a0cfff; font-size: 13px; margin-bottom: 6px; display: inline-block; }

:deep(.el-slider__bar) { background-color: var(--theme-cyan) !important; }
:deep(.el-slider__button) { border: 2px solid var(--theme-cyan) !important; box-shadow: 0 0 10px var(--theme-cyan); }
</style>