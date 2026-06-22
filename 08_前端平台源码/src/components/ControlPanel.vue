<template>
  <div class="cp">
    <!-- Section 1: Layer Selector -->
    <div class="panel-box">
      <div class="panel-hd"><span class="dot"></span>GNN Spatial Layers</div>
      <div class="layer-list">
        <label v-for="l in layers" :key="l.id" class="radio-row" :class="{on:store.currentLayer===l.id}">
          <input type="radio" :value="l.id" v-model="store.currentLayer"/>
          <span class="r-txt">{{ l.name }}</span>
        </label>
      </div>
    </div>

    <!-- Section 2: Top Carbon Blocks -->
    <div class="panel-box">
      <div class="panel-hd"><span class="dot"></span>Top Carbon Blocks</div>
      <div class="rank-list">
        <div v-for="(b,i) in store.topBlocks.slice(0,8)" :key="b.id"
             class="rank-item" :class="{sel:store.selectedBuilding&&store.selectedBuilding.id===b.id}"
             @click="selectBlock(b)">
          <span class="ri">{{ i+1 }}</span>
          <span class="rn">Block #{{ b.id }}</span>
          <span class="rv">{{ b.value?.toFixed(0) ?? '--' }} <small>tCO2</small></span>
        </div>
        <div v-if="store.topBlocks.length===0" class="no-data">Loading block data from backend...</div>
      </div>
    </div>

    <!-- Section 2.5: Demolish Mode Toggle -->
    <div class="panel-box demo-box" :class="{active:store.isDemolishMode}">
      <div class="panel-hd"><span class="dot" :class="{on:store.isDemolishMode}"></span>Building Demolition</div>
      <button class="demo-toggle" @click="store.toggleDemolishMode()">
        {{ store.isDemolishMode ? '✕ Exit Demolish Mode' : '☰ Enter Demolish Mode' }}
      </button>
      <span class="demo-hint" v-if="!store.isDemolishMode">Click to select & remove buildings</span>
      <span class="demo-hint active" v-else>Click buildings on map to mark/unmark</span>

      <template v-if="store.isDemolishMode">
        <div class="demo-stats">
          <div class="ds-item"><span class="ds-v red">{{ store.demolishedBuildings.length }}</span><span class="ds-l">marked</span></div>
          <div class="ds-item"><span class="ds-v ora">{{ Object.keys(store.demolishCountByBlock).length }}</span><span class="ds-l">blocks</span></div>
        </div>
        <div class="demo-btns">
          <button class="d-run" @click="store.runDemolitionScenario()" :disabled="store.demolishedBuildings.length===0||store.isCalculating">▶ Run Simulation</button>
          <button class="d-clr" @click="store.clearAllDemolished()">✕ Clear All</button>
        </div>
      </template>
    </div>

    <!-- Section 3: Building Simulation (shown when block selected) -->
    <div class="panel-box" v-if="store.selectedBuilding">
      <div class="panel-hd"><span class="dot on"></span>Block Optimization</div>
      <div class="sim-body">
        <div class="blk-info">
          <span class="bi-name">{{ store.selectedBuilding.name }}</span>
          <span class="bi-sub">Predicted: {{ store.carbon.toFixed(0) }} tCO2</span>
        </div>
        <!-- Optimization suggestion -->
        <div class="opt-box">
          <div class="opt-label">Optimization Plan</div>
          <div class="opt-text">{{ store.suggestion || 'Adjust FAR/BD to see impact' }}</div>
          <div class="opt-metrics" v-if="store.potentialSavings">
            <span>Potential savings: <b class="green">{{ store.potentialSavings.toFixed(0) }} tCO2</b></span>
          </div>
        </div>
        <span class="lbl">Floor Area Ratio (FAR): {{ store.currentFar.toFixed(2) }}</span>
        <el-slider v-model="store.currentFar" :min="1.0" :max="8.0" :step="0.1" @change="onFARChange"/>
        <span class="lbl">Building Density (BD): {{ store.currentBd }}%</span>
        <el-slider v-model="store.currentBd" :min="20" :max="60" :step="1" @change="onBDChange"/>
        <div class="impact-row">
          <span>Projected Carbon</span>
          <span class="impact-val">{{ store.carbon.toFixed(0) }} tCO2</span>
        </div>
      </div>
    </div>

    <!-- Section 4: No block selected -->
    <div class="panel-box" v-else>
      <div class="panel-hd"><span class="dot"></span>Block Simulation</div>
      <div class="hint">Click a block on the map or select from ranking to view optimization plan</div>
    </div>
  </div>
</template>

<script setup>
import { useSimulationStore } from '../store/simulation'
const store = useSimulationStore()

const layers = [
  {id:'carbon',name:'[1] Carbon Emission'},
  {id:'temperature',name:'[2] Temperature (LST)'},
  {id:'wind_field',name:'[3] Wind Field Arrows'},
  {id:'overall',name:'[4] Env Score'},
  {id:'validation',name:'[5] Model Validation'},
  {id:'default',name:'[0] White Model'}
]

function selectBlock(b) {
  store.selectedBuilding = {id:b.id, uid:b.uid, name:'Block #'+b.id, height:50}
  store.carbon = b.value || 1200
  store.currentFar = 2.0; store.currentBd = 30
  if (b.value > 3000) {
    store.suggestion = 'High emitter. Reduce FAR to 1.5, BD to 22%. Add green roofs & permeable pavement.'
    store.optimalFar = 1.5; store.optimalBd = 22; store.potentialSavings = b.value * 0.18
  } else if (b.value > 2000) {
    store.suggestion = 'Medium emitter. Reduce FAR to 1.8, BD to 26%. Upgrade building insulation.'
    store.optimalFar = 1.8; store.optimalBd = 26; store.potentialSavings = b.value * 0.12
  } else {
    store.suggestion = 'Low emitter. Maintain current parameters. Consider solar panels & LED lighting.'
    store.optimalFar = 2.0; store.optimalBd = 30; store.potentialSavings = b.value * 0.04
  }
}

function onFARChange() { store.runScenarioPrediction() }
function onBDChange() { store.runScenarioPrediction() }
</script>

<style scoped>
.cp{display:flex;flex-direction:column;gap:8px;width:100%}
.panel-box{background:rgba(6,18,38,.7);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border:1px solid rgba(0,243,255,.18);border-top:2px solid #00f3ff;border-radius:4px;padding:10px 14px;box-shadow:0 4px 20px rgba(0,0,0,.4)}
.panel-hd{display:flex;align-items:center;color:#e0ffff;font-size:13px;font-weight:600;letter-spacing:1px;margin-bottom:8px;padding-bottom:6px;border-bottom:1px solid rgba(0,243,255,.15)}
.dot{width:7px;height:7px;background:#00f3ff;border-radius:50%;margin-right:8px;box-shadow:0 0 8px #00f3ff;animation:pls 2s infinite}
.dot.on{background:#00fa9a;box-shadow:0 0 8px #00fa9a}
@keyframes pls{0%,100%{opacity:1}50%{opacity:.3}}

.layer-list{display:flex;flex-direction:column;gap:3px}
.radio-row{display:flex;align-items:center;padding:5px 8px;cursor:pointer;color:#8ab4f8;font-size:11px;border-radius:3px;transition:all .2s;border:1px solid transparent}
.radio-row:hover{background:rgba(0,243,255,.06);border-color:rgba(0,243,255,.25)}
.radio-row.on{color:#fff;background:rgba(0,243,255,.12);border-color:rgba(0,243,255,.4);text-shadow:0 0 6px rgba(0,243,255,.6)}
.radio-row input{display:none}
.r-txt{flex:1}

.rank-list{display:flex;flex-direction:column;gap:2px;max-height:200px;overflow-y:auto}
.rank-item{display:flex;align-items:center;gap:6px;padding:4px 6px;cursor:pointer;border-radius:3px;transition:all .2s;font-size:11px;color:#a0cfff}
.rank-item:hover{background:rgba(0,243,255,.08)}
.rank-item.sel{background:rgba(0,243,255,.15);color:#fff}
.ri{width:16px;text-align:center;font-weight:bold;color:#ff9800;font-size:10px}
.rn{flex:1;letter-spacing:.5px}
.rv{color:#ffeb3b;font-weight:bold;white-space:nowrap}
.rv small{color:#8ab4f8;font-weight:normal}
.no-data{color:#8ab4f8;font-size:11px;text-align:center;padding:10px 0}

.sim-body{display:flex;flex-direction:column;gap:6px}
.blk-info{background:rgba(0,243,255,.08);padding:8px;border-radius:4px;margin-bottom:4px}
.bi-name{display:block;color:#00f3ff;font-size:13px;font-weight:bold}
.bi-sub{display:block;color:#a0cfff;font-size:11px;margin-top:3px}

.opt-box{background:rgba(0,250,154,.06);border:1px solid rgba(0,250,154,.2);border-radius:4px;padding:8px;margin-bottom:4px}
.opt-label{color:#00fa9a;font-size:11px;font-weight:bold;margin-bottom:4px;letter-spacing:1px}
.opt-text{color:#a0cfff;font-size:11px;line-height:1.5}
.opt-metrics{margin-top:6px;font-size:11px;color:#a0cfff}
.opt-metrics b.green{color:#00fa9a}

.lbl{color:#a0cfff;font-size:11px;margin-top:2px}
.impact-row{display:flex;justify-content:space-between;padding:6px 8px;background:rgba(255,152,0,.1);border:1px solid rgba(255,152,0,.2);border-radius:4px;margin-top:4px;font-size:12px;color:#a0cfff}
.impact-val{color:#ff9800;font-weight:bold}
.hint{color:#8ab4f8;font-size:11px;text-align:center;padding:10px 0}

/* Demolish mode */
.demo-box{border-top-color:rgba(255,82,82,.3)}
.demo-box.active{border-top:2px solid #ff5252;box-shadow:0 0 15px rgba(255,82,82,.15)}
.demo-toggle{width:100%;padding:7px;border:1px solid rgba(255,82,82,.25);border-radius:4px;background:transparent;color:#ff5252;font-size:12px;font-weight:bold;letter-spacing:1px;cursor:pointer;transition:all .2s}
.demo-toggle:hover{background:rgba(255,82,82,.12);box-shadow:0 0 10px rgba(255,82,82,.2)}
.demo-hint{display:block;margin-top:6px;color:#8ab4f8;font-size:10px;text-align:center}
.demo-hint.active{color:#ff9800}
.demo-stats{display:flex;gap:10px;margin-top:10px}
.ds-item{flex:1;text-align:center;background:rgba(6,18,38,.6);padding:6px;border-radius:4px;border:1px solid rgba(255,152,0,.15)}
.ds-v{display:block;font-size:22px;font-weight:bold}
.ds-v.red{color:#ff5252}.ds-v.ora{color:#ff9800}
.ds-l{display:block;color:#8ab4f8;font-size:9px;margin-top:2px}
.demo-btns{display:flex;gap:8px;margin-top:10px}
.d-run,.d-clr{flex:1;padding:8px;border:1px solid;border-radius:4px;cursor:pointer;font-size:11px;font-weight:bold;letter-spacing:.5px;transition:all .2s;background:transparent}
.d-run{border-color:#00f3ff;color:#00f3ff}
.d-run:hover:not(:disabled){background:#00f3ff;color:#020b1a;box-shadow:0 0 14px #00f3ff}
.d-run:disabled{opacity:.3;cursor:not-allowed}
.d-clr{border-color:rgba(255,82,82,.4);color:#ff5252}
.d-clr:hover{background:rgba(255,82,82,.15);box-shadow:0 0 8px rgba(255,82,82,.2)}

</style>
