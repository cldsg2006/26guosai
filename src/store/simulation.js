import { defineStore } from 'pinia'

export const useSimulationStore = defineStore('simulation', {
  state: () => ({
    targetBuildingHeight: 200, // 默认建筑高度
    targetTime: 14, // 默认日照时间 (14:00)
    
    // === 原有：3D 联动核心状态 ===
    selectedBuilding: null, // 当前鼠标选中的建筑信息
    currentFar: 2.0,        // 左侧控制区：容积率 FAR
    currentBd: 30,          // 左侧控制区：建筑密度 BD
    
    // 模拟大模型计算返回的微环境数据
    carbon: 1200, 
    temp: 24.5,   
    pm25: 35.0,
    
    // === 新增：图层切换与推演动画控制状态 ===
    currentLayer: 'default', // 当前选中的环境图层
    isCalculating: false,    // 是否正在显示加载演算遮罩
    calcProgress: 0          // 演算进度条 (0~100)
  }),
  actions: {
    // 每次拖动左侧滑块，就调用这个方法更新右侧数据
    updateMockData() {
      if (!this.selectedBuilding) return;
      this.carbon = 1200 + (this.currentFar - 2.0) * 500 + (this.currentBd - 30) * 20;
      this.temp = 24.5 + (this.currentFar - 2.0) * 0.5 + (this.currentBd - 30) * 0.1;
      this.pm25 = 35.0 + (this.currentFar - 2.0) * 10 + (this.currentBd - 30) * 0.5;
    }
  }
})