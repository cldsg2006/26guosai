<template>
  <div class="validation-container">
    <div v-if="store.currentLayer !== 'validation'" class="placeholder">
      <span style="color: #a0cfff; font-size: 13px;">👉 需在左侧切换至“大模型精度验证”图层</span>
    </div>
    
    <div v-else class="chart-wrapper">
      <div class="accuracy-badge">
        预测准确率: <span :class="{'high-acc': store.currentAccuracy > 90, 'low-acc': store.currentAccuracy <= 90}">{{ store.currentAccuracy.toFixed(1) }}%</span>
      </div>
      <div ref="chartRef" class="echarts-box"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue';
import * as echarts from 'echarts';
import { useSimulationStore } from '../store/simulation';

const store = useSimulationStore();
const chartRef = ref(null);
let myChart = null;

const initChart = () => {
  if (!chartRef.value) return;
  myChart = echarts.init(chartRef.value);
  
  const option = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '25%', containLabel: true },
    xAxis: {
      type: 'category',
      data: ['真实测算值', '模型预测值'],
      axisLabel: { color: '#a0cfff', fontSize: 12 },
      axisLine: { lineStyle: { color: 'rgba(0, 243, 255, 0.3)' } }
    },
    yAxis: {
      type: 'value',
      name: '碳排放(t)',
      nameTextStyle: { color: '#a0cfff', fontSize: 10 },
      splitLine: { lineStyle: { color: 'rgba(0, 243, 255, 0.1)', type: 'dashed' } },
      axisLabel: { color: '#a0cfff' }
    },
    series: [
      {
        type: 'bar',
        barWidth: '40%',
        data: [
          { value: store.currentTrueValue, itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{offset: 0, color: '#00f3ff'}, {offset: 1, color: '#0b5fb5'}]) } },
          { value: store.currentPredValue, itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{offset: 0, color: '#ff9800'}, {offset: 1, color: '#f57c00'}]) } }
        ],
        label: {
          show: true,
          position: 'top',
          color: '#fff',
          formatter: '{c}'
        }
      }
    ]
  };
  myChart.setOption(option);
};

onMounted(() => {
  // 当选中 validation 图层时，如果还没初始化图表，稍微延时加载
  if (store.currentLayer === 'validation') {
    setTimeout(initChart, 300);
  }
});

// 监听数据变化，实时刷新柱状图
watch(() => [store.currentTrueValue, store.currentPredValue, store.currentLayer], ([newTrue, newPred, newLayer]) => {
  if (newLayer !== 'validation') return;
  
  if (!myChart && chartRef.value) {
    initChart();
  }
  if (myChart) {
    myChart.setOption({
      series: [{ data: [
        { value: newTrue, itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{offset: 0, color: '#00f3ff'}, {offset: 1, color: '#0b5fb5'}]) } },
        { value: newPred, itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{offset: 0, color: '#ff9800'}, {offset: 1, color: '#f57c00'}]) } }
      ]}]
    });
  }
});
</script>

<style scoped>
.validation-container { width: 100%; height: 100%; display: flex; flex-direction: column; justify-content: center; }
.placeholder { text-align: center; border: 1px dashed rgba(0, 243, 255, 0.3); padding: 20px 0; border-radius: 4px; }
.chart-wrapper { width: 100%; height: 100%; position: relative; }
.echarts-box { width: 100%; height: 100%; }
.accuracy-badge {
  position: absolute; top: -5px; right: 0; z-index: 10;
  background: rgba(6, 18, 38, 0.8); border: 1px solid rgba(0, 243, 255, 0.3);
  padding: 2px 8px; border-radius: 4px; color: #a0cfff; font-size: 12px; font-weight: bold;
}
.high-acc { color: #00fa9a; text-shadow: 0 0 5px rgba(0, 250, 154, 0.5); }
.low-acc { color: #ffeb3b; text-shadow: 0 0 5px rgba(255, 235, 59, 0.5); }
</style>