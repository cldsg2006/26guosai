import { defineStore } from 'pinia'
import { getModelStatus, getModelComparison, postScenarioPredict } from '../api/bigMap/modelPredict'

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
    show3DTiles: true,

    // === 新增：CMGNN 后端真实数据状态 ===
    modelMetrics: { r2: 0, mae: 0, rmse: 0 },
    modelComparison: null,
    isBackendConnected: false
  }),
  actions: {
    updateMockData() {
      if (!this.selectedBuilding) return;
      this.carbon = 1200 + (this.currentFar - 2.0) * 500 + (this.currentBd - 30) * 20;
      this.temp = 24.5 + (this.currentFar - 2.0) * 0.5 + (this.currentBd - 30) * 0.1;
      this.pm25 = 35.0 + (this.currentFar - 2.0) * 10 + (this.currentBd - 30) * 0.5;
    },

    /**
     * 场景推演：提交 FAR/BD 参数到 GNN 后端，获取真实碳排放预测值
     * 仅在用户松开滑块时触发（@change），防止高频并发打崩后端
     */
    async runScenarioPrediction() {
      if (!this.selectedBuilding) return;
      const reqData = {
        uid: this.selectedBuilding.id,
        building_density: this.currentBd / 100,
        floor_area_ratio: this.currentFar
      };
      try {
        const scenario = await postScenarioPredict(reqData);
        this.carbon = scenario.new_prediction;
        console.log('[场景推演] 变化百分比 delta_pct:', scenario.delta_pct);
      } catch (error) {
        console.error('[场景推演出错]', error);
      }
    },

    /**
     * 同时拉取 CMGNN 模型状态与多模型对比数据
     * 接口文档参考: 前端对接文档_陈嘉礡.md
     *   - GET /api/model/status      → statusData.test_metrics.carbon → modelMetrics
     *   - GET /api/model/comparison  → compData → modelComparison
     */
    async fetchBackendData() {
      try {
        const [statusData, compData] = await Promise.all([
          getModelStatus(),
          getModelComparison()
        ]);

        // 将碳排指标的 R² / MAE / RMSE 存入 modelMetrics
        if (statusData && statusData.test_metrics && statusData.test_metrics.carbon) {
          const c = statusData.test_metrics.carbon;
          this.modelMetrics = {
            r2: c.r2 ?? 0,
            mae: c.mae ?? 0,
            rmse: c.rmse ?? 0
          };
        }

        // 将多模型对比数据整体存入
        if (compData) {
          this.modelComparison = compData;
        }

        this.isBackendConnected = true;
        console.log('[CMGNN 数据拉取成功] R²=', this.modelMetrics.r2, '对比模型数=', compData?.baselines?.length);
      } catch (err) {
        console.warn('[CMGNN 后端未连通] 请确认陆童的电脑已运行 start_cmgnn_server.bat，且防火墙放行 8802 端口', err);
        this.isBackendConnected = false;
      }
    }
  }
})