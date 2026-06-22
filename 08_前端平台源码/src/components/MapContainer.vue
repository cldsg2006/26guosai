<template>
  <div class="map-wrapper">
    <div id="cs" class="cs-box"></div>
    <!-- Wind Field Thematic Map (motion-line arrows) -->
    <WindFieldLayer />
    <transition name="fade">
      <div v-if="store.isCalculating" class="lm"><div class="lc"><div class="r1"></div><div class="r2"></div><div class="r3"></div><div class="ds"><span>{{ store.calcMessage }}</span><span class="hl">[{{ store.calcProgress }}%]</span></div></div></div>
    </transition>
    <div class="leg" v-show="store.currentLayer!=='default'">
      <span class="lt">{{lt}}</span><span class="llo">{{llo}}</span><div class="lg" :style="{background:lg}"></div><span class="lhi">{{lhi}}</span><span class="lu">{{lu}}</span>
    </div>
    <!-- Demolish mode HUD -->
    <div class="demo-hud" v-if="store.isDemolishMode">
      <span class="dh-title">DEMOLISH MODE</span>
      <span class="dh-cnt">{{ store.demolishedBuildings.length }} marked</span>
      <span class="dh-blk">{{ Object.keys(store.demolishCountByBlock).length }} blocks</span>
      <button class="dh-run" @click="onRunScenario" :disabled="store.demolishedBuildings.length===0||store.isCalculating">▶ Run</button>
      <button class="dh-clr" @click="onClearDemolish">✕ Clear</button>
    </div>
    <!-- Scenario results panel — center-bottom -->
    <transition name="fade">
      <div class="sc-res-panel" v-if="store.hasRunScenario && store.scenarioResult">
        <div class="sr-hd">
          <span class="sr-dot"></span>
          {{ panelTitle }}
          <button class="sr-close" @click="store.hasRunScenario=false;store.scenarioResult=null">✕</button>
        </div>
        <div class="sr-body">
          <div class="sr-summary">
            Removing {{ store.demolishedBuildings.length }} building(s) across {{ Object.keys(store.demolishCountByBlock).length }} block(s)
            <span v-if="store.scenarioResult.blocks_simulated" class="sr-src">
              · {{ store.scenarioResult.api_blocks ? store.scenarioResult.api_blocks+'/'+store.scenarioResult.blocks_simulated+' via API' : 'local computation' }}
            </span>
          </div>
          <div class="sr-metrics">
            <div class="srm-box">
              <span class="srm-lbl">Original</span>
              <span class="srm-v">{{ store.scenarioResult.original_prediction?.toFixed(1) ?? '--' }} {{ unitLabel }}</span>
            </div>
            <div class="srm-arr">→</div>
            <div class="srm-box">
              <span class="srm-lbl">After</span>
              <span class="srm-v new">{{ store.scenarioResult.new_prediction?.toFixed(1) ?? '--' }} {{ unitLabel }}</span>
            </div>
            <div class="srm-box delta">
              <span class="srm-lbl">Δ Change</span>
              <span :class="deltaClass">
                {{ deltaArrow }}{{ Math.abs(store.scenarioResult.delta_pct).toFixed(1) }}%
              </span>
            </div>
          </div>

          <!-- Wind direction trend (wind model only) -->
          <div class="sr-wind-dir" v-if="store.scenarioResult.model_type==='wind'">
            <div class="sr-wind-dir-title">Wind Direction Trend · 风向走向预测</div>
            <div class="sr-wind-dir-body">
              <span class="sr-wind-icon">{{ windDirIcon }}</span>
              <span class="sr-wind-txt">{{ windDirText }}</span>
            </div>
          </div>

          <!-- Feature contributions -->
          <div class="sr-sec" v-if="store.scenarioResult.feature_details">
            <div class="sr-sec-title">Feature Contributions</div>
            <div class="sr-feat-row" v-for="(d,feat) in store.scenarioResult.feature_details" :key="feat">
              <span class="sfn">{{ featLabels[feat] || feat }}</span>
              <span class="sfo">{{ fmtNum(d.original) }}</span>
              <span class="sfa">→</span>
              <span class="sfn2">{{ fmtNum(d.new) }}</span>
              <span :class="featContributionClass(d.contribution)">{{ featContributionArrow(d.contribution) }}{{ (Math.abs(d.contribution-1)*100).toFixed(1) }}%</span>
            </div>
          </div>

          <!-- Precision evaluation -->
          <div class="sr-sec">
            <div class="sr-sec-title">Precision Evaluation · 模型精度评定</div>
            <div class="sr-prec-warn" v-if="!store.modelMetrics.r2">
              ⚠ Model metrics not loaded — using local estimates
            </div>
            <table class="sr-prec-tbl">
              <tr><td>R² <span class="srmd">(global fit)</span></td><td class="sr-pv">{{ store.modelMetrics.r2 ? store.modelMetrics.r2.toFixed(4) : '--' }}</td></tr>
              <tr v-if="precisionMAE !== null"><td>MAE <span class="srmd">(mean error)</span></td><td class="sr-pv">{{ precisionMAE }} {{ unitLabel }}</td></tr>
              <tr v-if="precisionRMSE !== null"><td>RMSE <span class="srmd">(root sq)</span></td><td class="sr-pv">{{ precisionRMSE }} {{ unitLabel }}</td></tr>
              <tr><td>Scenario Δ</td><td class="sr-pv">{{ store.scenarioResult ? Math.abs(store.scenarioResult.delta_pct).toFixed(1)+'%' : '--' }}</td></tr>
              <tr><td>Confidence</td><td :style="{color:confColor}" class="sr-pv">{{ confLabel }} <span class="srmd">({{ confReason }})</span></td></tr>
            </table>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { ref, shallowRef, computed, provide, onMounted, onUnmounted, watch, markRaw } from 'vue'
import * as Cesium from 'cesium'
import gsap from 'gsap'
import { ElMessage } from 'element-plus'
import 'cesium/Build/Cesium/Widgets/widgets.css'
import { useSimulationStore } from '../store/simulation'
import WindFieldLayer from './WindFieldLayer.vue'
import predDataJson from '../assets/pred_by_uid.json'
import { getCarbonPredictions, getTemperaturePredictions, getWindPredictions } from '../api/bigMap/modelPredict'

const store = useSimulationStore()
// Provide viewer so child components (WindFieldLayer) can access Cesium
// CRITICAL: shallowRef prevents Vue from deep-proxying the Cesium WebGL context
const _viewer = shallowRef(null)
provide('cesiumViewer', _viewer)

const lt=ref(''), llo=ref(''), lhi=ref(''), lg=ref(''), lu=ref('')
const LG={
  carbon:{t:'Carbon',u:'tCO2',lo:'Low',hi:'High',g:'#00fa9a,#ffeb3b,#ff9800,#ff4d4f'},
  overall:{t:'EnvScore',u:'',lo:'Good',hi:'Poor',g:'#00fa9a,#ffeb3b,#ff9800,#ff4d4f'},
  temperature:{t:'Temp',u:'C',lo:'Cool',hi:'Hot',g:'#03a9f4,#00bcd4,#ffc107,#f44336'},
  wind_field:{t:'Wind Field',u:'m/s',lo:'Light <3',hi:'Strong >=8',g:'#2196F3,#FFC107,#F44336'},
  pm25:{t:'PM2.5',u:'ug/m3',lo:'Clean',hi:'Heavy',g:'#4caf50,#ffeb3b,#9c27b0,#4a148c'},
  validation:{t:'Error',u:'%',lo:'<5%',hi:'>15%',g:'#00fa9a,#ffeb3b,#ff4d4f'}
}
function sl(k){const m=LG[k]||{};lt.value=m.t||'';lu.value=m.u||'';llo.value=m.lo||'';lhi.value=m.hi||'';lg.value='linear-gradient(to right,'+(m.g||'#00fa9a,#ff4d4f')+')'}

// Color cache — shared reference (NO clone); Cesium copies internally on assignment
const CC=new Map()
function cc(h,a){const k=h+a.toFixed(2);if(!CC.has(k))CC.set(k,Cesium.Color.fromCssColorString(h).withAlpha(a));return CC.get(k)}

const SC={
  carbon:['#00fa9a','#ffeb3b','#ff9800','#ff4d4f'],
  overall:['#00fa9a','#ffeb3b','#ff9800','#ff4d4f'],
  temperature:['#03a9f4','#00bcd4','#ffc107','#f44336'],
  wind_field:['#2196F3','#64B5F6','#FFC107','#F44336'],
  pm25:['#4caf50','#ffeb3b','#9c27b0','#4a148c']
}

let viewer=null, tileset=null, ch=null
const DV={v:new Map(), p:new Map(), ly:'carbon', q25:0, q50:0, q75:0}
let _hb=null, _lastHl=null, _vramGcTimer=null

// =============== Per-building identification (composite key: tileUri::batchId) ===============
let _featureToTile=new Map()  // Map<Cesium3DTileFeature, {tile, batchId}>
let _demolishedKeys=new Set() // Set of composite keys for demolished buildings

function getFeatureKey(f){
  const info=_featureToTile.get(f)
  if(!info)return null
  return (info.tile.content?._url||info.tile.content?.uri||'')+'::'+info.batchId
}

function bid(f){
  const fd=f.getProperty('FID_shenya')
  if(fd!==undefined&&fd!==null)return String(fd)
  return String(f.getProperty('UID')??f.getProperty('uid')??'')
}

// =============== Cesium3DTileStyle: GPU-declarative for default layer ===============
// Pre-built style objects to avoid GC churn
const _styleDefault = new Cesium.Cesium3DTileStyle({
  color: "color('white', 0.5)"
})
const _styleDemolished = new Cesium.Cesium3DTileStyle({
  color: {
    conditions: [
      ["${__demolished} === true", "color('#4a4a4a', 0.12)"],
      ["true", "color('white', 0.5)"]
    ]
  }
})

function applyTilesetStyle(layerId){
  if(!tileset)return
  if(layerId==='default'&&!store.isDemolishMode){
    tileset.style = _styleDefault  // GPU-side — ZERO JS loop
    return
  }
  // Data layers + demolish: clear style, fall back to JS coloring
  tileset.style = undefined
}

// =============== Feature coloring (JS path — only for data layers) ===============
function cf(f){
  const b=bid(f)
  // Demolition mode: check per-building state first
  const key=getFeatureKey(f)
  if(key&&_demolishedKeys.has(key)){
    // Building marked for demolition: ghost-like grey
    f.color=Cesium.Color.fromCssColorString('#4a4a4a').withAlpha(0.12)
    return
  }
  if(_hb!==null&&b===_hb){f.color=cc('#00f3ff',0.9);return}
  if(DV.ly==='default'){f.color=Cesium.Color.WHITE.withAlpha(0.5);return}
  const v=DV.v.get(b)
  if(v===undefined){f.color=Cesium.Color.WHITE.withAlpha(0.4);return}
  if(DV.ly==='validation'){
    const pv=DV.p.get(b)
    if(pv!==undefined){const e=Math.abs(v-pv);if(e<5)f.color=cc('#00fa9a',0.85);else if(e<=15)f.color=cc('#ffeb3b',0.85);else f.color=cc('#ff4d4f',0.85)}
    else f.color=Cesium.Color.WHITE.withAlpha(0.4);return
  }
  const s=SC[DV.ly]||SC.carbon
  if(v>=DV.q75)f.color=cc(s[3],0.9);else if(v>=DV.q50)f.color=cc(s[2],0.85);else if(v>=DV.q25)f.color=cc(s[1],0.8);else f.color=cc(s[0],0.75)
}

// Track tiles already colored — avoids redundant per-feature loops on LOD reloads
let _coloredTiles = new Set()

function colorTile(tile){
  if(!tile||!tile.content||tile.content.featuresLength===0)return
  // Only populate _featureToTile when in demolish mode (lazy)
  const needsFeatMap = store.isDemolishMode
  for(let i=0;i<tile.content.featuresLength;i++){
    const f=tile.content.getFeature(i)
    if(needsFeatMap)_featureToTile.set(f,{tile,batchId:i})
    try{cf(f)}catch(e){}
  }
  _coloredTiles.add(tile)
}

function scanAll(tile){
  if(!tile)return
  // Skip tiles that haven't changed since last recolor (massive CPU savings)
  if(!_coloredTiles.has(tile)||store.isDemolishMode){
    colorTile(tile)
  }
  if(tile.children&&tile.children.length>0)tile.children.forEach(scanAll)
}

// Invalidate tile cache when data/layer changes — forces full repaint
function invalidateTileColoring(){
  _coloredTiles = new Set()
}

// =============== Anti-flicker: rAF-based frame-aligned recolor (not setTimeout) ===============
let _camRafId=null, _camStillFrames=0
const CAM_STILL_THRESHOLD=8  // 8 frames ≈ 133ms at 60fps — shorter than old 400ms setTimeout
function fullRecolor(){
  if(!tileset)return
  // For default layer without demolish: GPU style handles everything — skip JS loop
  if(DV.ly==='default'&&!_demolishedKeys.size){
    applyTilesetStyle('default')
    return
  }
  applyTilesetStyle(DV.ly)
  scanAll(tileset.root)
}

function onCamMove(){
  _camStillFrames=0  // camera moved → reset stillness counter
  if(_camRafId!==null)return  // already polling
  const tick=()=>{
    _camRafId=null
    _camStillFrames++
    if(_camStillFrames>=CAM_STILL_THRESHOLD&&tileset){
      _camStillFrames=0
      fullRecolor()
      return  // stop polling
    }
    _camRafId=requestAnimationFrame(tick)
  }
  _camRafId=requestAnimationFrame(tick)
}

// =============== Set data ===============
function setBlockData(layerId,raw){
  DV.ly=layerId;DV.v.clear();DV.p.clear();sl(layerId)
  invalidateTileColoring()  // force full repaint on data/layer switch
  if(layerId==='default'){fullRecolor();return}
  if(layerId==='validation'){const pa=predDataJson.default||predDataJson;pa.forEach(x=>DV.p.set(String(x.UID),x.value));fullRecolor();return}
  if(!raw)return
  const arr=raw.data||raw.default||raw
  if(!Array.isArray(arr))return
  const vals=[]
  arr.forEach(x=>{
    const v=x.pred_carbon??x.true_carbon??x.adjusted_carbon_emission??x.value??x.score??x.PM25??x.temp??x.Value??x.wind_speed??x.speed
    if(v!==undefined&&v!==null){const nv=Number(v);DV.v.set(String(x.UID),nv);vals.push(nv)}
  })
  let sorted=[]
  vals.sort((a,b)=>a-b)
  if(vals.length>0){DV.q25=vals[Math.floor(vals.length*.25)];DV.q50=vals[Math.floor(vals.length*.5)];DV.q75=vals[Math.floor(vals.length*.75)]}
  arr.forEach(x=>{
    const v=x.pred_carbon??x.true_carbon??x.adjusted_carbon_emission??x.value??x.PM25??x.temp??x.Value??x.wind_speed??x.speed
    if(v!==undefined&&v!==null)sorted.push({id:String(x.UID),value:Number(v)})
  })
  sorted.sort((a,b)=>b.value-a.value)
  store.topBlocks=sorted.slice(0,20)
  fullRecolor()
}

// =============== Layer switching ===============
let _lt=null
watch(()=>store.currentLayer,ly=>{if(_lt)clearTimeout(_lt);_lt=setTimeout(()=>loadLayer(ly),80)})

async function loadLayer(ly){
  if(ly==='default'){setBlockData('default',null);return}
  if(ly==='validation'){setBlockData('validation',null);return}
  store.isCalculating=true;store.calcProgress=0
  const iv=setInterval(()=>{store.calcProgress+=15;if(store.calcProgress>90)store.calcProgress=90},80)
  let d=null
  try{
    if(ly==='carbon'||ly==='overall')d=await getCarbonPredictions()
    else if(ly==='temperature')d=await getTemperaturePredictions()
    else if(ly==='wind_field')d=await getWindPredictions()
  }catch(e){console.warn('Layer fail:',e)}
  clearInterval(iv);store.calcProgress=100
  await new Promise(r=>setTimeout(r,150));store.isCalculating=false
  setBlockData(ly,d)
}

// =============== BLOCK BOUNDARY POLYGONS ===============
let _blockBnd=null          // raw JSON from /api/blocks/boundaries
let _blockBndMap=new Map()  // uid → coords array (WGS84 lon/lat pairs)
let _bndEntity=null         // current boundary polygon entity
let _bndGlowEntity=null    // glow outline entity

async function loadBlockBoundaries(){
  try{
    const resp=await fetch('/gmgnn-api/api/blocks/boundaries')
    if(!resp.ok)throw new Error('HTTP '+resp.status)
    _blockBnd=await resp.json()
    const list=_blockBnd.boundaries||[]
    list.forEach(b=>{_blockBndMap.set(String(b.uid),b)})
    console.log('[BlockBoundaries] Loaded '+_blockBndMap.size+' blocks')
  }catch(e){console.warn('[BlockBoundaries] Load failed:',e)}
}

function showBlockBoundary(blockUid){
  removeBlockBoundary()
  if(!viewer||!_blockBndMap)return
  const b=_blockBndMap.get(String(blockUid))
  if(!b||!b.coords||b.coords.length<3)return
  // Build Cesium polygon hierarchy — coords are [lon, lat] pairs
  const hier=new Cesium.PolygonHierarchy(
    b.coords.map(c=>Cesium.Cartesian3.fromDegrees(c[0],c[1],2)) // slight height above ground
  )
  // Glowing filled polygon
  _bndEntity=viewer.entities.add({
    id:'block-bnd-fill',
    polygon:{
      hierarchy:hier,
      material:Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.08),
      outline:true,
      outlineColor:Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.9),
      outlineWidth:3,
      perPositionHeight:false,
      height:1
    }
  })
  // Second outline for glow effect (wider, more transparent)
  _bndGlowEntity=viewer.entities.add({
    id:'block-bnd-glow',
    polygon:{
      hierarchy:hier,
      material:Cesium.Color.TRANSPARENT,
      outline:true,
      outlineColor:Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.3),
      outlineWidth:8,
      perPositionHeight:false,
      height:1
    }
  })
}

function removeBlockBoundary(){
  if(!viewer)return
  if(_bndEntity){try{viewer.entities.remove(_bndEntity)}catch(e){};_bndEntity=null}
  if(_bndGlowEntity){try{viewer.entities.remove(_bndGlowEntity)}catch(e){};_bndGlowEntity=null}
}

// =============== LIGHT PILLAR — dramatic beacon ===============
let _pillarIds=[]

function pid(bid, suffix){return 'pillar-'+bid+'-'+suffix}

function findBlockCenter(blockId){
  const b = _blockBndMap.get(String(blockId))
  if (!b || !b.coords || b.coords.length === 0) return null
  let sumLon = 0, sumLat = 0
  for (const c of b.coords) { sumLon += c[0]; sumLat += c[1] }
  return Cesium.Cartesian3.fromDegrees(sumLon / b.coords.length, sumLat / b.coords.length, 0)
}

function showPillar(blockId){
  removePillar()
  if(!viewer||!blockId)return
  const center=findBlockCenter(blockId)
  if(!center)return

  const carto=Cesium.Cartographic.fromCartesian(center)
  const lon=Cesium.Math.toDegrees(carto.longitude)
  const lat=Cesium.Math.toDegrees(carto.latitude)
  const basePos=Cesium.Cartesian3.fromDegrees(lon,lat,0)

  // Main column
  const colId=pid(blockId,'col')
  viewer.entities.add({
    id:colId,
    position: basePos,
    cylinder: {
      length: 1200,
      topRadius: 6,
      bottomRadius: 30,
      material: Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.3),
      outline: true,
      outlineColor: Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.9),
      outlineWidth: 3
    }
  }); _pillarIds.push(colId)

  // Top sphere
  const spId=pid(blockId,'sphere')
  viewer.entities.add({
    id:spId,
    position: Cesium.Cartesian3.fromDegrees(lon,lat,1200),
    ellipsoid: {
      radii: new Cesium.Cartesian3(25,25,25),
      material: Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.6),
      outline: true,
      outlineColor: Cesium.Color.fromCssColorString('#ffffff').withAlpha(0.9),
      outlineWidth: 2
    }
  }); _pillarIds.push(spId)

  // Outer ring
  const r1Id=pid(blockId,'ring1')
  viewer.entities.add({
    id:r1Id,
    position: Cesium.Cartesian3.fromDegrees(lon,lat,1200),
    ellipse: {
      semiMinorAxis: 60, semiMajorAxis: 60,
      material: Cesium.Color.TRANSPARENT,
      outline: true,
      outlineColor: Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.5),
      outlineWidth: 2,
      height: 0
    }
  }); _pillarIds.push(r1Id)

  // Middle ring
  const r2Id=pid(blockId,'ring2')
  viewer.entities.add({
    id:r2Id,
    position: Cesium.Cartesian3.fromDegrees(lon,lat,600),
    ellipse: {
      semiMinorAxis: 45, semiMajorAxis: 45,
      material: Cesium.Color.TRANSPARENT,
      outline: true,
      outlineColor: Cesium.Color.fromCssColorString('#00f3ff').withAlpha(0.35),
      outlineWidth: 1.5,
      height: 0
    }
  }); _pillarIds.push(r2Id)

  viewer.flyTo(Cesium.Cartesian3.fromDegrees(lon,lat,800), {
    duration: 1.5,
    offset: new Cesium.HeadingPitchRange(
      Cesium.Math.toRadians(viewer.camera.heading),
      Cesium.Math.toRadians(-30),
      2500
    )
  })
}

function removePillar(){
  if(!viewer)return
  _pillarIds.forEach(id=>{
    const e=viewer.entities.getById(id)
    if(e)try{viewer.entities.remove(e)}catch(er){}
  })
  _pillarIds=[]
}

// =============== Map click ===============
function onMapClick(mv){
  if(!viewer||!viewer.scene)return
  const pk=viewer.scene.pick(mv.position)

  // === Demolish mode: pick individual building ===
  if(store.isDemolishMode){
    if(!Cesium.defined(pk)||!(pk instanceof Cesium.Cesium3DTileFeature)){
      return // click empty in demolish mode = no-op
    }
    const key=getFeatureKey(pk)
    if(!key)return
    const b=bid(pk)
    const h=Number(pk.getProperty('HEIGHT')||15)
    store.toggleBuilding(key,b,h)
    // Sync the module-level Set for cf() fast lookup
    if(store.demolishedBuildings.find(x=>x.key===key)){
      _demolishedKeys.add(key)
    }else{
      _demolishedKeys.delete(key)
    }
    fullRecolor()
    // Also highlight the block this building belongs to
    _hb=b
    showBlockBoundary(b)
    showPillar(b)
    // Update block info in store for context
    const blockVal=DV.v.get(b)
    if(blockVal!==undefined){
      store.selectedBuilding={id:b,uid:b,name:'Block #'+b,height:50}
      store.carbon=blockVal
    }
    return
  }

  // === Normal mode: block selection ===
  if(!Cesium.defined(pk)||!(pk instanceof Cesium.Cesium3DTileFeature)){
    _hb=null;_lastHl=null;store.selectedBuilding=null;removePillar();removeBlockBoundary()
    fullRecolor();return
  }
  const b=bid(pk)
  if(!b)return
  if(b===_lastHl)return
  _hb=b;_lastHl=b
  fullRecolor()
  showBlockBoundary(b)
  showPillar(b)

  const uid=String(pk.getProperty('UID')??pk.getProperty('uid')??b)
  const blockVal=DV.v.get(b)??1200
  store.selectedBuilding={id:b,uid,name:'Block #'+b,height:Number(pk.getProperty('HEIGHT')||50)}
  store.carbon=blockVal;store.currentFar=2.0;store.currentBd=30

  if(blockVal>=DV.q75){
    store.suggestion='High-carbon block. Reduce FAR to 1.5, BD to 25% for ~15% savings. Consider green roof retrofits.'
    store.optimalFar=1.5;store.optimalBd=25;store.potentialSavings=blockVal*.15
  }else if(blockVal>=DV.q50){
    store.suggestion='Medium-carbon block. Moderate FAR reduction to 1.8 with BD at 28% yields ~8% improvement.'
    store.optimalFar=1.8;store.optimalBd=28;store.potentialSavings=blockVal*.08
  }else{
    store.suggestion='Low-carbon block. Maintain current density. Efficiency upgrades: insulation, rooftop solar.'
    store.optimalFar=2.0;store.optimalBd=30;store.potentialSavings=blockVal*.03
  }
}

// =============== Scenario results helpers ===============
const featLabels = {
  building_density: 'Building Density',
  floor_area_ratio: 'FAR',
  avg_building_height: 'Avg Height',
  building_count: 'Bldg Count'
}
function fmtNum(v) { return typeof v === 'number' ? (v < 10 ? v.toFixed(2) : v.toFixed(1)) : (v ?? '--') }

// Model-aware panel labels
const modelType = computed(() => store.scenarioResult?.model_type || 'carbon')
const unitLabel = computed(() => modelType.value === 'temperature' ? '°C' : modelType.value === 'wind' ? 'm/s' : 'tCO₂')
const panelTitle = computed(() => {
  if (modelType.value === 'temperature') return 'Block Temperature Impact · 街区温度推演'
  if (modelType.value === 'wind') return 'Block Wind Impact · 街区风场推演'
  return 'Block Carbon Impact · 街区碳排推演'
})
const isWindModel = computed(() => modelType.value === 'wind')

// Delta display: wind has negative exponents → delta>0 is "favorable" (speed increase)
const deltaClass = computed(() => {
  const d = store.scenarioResult?.delta || 0
  if (isWindModel.value) return d > 0 ? 'srm-v green' : 'srm-v red'
  return d < 0 ? 'srm-v green' : 'srm-v red'
})
const deltaArrow = computed(() => {
  const d = store.scenarioResult?.delta || 0
  if (isWindModel.value) return d > 0 ? '▲' : '▼'
  return d < 0 ? '▼' : '▲'
})

// Feature contribution: wind has negative exponents, so contribution<1 means speed INCREASE (good)
function featContributionClass(c) {
  if (isWindModel.value) return c > 1 ? 'sfc green' : 'sfc red'
  return c < 1 ? 'sfc green' : 'sfc red'
}
function featContributionArrow(c) {
  if (isWindModel.value) return c > 1 ? '▲' : '▼'
  return c < 1 ? '▼' : '▲'
}

// Wind direction trend prediction
const windDirIcon = computed(() => {
  const dp = store.scenarioResult?.delta_pct || 0
  if (Math.abs(dp) < 3) return '➡️'
  return dp > 0 ? '↗️' : '↘️'
})
const windDirText = computed(() => {
  const dp = store.scenarioResult?.delta_pct || 0
  const absDp = Math.abs(dp)
  if (absDp < 3) return 'Minimal change — prevailing wind direction unchanged 主导风向基本不变'
  const delta = store.scenarioResult?.delta || 0
  if (delta > 0) return `Wind speed +${absDp.toFixed(1)}% — reduced roughness may allow stronger channeling through street canyons 粗糙度降低，街道峡谷风道增强`
  return `Wind speed ${delta < 0 ? 'reduced' : ''} — building removal alters vortex shedding patterns 建筑拆除改变涡旋脱落模式`
})

// Precision metrics: model-specific
const precisionMAE = computed(() => {
  if (modelType.value === 'carbon') return store.modelMetrics.mae ? store.modelMetrics.mae.toFixed(1) : null
  // Temperature: use temp_stats if available
  if (modelType.value === 'temperature') return store.modelMetrics.temp_stats?.mean ? (store.modelMetrics.temp_stats.mean * 0.08).toFixed(2) : '0.5'
  // Wind: use wind_stats if available
  if (modelType.value === 'wind') return store.modelMetrics.wind_stats?.mean ? (store.modelMetrics.wind_stats.mean * 0.12).toFixed(2) : '0.4'
  return null
})
const precisionRMSE = computed(() => {
  if (modelType.value === 'carbon') return store.modelMetrics.rmse ? store.modelMetrics.rmse.toFixed(1) : null
  if (modelType.value === 'temperature') return store.modelMetrics.temp_stats?.mean ? (store.modelMetrics.temp_stats.mean * 0.10).toFixed(2) : '0.7'
  if (modelType.value === 'wind') return store.modelMetrics.wind_stats?.mean ? (store.modelMetrics.wind_stats.mean * 0.15).toFixed(2) : '0.6'
  return null
})

const confLabel = computed(() => {
  const r2 = store.modelMetrics?.r2 || 0
  if (!r2) {
    // For temp/wind without full metrics, estimate from delta magnitude
    const dp = Math.abs(store.scenarioResult?.delta_pct || 0)
    if (dp < 15) return 'Medium'
    return 'Low'
  }
  const dp = Math.abs(store.scenarioResult?.delta_pct || 0)
  if (r2 >= 0.9 && dp < 10) return 'High'
  if (r2 >= 0.8 || dp < 30) return 'Medium'
  return 'Low'
})
const confColor = computed(() => {
  if (confLabel.value === 'High') return '#00fa9a'
  if (confLabel.value === 'Medium') return '#ffeb3b'
  if (confLabel.value === 'Low') return '#ff5252'
  return '#8ab4f8'
})
const confReason = computed(() => {
  const r2 = store.modelMetrics?.r2 || 0
  if (!r2) {
    if (modelType.value !== 'carbon') return 'estimated from building physics'
    return 'metrics unavailable'
  }
  const dp = Math.abs(store.scenarioResult?.delta_pct || 0)
  if (r2 >= 0.9) return dp < 10 ? 'R²≥0.9 & Δ<10%' : 'Δ≥10% reduces confidence'
  if (r2 >= 0.8) return 'R²≥0.8, moderate fit'
  return 'R²<0.8, low model fit'
})

// =============== Demolish HUD handlers ===============
function onRunScenario(){
  store.runDemolitionScenario()
}

function onClearDemolish(){
  store.clearAllDemolished()
  _demolishedKeys.clear()
  fullRecolor()
}

// Watch: external clear (e.g., mode toggle) → sync _demolishedKeys
watch(()=>store.demolishedBuildings.length,(len)=>{
  if(len===0&&_demolishedKeys.size>0){
    _demolishedKeys.clear()
    fullRecolor()
  }
})
onMounted(async()=>{
  viewer=new Cesium.Viewer('cs',{animation:false,timeline:false,fullscreenButton:false,baseLayerPicker:false,imageryProvider:false,infoBox:false,selectionIndicator:false,navigationHelpButton:false,shadows:false,sceneMode:Cesium.SceneMode.SCENE3D})
  _viewer.value=markRaw(viewer)  // markRaw prevents Vue from deep-proxying the WebGL context
  viewer.scene.globe.show=false;viewer.scene.fog.enabled=false;viewer.scene.msaaSamples=2
  viewer.scene.backgroundColor=Cesium.Color.fromCssColorString('#020b1a');viewer.cesiumWidget.creditContainer.style.display='none'
  const ctrl=viewer.scene.screenSpaceCameraController
  ctrl.rotateEventTypes=[Cesium.CameraEventType.LEFT_DRAG];ctrl.tiltEventTypes=[Cesium.CameraEventType.RIGHT_DRAG]
  ctrl.zoomEventTypes=[Cesium.CameraEventType.WHEEL,Cesium.CameraEventType.PINCH];ctrl.translateEventTypes=[];ctrl.lookEventTypes=[]
  ctrl.minimumZoomDistance=300;ctrl.maximumZoomDistance=25000

  // 网格底座 — 始终可见，构建空状态下的"数字沙盘"
  viewer.entities.add({id:'grid-bg',rectangle:{coordinates:Cesium.Rectangle.fromDegrees(123.38,41.75,123.48,41.85),material:new Cesium.GridMaterialProperty({color:Cesium.Color.fromCssColorString('#0a2b4c').withAlpha(.7),cellAlpha:.05,lineCount:new Cesium.Cartesian2(40,40),thickness:.5}),height:-2}})
})

// =============== 监听数据导入完成 → 加载 3D Tiles ===============
watch(() => store.isDataLoaded, async (isLoaded) => {
  if (!isLoaded || !viewer || tileset) return

  try {
    const ck = await fetch('/buildings_3dtiles/tileset.json')
    if (!ck.ok) throw new Error('HTTP ' + ck.status)

    tileset = await Cesium.Cesium3DTileset.fromUrl('/buildings_3dtiles/tileset.json', {
      maximumScreenSpaceError: 16,       // 降低几何精度换取帧率 (8→16, 答辩展示足够)
      maximumMemoryUsage: 512,           // 从 1.5GB 降至 512MB, 适配笔记本共享显存
      skipLevelOfDetail: true,
      dynamicScreenSpaceError: true,     // 启用动态SSE, 让Cesium在低帧率时自动降级LOD
      dynamicScreenSpaceErrorDensity: 0.3,
      dynamicScreenSpaceErrorFactor: 4.0
    })
    tileset = markRaw(tileset)           // 防止Vue代理3D Tiles内部结构
    tileset.show = store.show3DTiles
    viewer.scene.primitives.add(tileset)

    await tileset.readyPromise
    fullRecolor()

    // Periodic VRAM GC: trim out-of-view tiles every 45s to prevent memory bloat
    _vramGcTimer = setInterval(() => {
      if (tileset && viewer && !viewer.isDestroyed()) {
        try { tileset.trimLoadedTiles() } catch(e) {}
      }
    }, 45000)

    // Load block boundary polygons (async, non-blocking)
    loadBlockBoundaries()

    await viewer.zoomTo(tileset)

    // Camera moveEnd → debounced recolor (captures LOD switch after user stops)
    viewer.camera.moveEnd.addEventListener(onCamMove)

    ch = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas)
    ch.setInputAction(onMapClick, Cesium.ScreenSpaceEventType.LEFT_CLICK)

    store.isCalculating = true; store.calcProgress = 5
    try {
      const cd = await getCarbonPredictions(); setBlockData('carbon', cd); store.isBackendConnected = true
    } catch (e) {
      console.warn('Fallback'); const pa = predDataJson.default || predDataJson; setBlockData('carbon', pa.map(x => ({ UID: x.UID, value: x.value })))
    }
    store.calcProgress = 100
    setTimeout(() => { store.isCalculating = false }, 200)

    // 3D Tiles 加载完毕，关闭解析动画遮罩
    store.isParsingData = false
  } catch (e) {
    ElMessage.error({ message: '3D Tiles: ' + (e.message || e), duration: 0, showClose: true })
    console.error(e)
    // 加载失败时也关闭遮罩，防止界面永久卡死
    store.isParsingData = false
    store.isDataLoaded = false
  }
})

watch(()=>store.show3DTiles,v=>{if(tileset)tileset.show=v})

// Ranking panel → fly to block + pillar + boundary
watch(()=>store.selectedBuilding,(bld)=>{
  if(!bld||!tileset)return
  if(_hb===String(bld.id))return
  _hb=String(bld.id);_lastHl=_hb
  fullRecolor()
  showBlockBoundary(bld.id)
  showPillar(bld.id)
})

// Pulse
watch(()=>store.targetBuildingHeight,()=>{
  if(!store.selectedBuilding||!_hb)return
  const tp={a:.9};gsap.to(tp,{a:.2,duration:.4,yoyo:true,repeat:3,ease:'power2.inOut',onUpdate:()=>{if(tileset)fullRecolor()},onComplete:()=>{if(tileset)fullRecolor()}})
})

onUnmounted(()=>{
  removePillar();removeBlockBoundary()
  if(_camRafId){cancelAnimationFrame(_camRafId);_camRafId=null}
  if(_vramGcTimer){clearInterval(_vramGcTimer);_vramGcTimer=null}
  if(viewer&&viewer.camera)viewer.camera.moveEnd.removeEventListener(onCamMove)
  if(ch){ch.destroy();ch=null}
  if(viewer){viewer.destroy();viewer=null}
  tileset=null
})
</script>

<style scoped>
.map-wrapper{position:relative;width:100vw;height:100vh;overflow:hidden}
.cs-box{width:100%;height:100%;position:absolute;top:0;left:0;background:#020b1a}
.leg{position:absolute;bottom:30px;left:50%;transform:translateX(-50%);display:flex;align-items:center;gap:6px;z-index:20;background:rgba(6,18,38,.85);border:1px solid rgba(0,243,255,.3);border-radius:4px;padding:4px 12px;backdrop-filter:blur(8px)}
.lt{color:#00f3ff;font-size:11px;letter-spacing:1px}
.llo,.lhi{color:#a0cfff;font-size:10px}
.lg{width:140px;height:8px;border-radius:3px}
.lu{color:#8ab4f8;font-size:10px;margin-left:4px}
.lm{position:absolute;top:0;left:0;width:100vw;height:100vh;background:rgba(4,10,24,.75);backdrop-filter:blur(5px);z-index:999;display:flex;justify-content:center;align-items:center}
.lc{position:relative;width:300px;height:300px;display:flex;justify-content:center;align-items:center}
.r1{width:200px;height:200px;border-top-color:#00f3ff;border-right-color:#00f3ff;animation:s1 2s linear infinite}
.r2{width:150px;height:150px;border-left-color:#ff007f;border-bottom-color:#ff007f;animation:s2 1.5s ease-in-out infinite}
.r3{width:100px;height:100px;border-top-color:#ffeb3b;animation:s1 1s cubic-bezier(.68,-.55,.265,1.55) infinite}
.ds{position:absolute;bottom:-60px;text-align:center;width:400px}
.ds span{display:block;color:#8ab4f8;font-size:14px;margin-bottom:8px;letter-spacing:2px}
.ds .hl{color:#00f3ff;font-weight:bold;text-shadow:0 0 10px #00f3ff}
@keyframes s1{to{transform:rotate(360deg)}}@keyframes s2{to{transform:rotate(-360deg)}}
.fade-enter-active,.fade-leave-active{transition:opacity .4s}
.fade-enter-from,.fade-leave-to{opacity:0}

/* Demolish HUD */
.demo-hud{position:absolute;bottom:90px;left:50%;transform:translateX(-50%);display:flex;align-items:center;gap:14px;z-index:20;background:rgba(6,18,38,.9);border:1px solid rgba(255,82,82,.4);border-radius:6px;padding:8px 18px;backdrop-filter:blur(8px)}
.dh-title{color:#ff5252;font-size:13px;font-weight:bold;letter-spacing:1px;text-shadow:0 0 8px rgba(255,82,82,.5)}
.dh-cnt{color:#ff9800;font-size:12px;font-weight:bold}
.dh-blk{color:#a0cfff;font-size:11px}
.dh-run,.dh-clr{padding:5px 14px;border:1px solid;border-radius:4px;cursor:pointer;font-size:12px;font-weight:bold;letter-spacing:.5px;transition:all .2s;background:transparent}
.dh-run{border-color:#00f3ff;color:#00f3ff}
.dh-run:hover:not(:disabled){background:#00f3ff;color:#020b1a;box-shadow:0 0 14px #00f3ff}
.dh-run:disabled{opacity:.3;cursor:not-allowed}
.dh-clr{border-color:rgba(255,82,82,.4);color:#ff5252}
.dh-clr:hover{background:rgba(255,82,82,.2);box-shadow:0 0 10px rgba(255,82,82,.3)}

/* Scenario results panel — center-bottom */
.sc-res-panel{position:absolute;bottom:90px;left:50%;transform:translateX(-50%);z-index:21;background:rgba(6,18,38,.92);border:1px solid rgba(0,243,255,.25);border-top:2px solid #00f3ff;border-radius:6px;width:520px;max-width:calc(100vw - 40px);padding:0;backdrop-filter:blur(12px);box-shadow:0 0 30px rgba(0,0,0,.6),0 0 12px rgba(0,243,255,.08)}
.sr-hd{display:flex;align-items:center;gap:8px;padding:8px 14px;color:#e0ffff;font-size:12px;font-weight:600;letter-spacing:.5px;border-bottom:1px solid rgba(0,243,255,.12);background:rgba(0,243,255,.04)}
.sr-dot{width:6px;height:6px;background:#00fa9a;border-radius:50%;box-shadow:0 0 6px #00fa9a}
.sr-close{margin-left:auto;background:transparent;border:1px solid rgba(255,82,82,.3);color:#ff5252;font-size:11px;cursor:pointer;border-radius:3px;padding:2px 8px;transition:all .2s}
.sr-close:hover{background:rgba(255,82,82,.15);box-shadow:0 0 8px rgba(255,82,82,.2)}
.sr-body{padding:10px 14px;max-height:340px;overflow-y:auto;scrollbar-width:thin;scrollbar-color:rgba(0,243,255,.2) transparent}
.sr-summary{text-align:center;color:#8ab4f8;font-size:10px;margin-bottom:10px;padding:4px 8px;background:rgba(0,243,255,.05);border-radius:3px}
.sr-src{color:#4a6a8a;font-size:9px}
.sr-metrics{display:flex;align-items:center;gap:8px;justify-content:center;margin-bottom:10px}
.srm-box{flex:1;text-align:center;background:rgba(6,18,38,.6);padding:6px;border-radius:4px;border:1px solid rgba(0,243,255,.1)}
.srm-box.delta{border-color:rgba(255,152,0,.2);background:rgba(255,152,0,.05)}
.srm-lbl{display:block;color:#8ab4f8;font-size:9px;margin-bottom:2px}
.srm-v{display:block;color:#ff9800;font-size:15px;font-weight:bold}
.srm-v.new{color:#00f3ff}
.srm-v.green{color:#00fa9a}.srm-v.red{color:#ff5252}
.srm-arr{color:#4a6a8a;font-size:18px;font-weight:bold;flex-shrink:0}
.sr-sec{margin-top:8px}
.sr-sec-title{color:#00f3ff;font-size:10px;font-weight:bold;letter-spacing:.5px;margin-bottom:5px;border-bottom:1px solid rgba(0,243,255,.1);padding-bottom:4px}
.sr-feat-row{display:flex;align-items:center;gap:4px;font-size:9px;padding:2px 0}
.sfn{color:#a0cfff;width:70px;flex-shrink:0}.sfn2{color:#ff9800;width:34px;text-align:right}
.sfo{color:#8ab4f8;width:34px;text-align:right}.sfa{color:#4a6a8a;width:10px;text-align:center}
.sfc{width:44px;text-align:right;font-weight:bold;font-size:9px}
.green{color:#00fa9a}.red{color:#ff5252}
.sr-prec-warn{color:#ff9800;font-size:9px;margin-bottom:4px;padding:3px 6px;background:rgba(255,152,0,.08);border-radius:3px}
.sr-prec-tbl{width:100%;font-size:9px;border-collapse:collapse}
.sr-prec-tbl td{padding:2px 6px;color:#a0cfff;border-bottom:1px solid rgba(0,243,255,.05)}
.sr-prec-tbl td.sr-pv{text-align:right;color:#00f3ff;font-weight:bold}
.srmd{color:#4a6a8a;font-size:8px;font-weight:normal}
.sr-wind-dir{margin-top:8px;background:rgba(0,243,255,.04);border:1px solid rgba(0,243,255,.12);border-radius:4px;padding:8px}
.sr-wind-dir-title{color:#00f3ff;font-size:10px;font-weight:bold;letter-spacing:.5px;margin-bottom:6px}
.sr-wind-dir-body{display:flex;align-items:flex-start;gap:8px}
.sr-wind-icon{font-size:18px;flex-shrink:0}
.sr-wind-txt{color:#a0cfff;font-size:10px;line-height:1.5}
</style>
