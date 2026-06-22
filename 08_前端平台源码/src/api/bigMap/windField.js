// ============================================================
// Wind Field Thematic Map API — Motion-Line Method (运动线法)
// Reads ERA5 NC-extracted wind vectors from backend.
// ============================================================

const BASE = import.meta.env.DEV
  ? '/gmgnn-api'
  : (import.meta.env.VITE_GMGNN_API_URL || 'http://localhost:8802')

/** @typedef {{lon:number, lat:number, speed:number, direction:number}} WindPoint */

/**
 * Fetch wind field grid data for a specific time step.
 * @param {number} timeIndex - 0-based index into available time steps
 * @returns {Promise<{count:number, time:string, points:WindPoint[], region:Object, max_points:number}>}
 */
export async function getWindField(timeIndex = 0) {
  const res = await fetch(`${BASE}/api/wind/field?time_index=${timeIndex}`)
  if (!res.ok) throw new Error(`Wind field API ${res.status}`)
  return res.json()
}

/**
 * Get wind field metadata: available time steps count and labels.
 * @returns {Promise<{time_count:number, times:string[], region:Object, max_points:number}>}
 */
export async function getWindFieldMeta() {
  const res = await fetch(`${BASE}/api/wind/field/meta`)
  if (!res.ok) throw new Error(`Wind field meta API ${res.status}`)
  return res.json()
}
