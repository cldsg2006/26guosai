<template>
  <el-card class="glass-panel" shadow="always">
    <h3 class="panel-title">实时环境评估报告</h3>
    
    <div class="data-item">
      <span>天空开阔度 (SVF)</span>
      <el-progress :text-inside="true" :stroke-width="20" :percentage="85" status="success" />
    </div>

    <div class="data-item">
      <span>周边日照达标率</span>
      <el-progress :text-inside="true" :stroke-width="20" :percentage="60" status="warning" />
    </div>

    <el-alert
      title="系统诊断提示"
      type="warning"
      description="当前拟建高度（50米）将导致后排小区冬季日照时间减少，建议降低层数或调整楼体朝向。"
      show-icon
      :closable="false"
      class="alert-box"
    />
  </el-card>
</template>

<style scoped>
.glass-panel {
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(10px);
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.3);
}
.panel-title {
  margin-top: 0;
  color: #303133;
  border-bottom: 2px solid #67C23A;
  padding-bottom: 10px;
}
.data-item {
  margin-bottom: 25px;
  font-size: 14px;
  font-weight: bold;
  color: #606266;
}
.data-item span {
  display: inline-block;
  margin-bottom: 8px;
}
.alert-box {
  margin-top: 30px;
}
</style>