// src/api/bigMap/modelPredict.js
// CMGNN 多模态图神经网络后端 API 客户端

// ==================== 地址配置 ====================
// 开发环境通过 vite proxy 代理 → localhost:8802
// 生产环境直连后端或通过 nginx 反向代理
const BASE_URL = import.meta.env.DEV
  ? '/gmgnn-api'
  : (import.meta.env.VITE_GMGNN_API_URL || 'http://localhost:8802');

const WS_TRAINING_URL = import.meta.env.DEV
  ? `ws://${window.location.host}/gmgnn-api/ws/training`
  : (import.meta.env.VITE_GMGNN_WS_URL || 'ws://localhost:8802') + '/ws/training';

// ==================== 核心 Fetch 请求拦截器 ====================
async function fetchFromModel(path) {
  try {
    const response = await fetch(`${BASE_URL}${path}`);
    if (!response.ok) {
      console.error(`[大模型接口报错] 状态码: ${response.status}`);
      throw new Error(`API error: ${response.status} ${response.statusText}`);
    }
    return response.json();
  } catch (error) {
    console.error(`[网络请求失败] 请检查陆童的后端服务是否启动，或者防火墙是否拦截了 8802 端口！`, error);
    throw error;
  }
}

// ==================== 1. 地图展示类接口 ====================
// 获取 2886 个街区的 GeoJSON 数据 (默认获取碳排放预测值)
export function getBlockGeoJSON(predType = 'carbon') {
  return fetchFromModel(`/api/geojson/blocks?pred_type=${predType}`);
}

// 获取单个街区详细信息
export async function getBlockDetail(uid) {
  return fetchFromModel(`/api/blocks/${uid}`);
}

// ==================== 2. 模型状态与评估类接口 ====================
// 获取模型整体运行状态和核心精度指标 (R²=0.9074等)
export function getModelStatus() {
  return fetchFromModel('/api/model/status');
}

// 获取 CMGNN 与其他 6 个基线模型的对比数据
export async function getModelComparison() {
  return fetchFromModel('/api/model/comparison');
}

// 获取模型层级架构描述 (画架构图用)
export function getModelArchitecture() {
  return fetchFromModel('/api/model/architecture');
}

// 生成完整的 HTML 评估报告
export async function getModelReport() {
  return fetchFromModel('/api/report');
}

// 验证真实 PyTorch 模型是否挂载
export function verifyModel() {
  return fetchFromModel('/api/model/verify');
}

// ==================== 3. 动态预测类接口 ====================
// 获取全量碳排放预测列表
export function getCarbonPredictions() {
  return fetchFromModel('/api/predict/carbon');
}

// 获取全量温度预测 (82万条，仅做热力图源数据)
export function getTemperaturePredictions() {
  return fetchFromModel('/api/predict/temperature');
}

// 获取全量风速预测 (82万条，仅做流线图源数据)
export function getWindPredictions() {
  return fetchFromModel('/api/predict/wind');
}

// ==================== 4. 场景模拟类交互接口 (极度核心) ====================
// 提交修改后的街区参数，实时获取推演结果
export async function postScenarioPredict(reqData) {
  try {
    const response = await fetch(`${BASE_URL}/api/scenario/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(reqData),
    });
    if (!response.ok) {
      throw new Error(`Scenario API error: ${response.status}`);
    }
    return response.json();
  } catch (error) {
    console.error('[推演计算失败]', error);
    throw error;
  }
}

// ==================== 5. WebSocket 实时训练动画引擎 ====================
// 创建 WebSocket 连接接收 epoch 推送
export function createTrainingWebSocket(mode = 'replay') {
  const ws = new WebSocket(WS_TRAINING_URL);
  
  ws.onopen = () => {
    console.log('[WebSocket] 已连接 CMGNN 训练流');
    ws.send(JSON.stringify({ mode }));
  };
  
  ws.onerror = (err) => {
    console.error('[WebSocket] 训练流连接异常，请检查后端', err);
  };
  
  return ws;
}