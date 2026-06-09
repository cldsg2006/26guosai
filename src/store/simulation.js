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
    
    currentTrueValue: 0,    
    currentPredValue: 0,    
    currentAccuracy: 0,

    // === 新增：答辩录制专用开关 ===
    show3DTiles: true 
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