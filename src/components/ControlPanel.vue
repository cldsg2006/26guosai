<template>
  <el-card class="glass-panel" shadow="always">
    <h3 class="panel-title">环境模拟控制台</h3>
    
    <div class="control-item">
      <span>光照时间调节 (时)</span>
      <el-slider v-model="time" :min="0" :max="24" :step="1" show-stops />
    </div>

<div class="control-item">
      <span>拟建建筑高度 (米)</span>
      <el-slider v-model="store.targetBuildingHeight" :min="10" :max="200" @input="onHeightChange" />
    </div>

    <div class="btn-group">
      <el-button type="primary" class="action-btn">添加三维建筑</el-button>
      <el-button type="danger" plain class="action-btn">移除建筑</el-button>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { useSimulationStore } from '../store/simulation'

const store = useSimulationStore()
const time = ref(14) 

const onHeightChange = () => {
  store.updateMockData()
}
</script>

<style scoped>
/* 玻璃拟态效果（高端科技感） */
.glass-panel {
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(10px);
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.3);
}
.panel-title {
  margin-top: 0;
  color: #303133;
  border-bottom: 2px solid #409EFF;
  padding-bottom: 10px;
}
.control-item {
  margin-bottom: 20px;
  font-size: 14px;
  color: #606266;
  font-weight: bold;
}
.btn-group {
  display: flex;
  justify-content: space-between;
  margin-top: 30px;
}
.action-btn {
  flex: 1;
  margin: 0 5px;
}
</style>