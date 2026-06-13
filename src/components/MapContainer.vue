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

// ==================== GPU 声明式渲染引擎 ====================
// 将 UID 按色块分桶，拼接为 Cesium3DTileStyle 条件表达式
// 彻底消除 CPU 主线程逐特征 for 循环，将上色工作下放至 GPU 着色器管线

const buildUidCondition = (uidList) => {
  return uidList.map(uid => `\${UID} === '${uid}'`).join(' || ');
};

const buildStyle = () => {
  const conditions = [];
  const lid = renderState.layerId;

  // --- 第一优先级：选中建筑高亮 ---
  if (renderState.highlightedBlockId !== null) {
    const hid = renderState.highlightedBlockId;
    conditions.push([
      `\${UID} === '${hid}' || \${FID_shenya} === '${hid}'`,
      `color('#00f3ff', ${renderState.gsapAlpha})`
    ]);
  }

  // --- 第二优先级：业务图层热力渲染（按色块分桶） ---
  if (lid === 'validation') {
    const low = [], mid = [], high = [];
    for (const [uid, trueVal] of renderState.trueMap) {
      const predVal = renderState.predMap.get(uid);
      if (predVal === undefined) continue;
      const error = Math.abs(trueVal - predVal);
      if (error < 5) low.push(uid);
      else if (error <= 15) mid.push(uid);
      else high.push(uid);
    }
    if (low.length)  conditions.push([buildUidCondition(low),  "color('#00fa9a', 0.85)"]);
    if (mid.length)  conditions.push([buildUidCondition(mid),  "color('#ffeb3b', 0.85)"]);
    if (high.length) conditions.push([buildUidCondition(high), "color('#ff4d4f', 0.85)"]);
  } else if (lid !== 'default' && renderState.valueMap.size > 0) {
    const colors = colorSchemes[lid] || colorSchemes['overall'];
    const buckets = [[], [], [], []];       // [ <q25, q25-q50, q50-q75, >=q75 ]
    for (const [uid, val] of renderState.valueMap) {
      if (val >= renderState.q75)      buckets[3].push(uid);
      else if (val >= renderState.q50) buckets[2].push(uid);
      else if (val >= renderState.q25) buckets[1].push(uid);
      else                             buckets[0].push(uid);
    }
    const alphas = [0.7, 0.75, 0.8, 0.85];
    for (let i = 0; i < 4; i++) {
      if (buckets[i].length) {
        conditions.push([buildUidCondition(buckets[i]), `color('${colors[i]}', ${alphas[i]})`]);
      }
    }
  }

  // --- 兜底：默认暗青色白模 ---
  conditions.push("color('#00f3ff', 0.3)");

  return new Cesium.Cesium3DTileStyle({ color: { conditions } });
};

const applyStyle = () => {
  if (!globalTileset) return;
  globalTileset.style = buildStyle();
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
  
  applyStyle();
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

    // GPU 声明式：由 Cesium3DTileStyle 在 GPU 管线中自动处理所有 tile 着色
    // 无需 tileLoad 事件，Cesium 内部会在 tile 加载后自动应用 globalTileset.style

    executeRenderEngine('default', null);
    viewer.zoomTo(globalTileset);

    clickHandler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas);
    clickHandler.setInputAction((movement) => {
      const pickedFeature = viewer.scene.pick(movement.position);
      
      if (!Cesium.defined(pickedFeature) || !(pickedFeature instanceof Cesium.Cesium3DTileFeature)) {
        renderState.highlightedBlockId = null;
        store.selectedBuilding = null;
        applyStyle();
        return;
      }

      const uid = pickedFeature.getProperty('UID') ?? pickedFeature.getProperty('uid');
      const blockId = pickedFeature.getProperty('FID_shenya') ?? pickedFeature.getProperty('block_id') ?? uid;

      renderState.highlightedBlockId = blockId;
      applyStyle();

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
      applyStyle();
    },
    onComplete: () => {
      renderState.gsapAlpha = 0.9;
      applyStyle();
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