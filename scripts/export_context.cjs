/**
 * export_context.js
 * 功能：将 Vue3 项目的核心源码打包为单一 Markdown 文件，便于提供给大语言模型作为全局上下文。
 * 用法：node scripts/export_context.js
 * 输出：项目根目录下的 project_full_context.md
 */

const fs = require('fs');
const path = require('path');

// ===================== 配置项 =====================

const PROJECT_ROOT = path.resolve(__dirname, '..');

// 需要扫描的目录
const SCAN_DIRS = ['src'];

// 额外需要包含的根目录级文件
const ROOT_FILES = ['package.json', 'vite.config.js'];

// 允许的文件扩展名（包含点号前缀）
const ALLOWED_EXTENSIONS = new Set(['.vue', '.js', '.css']);

// 需要跳过的目录名（在这些目录下的文件会被忽略）
const SKIP_DIRS = new Set(['node_modules', 'dist', 'public']);

// 需要跳过的文件扩展名（防止读取大型二进制/数据文件）
const SKIP_EXTENSIONS = new Set([
  // 图片
  '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp', '.bmp', '.tiff',
  // 三维模型切片
  '.glb', '.gltf', '.b3dm', '.i3dm', '.pnts', '.cmpt',
  // 地理空间数据
  '.shp', '.shx', '.dbf', '.prj', '.geojson', '.kml', '.kmz',
  // 大型数据集
  '.json', '.csv', '.tsv', '.h5', '.hdf5', '.las', '.laz',
  // 其他二进制
  '.bin', '.wasm', '.woff', '.woff2', '.ttf', '.eot', '.otf',
  '.mp4', '.mp3', '.wav', '.ogg', '.webm',
]);

// 单文件最大读取字节数（10MB，防止意外大文件导致内存溢出）
const MAX_FILE_SIZE = 10 * 1024 * 1024;

// 输出文件路径
const OUTPUT_FILE = path.join(PROJECT_ROOT, 'project_full_context.md');

// ===================== 工具函数 =====================

/**
 * 递归收集目录下所有符合规则的文件路径
 * @param {string} dir       - 绝对路径目录
 * @param {Set}    skipDirs  - 需要跳过的目录名集合
 * @param {Set}    allowedExt - 允许的文件扩展名集合
 * @param {Set}    skipExt   - 需要跳过的文件扩展名集合
 * @returns {string[]} - 文件绝对路径数组
 */
function collectFiles(dir, skipDirs, allowedExt, skipExt) {
  const results = [];

  let entries;
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch (err) {
    console.warn(`[警告] 无法读取目录: ${dir}，已跳过。原因: ${err.message}`);
    return results;
  }

  for (const entry of entries) {
    const fullPath = path.join(dir, entry.name);

    if (entry.isDirectory()) {
      // 检查是否需要跳过该目录
      if (skipDirs.has(entry.name)) continue;
      // 递归扫描子目录
      results.push(...collectFiles(fullPath, skipDirs, allowedExt, skipExt));
    } else if (entry.isFile()) {
      const ext = path.extname(entry.name).toLowerCase();

      // 先检查是否需要跳过（二进制/数据文件）
      if (skipExt.has(ext)) continue;

      // 再检查是否是允许的扩展名
      if (allowedExt.has(ext)) {
        results.push(fullPath);
      }
    }
  }

  return results;
}

/**
 * 安全读取文件内容（带大小限制与编码容错）
 * @param {string} filePath - 文件绝对路径
 * @returns {{ ok: boolean, content?: string, error?: string, size: number }}
 */
function safeReadFile(filePath) {
  let stat;
  try {
    stat = fs.statSync(filePath);
  } catch (err) {
    return { ok: false, error: `无法获取文件信息: ${err.message}`, size: 0 };
  }

  if (stat.size > MAX_FILE_SIZE) {
    return {
      ok: false,
      error: `文件过大 (${(stat.size / 1024 / 1024).toFixed(1)}MB)，已跳过以防内存溢出`,
      size: stat.size,
    };
  }

  try {
    // 优先用 utf-8 读取，失败则尝试 latin1 兜底
    let content = fs.readFileSync(filePath, 'utf-8');

    // 基本校验：如果内容包含大量空字符，可能是二进制文件
    const nullCount = (content.match(/\0/g) || []).length;
    if (nullCount > content.length * 0.01) {
      return { ok: false, error: '疑似二进制文件（空字符过多），已跳过', size: stat.size };
    }

    return { ok: true, content, size: stat.size };
  } catch (err) {
    return { ok: false, error: `读取失败: ${err.message}`, size: stat.size };
  }
}

/**
 * 根据文件扩展名映射到 Markdown 代码块语言标识
 */
function getLangTag(filePath) {
  const ext = path.extname(filePath).toLowerCase();
  const map = {
    '.vue': 'vue',
    '.js': 'javascript',
    '.css': 'css',
  };
  return map[ext] || '';
}

// ===================== 主流程 =====================

console.log('========================================');
console.log('  📦 项目上下文导出脚本');
console.log('========================================\n');

// 1. 收集 src 目录下的文件
console.log('[1/4] 正在扫描 src 目录...');
let srcFiles = [];
for (const dir of SCAN_DIRS) {
  const absDir = path.join(PROJECT_ROOT, dir);
  if (!fs.existsSync(absDir)) {
    console.warn(`[警告] 目录不存在，跳过: ${absDir}`);
    continue;
  }
  const found = collectFiles(absDir, SKIP_DIRS, ALLOWED_EXTENSIONS, SKIP_EXTENSIONS);
  srcFiles.push(...found);
}

// 转换为相对路径并排序（保证输出稳定）
srcFiles = srcFiles
  .map((f) => path.relative(PROJECT_ROOT, f))
  .sort();

console.log(`   ✓ 找到 ${srcFiles.length} 个源文件`);
srcFiles.forEach((f) => console.log(`     - ${f}`));

// 2. 收集根目录文件
console.log('\n[2/4] 正在检查根目录文件...');
const rootFiles = [];
for (const f of ROOT_FILES) {
  const absPath = path.join(PROJECT_ROOT, f);
  if (fs.existsSync(absPath)) {
    rootFiles.push(f);
    console.log(`   ✓ ${f}`);
  } else {
    console.warn(`   ! ${f} 不存在，已跳过`);
  }
}

// 3. 读取并拼接
console.log('\n[3/4] 正在读取文件并拼接 Markdown...');
const allFiles = [...rootFiles, ...srcFiles];
const chunks = [];
let successCount = 0;
let skipCount = 0;

for (const relPath of allFiles) {
  const absPath = path.join(PROJECT_ROOT, relPath);
  const { ok, content, error, size } = safeReadFile(absPath);

  if (!ok) {
    console.warn(`   ✗ 跳过: ${relPath} — ${error}`);
    skipCount++;
    continue;
  }

  const langTag = getLangTag(relPath);
  const sizeKB = (size / 1024).toFixed(1);

  chunks.push(`# File: ${relPath}\n`);
  chunks.push('```' + langTag + '\n');
  chunks.push(content);
  // 如果内容不以换行结尾，补一个换行，保证代码块闭合独立成行
  if (!content.endsWith('\n')) {
    chunks.push('\n');
  }
  chunks.push('```\n\n');

  console.log(`   ✓ ${relPath} (${sizeKB} KB)`);
  successCount++;
}

// 4. 写入输出文件
console.log('\n[4/4] 正在写入输出文件...');
const output = chunks.join('');
fs.writeFileSync(OUTPUT_FILE, output, 'utf-8');

const outputSizeKB = (Buffer.byteLength(output, 'utf-8') / 1024).toFixed(1);
console.log(`   ✓ 已写入: ${OUTPUT_FILE}`);
console.log(`   ✓ 输出大小: ${outputSizeKB} KB`);

// ===================== 汇总 =====================
console.log('\n========================================');
console.log('  ✅ 导出完成');
console.log('========================================');
console.log(`  成功: ${successCount} 个文件`);
console.log(`  跳过: ${skipCount} 个文件`);
console.log(`  输出: ${OUTPUT_FILE}`);
console.log('========================================\n');
