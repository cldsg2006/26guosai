<!-- Wind Field Thematic Map — Motion-Line Method (运动线法)
     v3: Simple uniform grid arrows directly from wind API.
     No block data, no tile hiding, no nearest-neighbor.
     Max 200 points per frame (postproc_wind.py subsampled).
     10s cycling with safe getById cleanup. -->
<template><div style="display:none"></div></template>

<script setup>
import { ref, inject, watch, onMounted, onUnmounted } from 'vue'
import * as Cesium from 'cesium'
import { useSimulationStore } from '../store/simulation'
import { getWindField, getWindFieldMeta } from '../api/bigMap/windField'

const store = useSimulationStore()
const vRef = inject('cesiumViewer', null)
function viewer() { return vRef ? vRef.value : null }

// ==================== Constants ====================
const CYCLE_MS = 10000, ARROW_H = 80, SPEED_SC = 150, SHAFT_W = 2.5, BARB_L = 18, BARB_A = 28
const COL = {
  light:  Cesium.Color.fromCssColorString('#2196F3').withAlpha(0.85),
  medium: Cesium.Color.fromCssColorString('#FFC107').withAlpha(0.85),
  strong: Cesium.Color.fromCssColorString('#F44336').withAlpha(0.90),
}
const sc = s => s >= 8 ? COL.strong : s >= 3 ? COL.medium : COL.light

// ==================== State ====================
const active = ref(false)
let arrowEntities = []   // direct entity references for O(1) removal (was: arrowIds[])
let timer = null, idx = 0, tCnt = 0

// ==================== Safe removal (O(1) — direct reference, no getById lookup) ====================
function clearArrows() {
  const v = viewer()
  arrowEntities.forEach(e => {
    if (v && e) { try { v.entities.remove(e) } catch(er) {} }
  })
  arrowEntities = []
}

// ==================== Arrow geometry ====================
function addArrow(lon, lat, speed, direction) {
  const lr = Cesium.Math.toRadians(lat)
  const td = Cesium.Math.toRadians(direction + 180)
  const sl = speed * SPEED_SC
  const dx = Math.sin(td) * sl / (111320 * Math.cos(lr))
  const dy = Math.cos(td) * sl / 111320
  const tl = lon + dx, tt = lat + dy
  const bp = Cesium.Cartesian3.fromDegrees(lon, lat, ARROW_H)
  const tp = Cesium.Cartesian3.fromDegrees(tl, tt, ARROW_H)
  const c = sc(speed)

  // shaft + barbs — store direct entity references for O(1) cleanup
  const v = viewer(); if (!v) return
  arrowEntities.push(
    v.entities.add({ polyline: { positions: [bp, tp], width: SHAFT_W, material: c, clampToGround: false } })
  )
  const ba = Cesium.Math.toRadians(BARB_A), tr = Cesium.Math.toRadians(tt)
  const b1d = td + Math.PI - ba, b2d = td + Math.PI + ba
  const b1x = Math.sin(b1d) * (BARB_L / (111320 * Math.cos(tr)))
  const b1y = Math.cos(b1d) * (BARB_L / 111320)
  const b2x = Math.sin(b2d) * (BARB_L / (111320 * Math.cos(tr)))
  const b2y = Math.cos(b2d) * (BARB_L / 111320)
  arrowEntities.push(
    v.entities.add({ polyline: { positions: [tp, Cesium.Cartesian3.fromDegrees(tl + b1x, tt + b1y, ARROW_H)], width: 1.8, material: c, clampToGround: false } }),
    v.entities.add({ polyline: { positions: [tp, Cesium.Cartesian3.fromDegrees(tl + b2x, tt + b2y, ARROW_H)], width: 1.8, material: c, clampToGround: false } })
  )
}

// ==================== Draw one frame ====================
async function drawFrame() {
  const v = viewer(); if (!v || !active.value) return
  try {
    if (tCnt === 0) { const m = await getWindFieldMeta(); tCnt = m.time_count || 4 }
    const data = await getWindField(idx)
    const pts = data.points || []
    clearArrows()
    for (const p of pts) {
      if (!p.lon || !p.lat || p.speed === undefined || p.direction === undefined) continue
      if (p.speed < 0.1) continue
      addArrow(p.lon, p.lat, p.speed, p.direction)
    }
    idx = (idx + 1) % tCnt
  } catch(e) { console.warn('[WindField]', e) }
}

// ==================== Start / Stop ====================
function start() {
  if (timer) return
  active.value = true; idx = 0
  drawFrame()
  timer = setInterval(drawFrame, CYCLE_MS)
}

function stop() {
  active.value = false
  if (timer) { clearInterval(timer); timer = null }
  clearArrows()
}

watch(() => store.currentLayer, ly => { ly === 'wind_field' ? start() : stop() })
onMounted(() => { if (store.currentLayer === 'wind_field') start() })
onUnmounted(() => { stop() })
</script>
