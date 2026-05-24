import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import cesium from 'vite-plugin-cesium' // 引入咱们刚装的插件

export default defineConfig({
  plugins: [
    vue(),
    cesium() // 激活插件
  ]
})