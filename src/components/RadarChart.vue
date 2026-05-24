<template>
  <div ref="chartRef" class="radar-chart-container"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts'
import { useSimulationStore } from '../store/simulation'

const chartRef = ref(null)
let myChart = null
const store = useSimulationStore()

const initChart = () => {
  myChart = echarts.init(chartRef.value)
  const option = {
    color: ['#00f3ff'],
    tooltip: { trigger: 'item' },
    radar: {
      radius: '70%', 
      center: ['50%', '50%'],
      indicator: [
        { name: '人口密度', max: 5000 },
        { name: '容积率影响', max: 5000 },
        { name: '建筑密度', max: 5000 },
        { name: '建筑数量', max: 5000 },
        { name: '绿地负碳', max: 5000 }
      ],
      axisName: {
        color: '#fff',
        fontSize: 14,
        fontWeight: 'bold',
        textShadowColor: 'rgba(0, 243, 255, 0.8)',
        textShadowBlur: 8,
        padding: [5, 5]
      },
      splitLine: {
        lineStyle: {
          color: ['rgba(0, 243, 255, 0.1)', 'rgba(0, 243, 255, 0.3)'].reverse()
        }
      },
      splitArea: { show: false },
      axisLine: { lineStyle: { color: 'rgba(0, 243, 255, 0.2)' } }
    },
    series: [{
      type: 'radar',
      data: [{
        value: [0, 0, 0, 0, 0], 
        name: '当前街区推演',
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 3, color: '#00f3ff', shadowColor: 'rgba(0, 243, 255, 1)', shadowBlur: 15 },
        areaStyle: {
          color: new echarts.graphic.RadialGradient(0.5, 0.5, 1, [
            { offset: 0, color: 'rgba(0, 243, 255, 0.1)' },
            { offset: 1, color: 'rgba(0, 243, 255, 0.5)' }
          ])
        }
      }]
    }]
  }
  myChart.setOption(option)
}

// 监听 Pinia 仓库里的数据变化，实时给雷达图喂数据
watch(() => [store.carbon, store.temp, store.pm25, store.currentFar, store.currentBd], 
  ([newCarbon, newTemp, newPm25, newFar, newBd]) => {
  if (!myChart) return;
  
  // 将仓库里的数据映射到雷达图的 5 个维度上
  const radarValues = [
    Math.min(5000, newPm25 * 60),            // 人口密度影响映射
    Math.min(5000, newFar * 500),            // 容积率影响映射
    Math.min(5000, newBd * 70),              // 建筑密度影响映射
    Math.min(5000, newCarbon * 2),           // 建筑数量/碳排影响映射
    Math.max(0, 5000 - newTemp * 150)        // 绿地负碳映射
  ];

  myChart.setOption({
    series: [{ data: [{ value: radarValues, name: '当前街区推演' }] }]
  });
});

onMounted(() => {
  initChart()
  // 初始给一点假数据让雷达图撑起来
  store.updateMockData() 
  
  window.addEventListener('resize', () => {
    myChart && myChart.resize()
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', () => {
    myChart && myChart.resize()
  })
  myChart && myChart.dispose()
})
</script>

<style scoped>
.radar-chart-container {
  width: 100%;
  height: 100%;
  min-height: 250px;
}
</style>