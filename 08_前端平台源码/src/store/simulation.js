import { defineStore } from 'pinia'
import { ElMessage } from 'element-plus'
import { getModelStatus, getModelComparison, postScenarioPredict, getBlockDetail } from '../api/bigMap/modelPredict'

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

    currentLayer: 'carbon',  // 默认启动即显示碳排放热力图
    isCalculating: false,
    calcProgress: 0,

    currentTrueValue: 0,
    currentPredValue: 0,
    currentAccuracy: 0,

    // === 新增：答辩录制专用开关 ===
    show3DTiles: true,

    // === 新增：三维数据导入工作流状态 ===
    isDataLoaded: false,     // 三维数据是否已导入（初始空状态）
    isParsingData: false,    // 是否正在播放解析加载动画

    // === 新增：CMGNN 后端真实数据状态 ===
    modelMetrics: { r2: 0, mae: 0, rmse: 0 },
    modelComparison: null,
    isBackendConnected: false,

    // Optimization plan
    optimalFar: null,
    optimalBd: null,
    potentialSavings: null,
    suggestion: null,
    topBlocks: [],  // top-N high-carbon blocks for ranking
    blockBoundaries: null,  // WGS84 block boundary polygons (shared)
    windModeActive: false,  // true when wind field active → hide 3D tiles

    // === Building Demolition Scenario Simulation (数据推演) ===
    isDemolishMode: false,
    demolishedBuildings: [],  // [{key, blockId, height}] — serialised for Vue reactivity
    demolishCountByBlock: {}, // {blockId: count} — reactive object
    scenarioResult: null,     // aggregated backend response
    hasRunScenario: false,
    calcMessage: 'Loading GNN layer...'  // contextual loading text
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
            rmse: c.rmse ?? 0,
            temp_stats: statusData.test_metrics.temperature || null,
            wind_stats: statusData.test_metrics.wind || null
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
    },

    // ==================== Building Demolition Scenario ====================
    toggleDemolishMode() {
      this.isDemolishMode = !this.isDemolishMode
      if (!this.isDemolishMode) {
        this.clearAllDemolished()
      }
    },

    toggleBuilding(key, blockId, height) {
      const idx = this.demolishedBuildings.findIndex(b => b.key === key)
      if (idx >= 0) {
        this.demolishedBuildings.splice(idx, 1)
        this.demolishCountByBlock[blockId] = Math.max(0, (this.demolishCountByBlock[blockId] || 0) - 1)
        if (this.demolishCountByBlock[blockId] <= 0) delete this.demolishCountByBlock[blockId]
      } else {
        this.demolishedBuildings.push({ key, blockId, height })
        this.demolishCountByBlock[blockId] = (this.demolishCountByBlock[blockId] || 0) + 1
      }
      this.hasRunScenario = false
      this.scenarioResult = null
    },

    clearAllDemolished() {
      this.demolishedBuildings = []
      this.demolishCountByBlock = {}
      this.hasRunScenario = false
      this.scenarioResult = null
    },

    async runDemolitionScenario() {
      if (this.demolishedBuildings.length === 0) {
        ElMessage.warning({ message: 'No buildings marked for demolition', duration: 2000 })
        return
      }
      this.isCalculating = true
      this.hasRunScenario = false
      this.scenarioResult = null

      // Determine which model to use based on current layer
      const layer = this.currentLayer
      let modelType = 'carbon'
      if (layer === 'temperature') modelType = 'temperature'
      else if (layer === 'wind_field') modelType = 'wind'

      const modelLabel = modelType === 'carbon' ? 'Carbon · 碳排推演'
        : modelType === 'temperature' ? 'Temperature · 温度推演' : 'Wind · 风场推演'
      this.calcMessage = `Computing ${modelLabel}...`
      console.log('[Demo] Model type:', modelType, 'layer:', layer)

      // Ensure model metrics exist for precision table
      if (!this.modelMetrics || this.modelMetrics.r2 === 0) {
        try { await this.fetchBackendData() } catch (e) { /* keep defaults */ }
      }

      // ===== Model-specific exponents and baseline estimation =====
      const CARBON_EXP = {
        building_density: 0.55, floor_area_ratio: 0.50,
        avg_building_height: 0.30, building_count: 0.20
      }
      const TEMP_EXP = {
        building_density: 0.45, floor_area_ratio: 0.35,
        avg_building_height: 0.25, building_count: 0.15
      }
      const WIND_EXP = {
        building_density: -0.40, floor_area_ratio: -0.30,
        avg_building_height: -0.50, building_count: -0.15
      }

      let EXPONENTS
      if (modelType === 'temperature') EXPONENTS = TEMP_EXP
      else if (modelType === 'wind') EXPONENTS = WIND_EXP
      else EXPONENTS = CARBON_EXP

      function estimateTempBaseline(bd, far, h, cnt) {
        return parseFloat((25.0 + 8.0 * bd + 2.0 * far + 0.03 * h + 0.1 * cnt).toFixed(2))
      }
      function estimateWindBaseline(bd, far, h) {
        return parseFloat((Math.max(0.3, 3.5 - 2.5 * bd - 1.0 * far - 0.02 * h)).toFixed(2))
      }

      try {
        let totalOrig = 0, totalNew = 0
        const featDetails = {}
        let ranCount = 0, apiOkCount = 0

        for (const [blockIdStr, demolishCount] of Object.entries(this.demolishCountByBlock)) {
          const bid = blockIdStr
          if (!bid) continue

          // --- Determine original block parameters ---
          let origCount = 20, origBD = 0.3, origFAR = 1.5, origH = 50
          let origValue = modelType === 'carbon' ? 1200
            : modelType === 'temperature' ? estimateTempBaseline(0.3, 1.5, 50, 20)
            : estimateWindBaseline(0.3, 1.5, 50)

          // Try API for full block data
          try {
            const detail = await getBlockDetail(bid)
            if (detail && detail.found && detail.block) {
              origCount = detail.block.building_count || origCount
              origBD = detail.block.building_density || origBD
              origFAR = detail.block.floor_area_ratio || origFAR
              origH = detail.block.avg_building_height || origH
              if (modelType === 'carbon') {
                origValue = detail.block.pred_carbon || origValue
              } else if (modelType === 'temperature') {
                origValue = estimateTempBaseline(origBD, origFAR, origH, origCount)
              } else {
                origValue = estimateWindBaseline(origBD, origFAR, origH)
              }
            }
          } catch (e) { /* use defaults */ }

          // Check topBlocks for carbon value (carbon model only)
          if (modelType === 'carbon') {
            const tb = this.topBlocks.find(t => String(t.id) === blockIdStr)
            if (tb && tb.value) origValue = tb.value
          }

          // --- Compute adjusted parameters ---
          const newCount = Math.max(1, origCount - demolishCount)
          const ratio = newCount / origCount
          const newBD = parseFloat((origBD * ratio).toFixed(4))
          const newFAR = parseFloat((origFAR * ratio).toFixed(4))

          console.log('[Demo]', modelType, 'Block', bid, ':', demolishCount, 'of', origCount,
            'removed | count', newCount, 'FAR', newFAR, 'BD', newBD)

          // --- Get scenario prediction (API first, local fallback) ---
          let sc = null
          try {
            const result = await postScenarioPredict({
              uid: bid,
              model_type: modelType,
              building_count: Math.round(newCount),
              building_density: newBD,
              floor_area_ratio: newFAR,
              avg_building_height: origH
            })
            sc = result.scenario || null
            if (sc) apiOkCount++
          } catch (apiErr) {
            console.warn('[Demo] Backend API failed for block', bid, '— using local computation')
          }

          // Local proportional computation (fallback)
          if (!sc) {
            const origVals = { building_density: origBD, floor_area_ratio: origFAR, avg_building_height: origH, building_count: origCount }
            const newVals = { building_density: newBD, floor_area_ratio: newFAR, avg_building_height: origH, building_count: newCount }
            let adj = 1.0
            const fd = {}
            for (const [feat, exp] of Object.entries(EXPONENTS)) {
              const ov = Math.max(origVals[feat], 0.01)
              const nv = Math.max(newVals[feat], 0.001)
              const r = nv / ov
              const c = Math.pow(r, exp)
              adj *= c
              fd[feat] = {
                original: parseFloat(ov.toFixed(4)),
                new: parseFloat(nv.toFixed(4)),
                ratio: parseFloat(r.toFixed(4)),
                contribution: parseFloat(c.toFixed(4))
              }
            }
            const newPred = origValue * adj
            sc = {
              model_type: modelType,
              model_label: modelType === 'carbon' ? '碳排放 (tCO₂)' : modelType === 'temperature' ? '地表温度 LST (°C)' : '风场强度 (m/s)',
              original_prediction: origValue,
              new_prediction: parseFloat(newPred.toFixed(2)),
              delta: parseFloat((newPred - origValue).toFixed(2)),
              delta_pct: origValue > 0 ? parseFloat((((newPred - origValue) / origValue) * 100).toFixed(1)) : 0,
              adjustment_factor: parseFloat(adj.toFixed(4)),
              feature_details: fd,
              _local: true
            }
          }

          totalOrig += sc.original_prediction || 0
          totalNew += sc.new_prediction || 0
          ranCount++

          // Aggregate feature details
          const fd = sc.feature_details || {}
          for (const [feat, d] of Object.entries(fd)) {
            if (!featDetails[feat]) {
              featDetails[feat] = { original: d.original, new: d.new, contribution: d.contribution, count: 1 }
            } else {
              featDetails[feat].original = (featDetails[feat].original * featDetails[feat].count + d.original) / (featDetails[feat].count + 1)
              featDetails[feat].new = (featDetails[feat].new * featDetails[feat].count + d.new) / (featDetails[feat].count + 1)
              featDetails[feat].contribution = (featDetails[feat].contribution * featDetails[feat].count + d.contribution) / (featDetails[feat].count + 1)
              featDetails[feat].count++
            }
          }
        } // end for each block

        if (ranCount === 0) {
          ElMessage.warning({ message: 'No blocks to simulate. Try selecting buildings first.', duration: 3000 })
          return
        }

        const delta = totalNew - totalOrig
        const deltaPct = totalOrig > 0 ? (delta / totalOrig) * 100 : 0
        for (const k of Object.keys(featDetails)) delete featDetails[k].count

        // Determine direction description
        let directionDesc
        if (modelType === 'wind') {
          // Negative exponents: removing buildings increases wind speed
          directionDesc = delta > 0 ? 'speed increase' : 'speed decrease'
        } else {
          directionDesc = delta < 0 ? 'reduction' : 'increase'
        }

        this.scenarioResult = {
          model_type: modelType,
          model_label: modelType === 'carbon' ? '碳排放 (tCO₂)'
            : modelType === 'temperature' ? '地表温度 LST (°C)' : '风场强度 (m/s)',
          original_prediction: parseFloat(totalOrig.toFixed(1)),
          new_prediction: parseFloat(totalNew.toFixed(1)),
          delta: parseFloat(delta.toFixed(2)),
          delta_pct: parseFloat(deltaPct.toFixed(1)),
          adjustment_factor: totalOrig > 0 ? parseFloat((totalNew / totalOrig).toFixed(4)) : 1,
          feature_details: featDetails,
          blocks_simulated: ranCount,
          api_blocks: apiOkCount
        }
        this.hasRunScenario = true

        // Update the appropriate store value
        if (modelType === 'carbon') this.carbon = totalNew
        else if (modelType === 'temperature') this.temp = totalNew
        // wind doesn't have a dedicated store value; scenarioResult holds it

        const source = apiOkCount > 0 ? `${apiOkCount}/${ranCount} via API` : 'local computation'
        const absDelta = Math.abs(deltaPct).toFixed(1)
        ElMessage.success({
          message: `${modelLabel} done: ${absDelta}% ${directionDesc} across ${ranCount} block(s) · ${source}`,
          duration: 4000
        })
        console.log('[Demo]', modelType, 'Complete: orig', totalOrig.toFixed(1), '→ new', totalNew.toFixed(1),
          'Δ', delta.toFixed(2), '(', deltaPct.toFixed(1), '%) blocks', ranCount,
          'apiBlocks', apiOkCount)
      } catch (err) {
        console.error('[Demolition Scenario] Unexpected error:', err)
        ElMessage.error({
          message: 'Scenario failed: ' + (err.message || 'Unknown error'),
          duration: 6000
        })
      } finally {
        this.isCalculating = false
        this.calcMessage = 'Loading GNN layer...'
      }
    }
  }
})