<template>
  <div class="validation-container">
    <!-- 未连接后端：显示连接提示动画 -->
    <div v-if="!store.isBackendConnected" class="placeholder">
      <span class="pulse-text">📡 正在连接 CMGNN 训练集群...</span>
    </div>

    <!-- 已连接后端：显示多模型 R² 对比柱状图 -->
    <div v-else class="chart-wrapper">
      <div class="metrics-badge">
        <span class="badge-label">MAE</span>
        <span class="badge-value">{{ store.modelMetrics.mae.toFixed(1) }}</span>
        <span class="badge-sep">|</span>
        <span class="badge-label">RMSE</span>
        <span class="badge-value">{{ store.modelMetrics.rmse.toFixed(1) }}</span>
        <span class="badge-unit">tCO₂</span>
      </div>
      <div ref="chartRef" class="echarts-box"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onBeforeUnmount } from 'vue';
import * as echarts from 'echarts';
import { useSimulationStore } from '../store/simulation';

const store = useSimulationStore();
const chartRef = ref(null);
let myChart = null;

/**
 * 从模型名称中提取短名称（括号前的第一段）
 * 如 "线性回归 (LR)" → "线性回归", "XGBoost" → "XGBoost"
 */
const extractShortName = (fullName) => {
  if (!fullName) return '';
  return fullName.split(' (')[0];
};

/**
 * 初始化/刷新多模型 R² 决定系数对比柱状图
 */
const renderComparisonChart = () => {
  if (!chartRef.value) return;

  // 销毁旧实例防止重复初始化
  if (myChart) {
    myChart.dispose();
    myChart = null;
  }
  myChart = echarts.init(chartRef.value);

  const comparison = store.modelComparison;
  if (!comparison || !comparison.baselines) return;

  // 构建 X 轴名称列表：基线模型短名称 + CMGNN
  const baselineNames = comparison.baselines.map((b) => extractShortName(b.name));
  const xLabels = [...baselineNames, 'CMGNN'];

  // 构建 R² 数据列表：基线模型 R² + 主模型 R²
  const baselineR2 = comparison.baselines.map((b) => b.r2);
  const mainR2 = comparison.main_model ? comparison.main_model.r2 : store.modelMetrics.r2;
  const r2Values = [...baselineR2, mainR2];

  // 柱子颜色策略：CMGNN 用亮绿色渐变，其余用暗蓝色渐变
  const greenGrad = new echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: '#00fa9a' },
    { offset: 1, color: '#008b8b' }
  ]);
  const blueGrad = new echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: '#00f3ff' },
    { offset: 1, color: '#0b5fb5' }
  ]);

  const barColors = baselineNames.map(() => blueGrad);
  barColors.push(greenGrad); // CMGNN 最后一根柱子

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: 'rgba(6, 18, 38, 0.92)',
      borderColor: 'rgba(0, 243, 255, 0.4)',
      textStyle: { color: '#e0e0e0', fontSize: 12 },
      formatter: (params) => {
        const p = params[0];
        return `<strong>${p.name}</strong><br/>决定系数 R²：<span style="color:#00fa9a;font-weight:bold;">${p.value.toFixed(4)}</span>`;
      }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      top: '20%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: xLabels,
      axisLabel: {
        color: '#a0cfff',
        fontSize: 11,
        rotate: xLabels.length > 5 ? 15 : 0,
        interval: 0
      },
      axisLine: {
        lineStyle: { color: 'rgba(0, 243, 255, 0.3)' }
      },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      name: '决定系数 R²',
      nameTextStyle: { color: '#a0cfff', fontSize: 11 },
      min: 0.3,
      max: 1.0,
      splitLine: {
        lineStyle: { color: 'rgba(0, 243, 255, 0.1)', type: 'dashed' }
      },
      axisLabel: {
        color: '#a0cfff',
        formatter: '{value}'
      }
    },
    series: [
      {
        type: 'bar',
        barWidth: '50%',
        data: r2Values.map((val, idx) => ({
          value: val,
          itemStyle: { color: barColors[idx] }
        })),
        label: {
          show: true,
          position: 'top',
          color: '#ffffff',
          fontSize: 10,
          formatter: (p) => p.value.toFixed(3)
        },
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowColor: 'rgba(0, 250, 154, 0.6)'
          }
        },
        animationDuration: 800,
        animationEasing: 'cubicOut'
      }
    ]
  };

  myChart.setOption(option);

  // 响应式缩放
  window.addEventListener('resize', () => {
    if (myChart) myChart.resize();
  });
};

/**
 * 监听后端连接状态：一旦连通，延迟 300ms 初始化图表
 */
watch(() => store.isBackendConnected, (connected) => {
  if (connected) {
    setTimeout(() => {
      renderComparisonChart();
    }, 300);
  }
});

// 组件销毁时清理 ECharts 实例
onBeforeUnmount(() => {
  if (myChart) {
    myChart.dispose();
    myChart = null;
  }
});
</script>

<style scoped>
.validation-container {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

/* 未连接状态 */
.placeholder {
  text-align: center;
  border: 1px dashed rgba(0, 243, 255, 0.3);
  padding: 20px 0;
  border-radius: 4px;
}

.pulse-text {
  color: #00f3ff;
  font-size: 14px;
  font-weight: bold;
  letter-spacing: 1px;
  animation: pulse-glow 1.8s ease-in-out infinite;
}

@keyframes pulse-glow {
  0%, 100% { opacity: 0.5; text-shadow: 0 0 4px rgba(0, 243, 255, 0.3); }
  50% { opacity: 1; text-shadow: 0 0 12px rgba(0, 243, 255, 0.8); }
}

/* 图表容器 */
.chart-wrapper {
  width: 100%;
  height: 100%;
  position: relative;
}

.echarts-box {
  width: 100%;
  height: 100%;
}

/* 右上角指标 Badge */
.metrics-badge {
  position: absolute;
  top: -2px;
  right: 0;
  z-index: 10;
  background: rgba(6, 18, 38, 0.85);
  border: 1px solid rgba(0, 250, 154, 0.35);
  padding: 2px 10px;
  border-radius: 4px;
  font-size: 12px;
  white-space: nowrap;
  backdrop-filter: blur(4px);
  -webkit-backdrop-filter: blur(4px);
}

.badge-label {
  color: #a0cfff;
  font-size: 11px;
  margin-right: 4px;
}

.badge-value {
  color: #00fa9a;
  font-weight: bold;
  text-shadow: 0 0 6px rgba(0, 250, 154, 0.45);
}

.badge-sep {
  color: rgba(0, 243, 255, 0.3);
  margin: 0 6px;
}

.badge-unit {
  color: #a0cfff;
  font-size: 10px;
  margin-left: 3px;
}
</style>
