<template>
  <div id="cesiumContainer" class="cesium-box"></div>
</template>

<script setup>
import { onMounted, watch } from 'vue';
import * as Cesium from 'cesium';
import gsap from 'gsap'; 
import 'cesium/Build/Cesium/Widgets/widgets.css'; 
import { useSimulationStore } from '../store/simulation';

// 【核心修复】：干干净净的 import，绝对不能带有任何 + 或 - 符号
import carbonData from '../assets/carbon_data_for_frontend.json';

let globalDataSource = null;
// ... 下面是原有的代码 (getVisualHeight 等)

// 核心非线性缩放函数：混合动力终极版 (保留了你的心血)
const getVisualHeight = (rawHeight) => {
  const realHeight = Number(rawHeight); 
  if (isNaN(realHeight) || realHeight <= 0) return 15; 
  const baseMultiplier = 2.5; 
  const compensationFactor = 15; 
  return (realHeight * baseMultiplier) + (Math.sqrt(realHeight) * compensationFactor);
};

const store = useSimulationStore();

onMounted(async () => {
  const viewer = new Cesium.Viewer('cesiumContainer', {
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

// 2. 【核心修复】调整交互手感：左键平移，右键转向，滚轮缩放
  const controller = viewer.scene.screenSpaceCameraController;
  
  // 1. 左键控制平面位移 (Cesium 底层称平移地图为 rotate)
  controller.rotateEventTypes = [Cesium.CameraEventType.LEFT_DRAG]; 
  
  // 2. 右键控制视角的转向和倾斜 (Cesium 底层称为 tilt)
  controller.tiltEventTypes = [Cesium.CameraEventType.RIGHT_DRAG]; 
  
  // 3. 滚轮控制缩放
  controller.zoomEventTypes = [Cesium.CameraEventType.WHEEL, Cesium.CameraEventType.PINCH]; 
  
  // 4. 【致命错误修复】清空翻译和环视事件，彻底杜绝 height 报错和按键冲突
  controller.translateEventTypes = []; 
  controller.lookEventTypes = [];

  // 限制缩放距离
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
    const dataSource = await Cesium.GeoJsonDataSource.load('/block_final_pure.geojson', {
      clampToGround: true 
    });
    viewer.dataSources.add(dataSource);
    globalDataSource = dataSource;

    // === 【步骤 1：建立哈希表】 ===
    const carbonMap = new Map();
    carbonData.forEach(item => {
      carbonMap.set(String(item.UID), item.adjusted_carbon_emission);
    });

    // === 【步骤 2：摸底统计，生成局部自适应尺子】 ===
    const entities = dataSource.entities.values;
    const localValues = []; 

    for (let i = 0; i < entities.length; i++) {
      const entity = entities[i];
      if (!entity.polygon) continue;

      const valFid = entity.properties.fid ? String(entity.properties.fid.getValue()) : null;
      const valShenya = entity.properties.FID_shenya ? String(entity.properties.FID_shenya.getValue()) : null;

      let carbonValue = carbonMap.get(valShenya) ?? carbonMap.get(valFid);
      if (carbonValue === undefined && valFid !== null) {
        carbonValue = carbonMap.get(String(Number(valFid) - 1));
      }

      if (carbonValue !== undefined) {
        entity._carbonValue = carbonValue;
        localValues.push(carbonValue);
      }
    }

    localValues.sort((a, b) => a - b);
    const getQuantile = (q) => localValues[Math.floor(localValues.length * q)] || 0;
    const q25 = getQuantile(0.25);
    const q50 = getQuantile(0.50);
    const q75 = getQuantile(0.75);

    // === 【步骤 3：正式渲染】 ===
    for (let i = 0; i < entities.length; i++) {
      const entity = entities[i];
      if (!entity.polygon) continue;

      // 赋予高度
      const rawHeight = entity.properties.HEIGHT_mean ? entity.properties.HEIGHT_mean.getValue() : 10;
      entity.polygon.extrudedHeight = getVisualHeight(Number(rawHeight));

      // 颜色逻辑
      const cv = entity._carbonValue;
      if (cv !== undefined) {
        if (cv >= q75) entity.polygon.material = Cesium.Color.fromCssColorString('#ff4d4f').withAlpha(0.85);
        else if (cv >= q50) entity.polygon.material = Cesium.Color.fromCssColorString('#ff9800').withAlpha(0.8);
        else if (cv >= q25) entity.polygon.material = Cesium.Color.fromCssColorString('#ffeb3b').withAlpha(0.75);
        else entity.polygon.material = Cesium.Color.fromCssColorString('#00fa9a').withAlpha(0.7);
      } else {
        entity.polygon.material = Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.3);
      }
      entity.originalMaterial = entity.polygon.material;
    }

    viewer.zoomTo(dataSource);

    // === 修改点2：加入鼠标左键拾取逻辑 ===
    let currentHighlightedEntity = null;
    const handler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas);
    
    handler.setInputAction((movement) => {
      const pickedObject = viewer.scene.pick(movement.position);
      
      // 1. 如果之前有选中的建筑，先恢复它的原本颜色
      if (currentHighlightedEntity && currentHighlightedEntity.polygon) {
        currentHighlightedEntity.polygon.material = currentHighlightedEntity.originalMaterial;
      }

      // 2. 如果这次点到了建筑实体
      if (Cesium.defined(pickedObject) && pickedObject.id && pickedObject.id.polygon) {
        const entity = pickedObject.id;
        currentHighlightedEntity = entity;
        // 把选中的建筑变成刺眼的亮黄色
        entity.polygon.material = Cesium.Color.YELLOW.withAlpha(0.9); 
        
        // 把建筑数据存入 Pinia 仓库，通知左侧和右侧面板
        const h = entity.properties.HEIGHT_mean ? Number(entity.properties.HEIGHT_mean.getValue()) : 10;
        store.selectedBuilding = {
          id: entity.id,
          name: `沈阳重点监控节点 [ID:${Math.floor(Math.random() * 1000)}]`,
          height: h
        };
        
        // 重置滑块，并触发计算
        store.currentFar = 2.0;
        store.currentBd = 30;
        store.updateMockData();
      } else {
        // 3. 点击了空白处，清空选中状态
        currentHighlightedEntity = null;
        store.selectedBuilding = null;
      }
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);

} catch (e) {
    console.error("GeoJSON加载失败", e);
  }
});

// 【新增】：监听高度变化，驱动 GSAP 动画
watch(() => store.targetBuildingHeight, (newHeight) => {
  if (!store.selectedBuilding || !globalDataSource) return;

  const entity = globalDataSource.entities.getById(store.selectedBuilding.id);
  if (entity && entity.polygon) {
    const currentVisualHeight = entity.polygon.extrudedHeight.getValue() || 0;
    const targetVisualHeight = getVisualHeight(newHeight);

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
.cesium-box { 
  width: 100vw; 
  height: 100vh; 
  position: absolute;
  top: 0; left: 0;
  background: transparent; 
}
</style>