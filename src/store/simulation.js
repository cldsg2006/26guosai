import { defineStore } from 'pinia'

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
    
    // === 新增：大模型精度验证专用状态 ===
    currentTrueValue: 0,    // 真实碳排放值
    currentPredValue: 0,    // 模型预测值
    currentAccuracy: 0      // 模型准确率 (%)
  }),
  actions: {
    updateMockData() {
      if (!this.selectedBuilding) return;
      this.carbon = 1200 + (this.currentFar - 2.0) * 500 + (this.currentBd - 30) * 20;
      this.temp = 24.5 + (this.currentFar - 2.0) * 0.5 + (this.currentBd - 30) * 0.1;
      this.pm25 = 35.0 + (this.currentFar - 2.0) * 10 + (this.currentBd - 30) * 0.5;
    }
  }
})