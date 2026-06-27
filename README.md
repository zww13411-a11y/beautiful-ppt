# beautiful-ppt 🎨

> **Markdown → 16:9 翻页式 HTML 演示文稿**  
> 融合 beautiful-article 的 Harness 管线与华为 PPT 展示风格。  
> 用工程化的确定性，替代传统 PPT 手动排版的不确定性和低效率。

---

## ✨ 特性

- **📝 Markdown 输入** — 用你熟悉的 Markdown 写内容，工具管排版
- **🔄 半自动分页** — `<!-- new slide -->` 强制分页 + `##` 标题自动分页 + 手动微调
- **🎨 双主题** — 深色商务（华为红金风） / 白底稳重（商务蓝风），CSS 变量可扩展
- **📊 内联图表** — 极简语法 `:::chart bar data=[...]`，依赖 ECharts tree-shaken 最小包（~528KB），离线可用
- **⌨️ 交互** — 键盘 ← →、点击、触摸滑动、进度条、页数显示
- **📦 单文件输出** — 一个 HTML 文件，直接浏览器打开，断网可用
- **🔧 三步管线** — `scaffold`（生成）→ `review`（预览）→ `deploy`（部署）

---

## 🚀 快速开始

```bash
# 1. 生成演示
python3 scaffold.py input.md -o slides.html --theme dark-business

# 2. 本地预览
python3 review.py slides.html

# 3. 打包部署
bash deploy.sh slides.html -o dist/
```

### 示例

```bash
# 用附带的 demo 试试
python3 scaffold.py examples/demo.md -o demo.html --theme dark-business
open demo.html  # 直接浏览器打开，← → 翻页
```

---

## 📝 Markdown 语法

### 分页

```markdown
# 封面标题          ← H1 = 封面页（不触发分页）

## 第一章           ← H2 = 自动切页

正文内容

<!-- new slide -->  ← 强制分页（最高优先级）

<!-- slide type=compare -->  ← 声明页面类型（隐式分页）

| 对比项 | A方案 | B方案 |
|--------|-------|-------|
| 成本   | 高    | 低    |
```

### 图表

````markdown
:::chart bar
  data=[120, 200, 150, 80]
  label=[Q1, Q2, Q3, Q4]
  title=季度销售额
  showValue=true
:::

:::chart line
  data=[1200, 1800, 2600, 3800, 5100]
  label=[2022, 2023, 2024, 2025, 2026E]
  title=年度营收
  smooth=true
:::

:::chart pie
  data=[35, 25, 18, 12, 10]
  label=[龙头, 新兴, 传统, 跨界, 其他]
  title=市场份额
:::

多系列：
:::chart bar
  data=[[100,200,300],[150,250,350]]
  label=[Q1, Q2, Q3]
  seriesName=[收入,支出]
:::
````

---

## 🎨 主题

| 主题 | 名称 | 风格 | 适用 |
|------|------|------|------|
| `dark-business` | 深色商务 | 黑底红金 | 科技、金融、战略汇报 |
| `light-corp` | 白底稳重 | 白底蓝红 | 客户提案、产品介绍 |

扩展新主题：编辑 `scaffold.py` 中的 `THEMES` 字典，添加 CSS 变量即可。

---

## 📦 文件结构

```
beautiful-ppt/
├── scaffold.py          # 核心引擎：Markdown → HTML
├── review.py            # 本地预览 + WebSocket live reload
├── deploy.sh            # 打包为静态站点
├── build/
│   ├── echarts-inline.js      # ECharts tree-shake 入口
│   ├── echarts-inline.min.js  # 内联版 ECharts（~528KB）
│   ├── package.json           # 构建配置
│   └── node_modules/          # 构建依赖（仅开发需要）
├── examples/
│   └── demo.md           # 示例 Markdown
└── .gitignore
```

### 重新构建 ECharts

```bash
cd build
npm install
npm run build    # 重新生成 echarts-inline.min.js
```

---

## 🔧 依赖

- **Python 3.11+** — scaffold.py / review.py
- **ECharts 5** — 内置在 `build/echarts-inline.min.js`（仅含 Bar/Line/Pie 图表类型）
- **websockets**（可选）— review.py live reload：`pip install websockets`

---

## 📄 License

MIT
