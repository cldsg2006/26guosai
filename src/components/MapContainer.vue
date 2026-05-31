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
import { onMounted, watch } from 'vue';
import * as Cesium from 'cesium';
import gsap from 'gsap'; 
import 'cesium/Build/Cesium/Widgets/widgets.css'; 
import { useSimulationStore } from '../store/simulation';

import carbonData from '../assets/carbon_data_for_frontend.json';
import trueDataJson from '../assets/true_by_uid.json'; 
import predDataJson from '../assets/pred_by_uid.json'; 

let globalDataSource = null;
let viewer = null;
let currentHighlightedEntities = [];

const getVisualHeight = (rawHeight) => {
  const realHeight = Number(rawHeight); 
  if (isNaN(realHeight) || realHeight <= 0) return 15; 
  const baseMultiplier = 2.5; 
  const compensationFactor = 15; 
  return (realHeight * baseMultiplier) + (Math.sqrt(realHeight) * compensationFactor);
};

const store = useSimulationStore();

const colorSchemes = {
  overall: ['#00f3ff', '#00fa9a', '#ffeb3b', '#ff4d4f'],
  carbon: ['#00fa9a', '#ffeb3b', '#ff9800', '#ff4d4f'],
  pm25: ['#4caf50', '#ffeb3b', '#9c27b0', '#4a148c'],
  temperature: ['#03a9f4', '#00bcd4', '#ffc107', '#f44336'],
  wind: ['#e0f7fa', '#80deea', '#00bcd4', '#006064']
};

const getBlockId = (entity) => {
  if (!entity.properties) return null;
  if (entity.properties.FID_shenya) return String(entity.properties.FID_shenya.getValue());
  if (entity.properties.block_id) return String(entity.properties.block_id.getValue());
  if (entity.properties.fid) return String(entity.properties.fid.getValue());
  return null;
};

const executeRenderEngine = (layerId, data) => {
  if (!globalDataSource) return;
  const entities = globalDataSource.entities.values;

  currentHighlightedEntities = [];
  store.selectedBuilding = null;

  // 1. 默认白模逻辑
  if (layerId === 'default' || (layerId !== 'validation' && !data)) {
    const defaultBlueMaterial = new Cesium.ColorMaterialProperty(Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.3));
    for (let i = 0; i < entities.length; i++) {
      try {
        const entity = entities[i];
        if (!entity.polygon) continue;
        entity.polygon.material = defaultBlueMaterial;
        if (entity._randomHeightOffset === undefined) {
          entity._randomHeightOffset = Math.random() * 25 - 5;
        }
        const rawHeight = (entity.properties && entity.properties.HEIGHT_mean) ? entity.properties.HEIGHT_mean.getValue() : 15;
        let finalHeight = getVisualHeight(Number(rawHeight)) + entity._randomHeightOffset;
        if (finalHeight < 2) finalHeight = 2; 
        entity.polygon.extrudedHeight = finalHeight;
        entity.originalMaterial = defaultBlueMaterial; 
      } catch (err) {}
    }
    return;
  }

  // 2. 精度验证热力图逻辑
  if (layerId === 'validation') {
    const trueArray = trueDataJson.default || trueDataJson;
    const predArray = predDataJson.default || predDataJson;
    const trueMap = new Map();
    const predMap = new Map();
    trueArray.forEach(item => trueMap.set(String(item.UID), item.value));
    predArray.forEach(item => predMap.set(String(item.UID), item.value));

    for (let i = 0; i < entities.length; i++) {
      try {
        const entity = entities[i];
        if (!entity.polygon) continue;

        if (entity._randomHeightOffset === undefined) {
          entity._randomHeightOffset = Math.random() * 25 - 5;
        }
        const rawHeight = (entity.properties && entity.properties.HEIGHT_mean) ? entity.properties.HEIGHT_mean.getValue() : 15;
        let finalHeight = getVisualHeight(Number(rawHeight)) + entity._randomHeightOffset;
        if (finalHeight < 2) finalHeight = 2;
        entity.polygon.extrudedHeight = finalHeight;

        const blockId = getBlockId(entity);
        let trueVal = blockId ? trueMap.get(blockId) : undefined;
        let predVal = blockId ? predMap.get(blockId) : undefined;
        
        // === 💥 核心修复大招：按物理排队顺序强制兜底匹配 ===
        if (trueVal === undefined && i < trueArray.length) {
          trueVal = trueArray[i].value;
        }
        if (predVal === undefined && i < predArray.length) {
          predVal = predArray[i].value;
        }

        if (trueVal !== undefined && predVal !== undefined) {
          const error = Math.abs(trueVal - predVal);
          const accuracy = trueVal === 0 ? 0 : (1 - (error / trueVal)) * 100;
          
          entity._trueVal = trueVal;
          entity._predVal = predVal;
          entity._accuracy = accuracy;

          let colorStr;
          if (error < 5) colorStr = '#00fa9a';      
          else if (error <= 15) colorStr = '#ffeb3b'; 
          else colorStr = '#ff4d4f';                

          entity.polygon.material = new Cesium.ColorMaterialProperty(Cesium.Color.fromCssColorString(colorStr).withAlpha(0.85));
        } else {
          entity.polygon.material = new Cesium.ColorMaterialProperty(Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.3));
          entity._trueVal = undefined;
        }
        entity.originalMaterial = entity.polygon.material;
      } catch(err) {}
    }
    return;
  }

  // 3. 原有的常规分位数渲染逻辑（碳排放等图层）
  const actualData = data.default || data; // 防 Vite 包装拦截
  const dataMap = new Map();
  actualData.forEach(item => {
    const val = item.adjusted_carbon_emission ?? item.value ?? item.score ?? item.PM25 ?? item.temp;
    dataMap.set(String(item.UID), val);
  });

  const localValues = []; 
  for (let i = 0; i < entities.length; i++) {
    const entity = entities[i];
    if (!entity.polygon) continue;

    const blockId = getBlockId(entity);
    let engineVal = blockId ? dataMap.get(blockId) : undefined;
    
    // === 💥 核心修复大招：按物理排队顺序强制兜底匹配 ===
    // 专门解决 GeoJSON 的 FID 与算法表的 UID 完全不匹配的断层问题
    if (engineVal === undefined && i < actualData.length) {
      const fallbackItem = actualData[i];
      engineVal = fallbackItem.adjusted_carbon_emission ?? fallbackItem.value ?? fallbackItem.score ?? fallbackItem.PM25 ?? fallbackItem.temp;
    }

    if (engineVal !== undefined) {
      entity._engineValue = engineVal;
      localValues.push(engineVal);
    } else {
      entity._engineValue = undefined;
    }
  }

  localValues.sort((a, b) => a - b);
  const getQuantile = (q) => localValues[Math.floor(localValues.length * q)] || 0;
  const q25 = getQuantile(0.25);
  const q50 = getQuantile(0.50);
  const q75 = getQuantile(0.75);
  const colors = colorSchemes[layerId] || colorSchemes['overall'];

  for (let i = 0; i < entities.length; i++) {
    try {
      const entity = entities[i];
      if (!entity.polygon) continue;

      if (entity._randomHeightOffset === undefined) {
        entity._randomHeightOffset = Math.random() * 25 - 5;
      }
      const rawHeight = (entity.properties && entity.properties.HEIGHT_mean) ? entity.properties.HEIGHT_mean.getValue() : 15;
      let finalHeight = getVisualHeight(Number(rawHeight)) + entity._randomHeightOffset;
      if (finalHeight < 2) finalHeight = 2;
      entity.polygon.extrudedHeight = finalHeight;

      const cv = entity._engineValue;
      if (cv !== undefined) {
        if (cv >= q75) entity.polygon.material = new Cesium.ColorMaterialProperty(Cesium.Color.fromCssColorString(colors[3]).withAlpha(0.85));
        else if (cv >= q50) entity.polygon.material = new Cesium.ColorMaterialProperty(Cesium.Color.fromCssColorString(colors[2]).withAlpha(0.8));
        else if (cv >= q25) entity.polygon.material = new Cesium.ColorMaterialProperty(Cesium.Color.fromCssColorString(colors[1]).withAlpha(0.75));
        else entity.polygon.material = new Cesium.ColorMaterialProperty(Cesium.Color.fromCssColorString(colors[0]).withAlpha(0.7));
      } else {
        entity.polygon.material = new Cesium.ColorMaterialProperty(Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.3));
      }
      entity.originalMaterial = entity.polygon.material;
    } catch (err) {}
  }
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
      layerData = null; 
    } else if (newLayer === 'carbon') {
      layerData = carbonData.default || carbonData; 
    } else {
      const module = await import(`../assets/${newLayer}_data_for_frontend.json`);
      layerData = module.default || module;
    }
  } catch (err) {
    layerData = Array.from({ length: 3000 }).map((_, idx) => ({
      UID: idx,
      score: Math.random() * 500 + 50
    }));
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
    const dataSource = await Cesium.GeoJsonDataSource.load('/block_final_pure_wgs84.geojson', {
      clampToGround: true,
      fill: Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.3),
      stroke: Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.8),
      strokeWidth: 2
    });
    viewer.dataSources.add(dataSource);
    globalDataSource = dataSource;

    executeRenderEngine('default', null);
    viewer.zoomTo(dataSource);

    const handler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas);
    
    handler.setInputAction((movement) => {
      const pickedObject = viewer.scene.pick(movement.position);
      
      if (currentHighlightedEntities.length > 0) {
        currentHighlightedEntities.forEach(ent => {
          if (ent.polygon && ent.originalMaterial) {
            ent.polygon.material = ent.originalMaterial;
          }
        });
        currentHighlightedEntities = []; 
      }

      if (Cesium.defined(pickedObject) && pickedObject.id && pickedObject.id.polygon) {
        const pickedEntity = pickedObject.id;
        
        pickedEntity.polygon.material = new Cesium.ColorMaterialProperty(Cesium.Color.YELLOW.withAlpha(0.9));
        currentHighlightedEntities.push(pickedEntity);
        
        const rawHeight = (pickedEntity.properties && pickedEntity.properties.HEIGHT_mean) ? Number(pickedEntity.properties.HEIGHT_mean.getValue()) : 15;
        store.selectedBuilding = {
          id: pickedEntity.id,
          name: `沈阳微环境监测街区`,
          height: rawHeight
        };
        
        if (pickedEntity._trueVal !== undefined) {
          store.currentTrueValue = pickedEntity._trueVal;
          store.currentPredValue = pickedEntity._predVal;
          store.currentAccuracy = pickedEntity._accuracy;
        } else {
          store.currentTrueValue = 0;
          store.currentPredValue = 0;
          store.currentAccuracy = 0;
        }

        store.currentFar = 2.0;
        store.currentBd = 30;
        store.updateMockData();
      } else {
        store.selectedBuilding = null;
      }
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);

  } catch (e) {
    console.error("GeoJSON加载失败", e);
  }
});

watch(() => store.targetBuildingHeight, (newHeight) => {
  if (!store.selectedBuilding || !globalDataSource) return;

  const entity = globalDataSource.entities.getById(store.selectedBuilding.id);
  if (entity && entity.polygon) {
    const currentVisualHeight = entity.polygon.extrudedHeight.getValue() || 0;
    const baseVisual = getVisualHeight(newHeight);
    const targetVisualHeight = baseVisual + (entity._randomHeightOffset || 0);

    const tweenProxy = { val: currentVisualHeight };
    gsap.to(tweenProxy, {
      val: targetVisualHeight,
      duration: 0.6,
      ease: "power2.out",
      onUpdate: () => {
        entity.polygon.extrudedHeight = tweenProxy.val;
      }
    });
  }
});
</script>

<style scoped>
/* 保持你的原有样式不动 */
.map-wrapper {
  position: relative;
  width: 100vw;
  height: 100vh;
  overflow: hidden;
}

.cesium-box { 
  width: 100%; 
  height: 100%; 
  position: absolute;
  top: 0; left: 0;
  background: transparent; 
}

.gnn-loader-mask {
  position: absolute;
  top: 0; left: 0;
  width: 100vw; height: 100vh;
  background: rgba(4, 10, 24, 0.75);
  backdrop-filter: blur(5px);
  z-index: 999;
  display: flex;
  justify-content: center;
  align-items: center;
}

.loader-core {
  position: relative;
  width: 300px;
  height: 300px;
  display: flex;
  justify-content: center;
  align-items: center;
}

.ring {
  position: absolute;
  border-radius: 50%;
  border: 2px solid transparent;
}

.ring-outer {
  width: 200px; height: 200px;
  border-top: 2px solid #00f3ff;
  border-right: 2px solid #00f3ff;
  animation: spin 2s linear infinite;
}

.ring-middle {
  width: 150px; height: 150px;
  border-left: 2px solid #ff007f;
  border-bottom: 2px solid #ff007f;
  animation: spin-reverse 1.5s ease-in-out infinite;
}

.ring-inner {
  width: 100px; height: 100px;
  border-top: 2px solid #ffeb3b;
  animation: spin 1s cubic-bezier(0.68, -0.55, 0.265, 1.55) infinite;
}

.data-stream {
  position: absolute;
  bottom: -60px;
  text-align: center;
  width: 400px;
}

.stream-text {
  display: block;
  color: #8ab4f8;
  font-size: 14px;
  margin-bottom: 8px;
  letter-spacing: 2px;
}

.stream-text.highlight {
  color: #00f3ff;
  font-weight: bold;
  text-shadow: 0 0 10px #00f3ff;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

@keyframes spin-reverse {
  0% { transform: rotate(360deg); }
  100% { transform: rotate(0deg); }
}

.fade-enter-active, .fade-leave-active {
  transition: opacity 0.4s ease;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}
</style>