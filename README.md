# GREC 展示页

GREC 是一个基于向量嵌入与评论信号的 Steam 游戏推荐系统。这个仓库是它的独立静态展示页，用来呈现六类真实推荐结果、接口与数据实现细节、部署实测记录，以及界面与截图。

展示页本身不需要后端，也不需要构建工具。所有游戏封面、截图、静态嵌入页面和字体都保存在仓库内。首轮接口、补充接口与页面展示测试已合并为 [测试记录](test-record.html)。

![GREC 展示页桌面端首屏](docs/preview/desktop-top.png)

## 快速查看

```bash
# 在仓库根目录执行
python3 -m http.server 8080
```

打开 <http://localhost:8080/>。如果只想看文件，入口是 [`index.html`](index.html)。

页面包含以下章节：

1. **六类实测**：恋爱冒险、恐怖合作、经营模拟、生存建造、动作角色扮演、卡牌策略。每组用两个游戏与权重生成结果，嵌入 12 条结果的静态快照，并列出前 5 名、相似度、价格、评价与标签分布。
2. **推荐流程**：输入权重、双通道 HNSW 检索、0.3/0.7 融合、输入排除、Top 100、重排与分页。
3. **数据读取**：CSV/NPY 文件、1024 维嵌入、`np.fromfile`、校验与归一化、映射 pickle、索引文件与评论向量聚合。
4. **前后端对接**：搜索、推荐、详情、价格接口，500 ms 防抖，每页 12 条，滚动加载，异步详情补充，CORS。
5. **限流与外部数据**：设备 Cookie、1 秒间隔、5 秒 10 次、单请求在途、5 秒冷却、Steam StoreBrowse 区域回退、TTL 与兜底。
6. **加速与实测**：预构建索引、内存常驻、映射缓存、HNSW 参数、候选漏斗、端到端耗时和详情缓存命中记录。
7. **截图记录**：六张桌面结果截图、两张移动端截图、搜索下拉和整页长图；支持筛选、放大、键盘切换。
8. **实现观察**：按提交 `f888880` 核对源码，列出文档差异、实测边界与继续迭代的方向。
9. **复现与来源**：本地运行方式、项目链接、数据来源和素材说明。

合并后的 [测试记录](test-record.html) 包含首轮接口实测、补充接口实测、页面展示测试、结论与复现命令。原首轮、补充与页面自检 Markdown 页面已合并到该页。

![六类实测区域](docs/preview/desktop-samples.png)

<img src="docs/preview/mobile-top.png" alt="GREC 展示页移动端首屏" width="300">

![GREC 测试记录页首屏](docs/preview/record-desktop.png)

## 实测与测试

本项目针对内网部署实例 `http://172.18.20.118:5001` 执行了接口与页面测试，测试日期为 2026-12-18。所有原始状态码与耗时均来自实际请求。

### 推荐结果与复现

- 六组样本第一页均返回 12 条，`total=100`，`total_pages=9`。
- 六组输入分别使用全新的 `requests.Session` 重新请求后，12 个 appid 的顺序与首次记录逐项一致，`total` 与 `total_pages` 也一致。
- 分组测试使用 `page=1` 与 `page=2` 时没有重复 appid。
- 六组推荐耗时（客户端）为 529.6–580.1 ms，平均 546.4 ms，中位数 540.8 ms。

### 详情缓存

- 对 Dota 2、Counter-Strike 2 与 Team Fortress 2 这一组不在六类第一页中的 appid，第一次 `/api/game-details` 请求耗时 **2790.9 ms**。
- 约 1.2 秒后的同一请求耗时 **9.9 ms**，两次响应内容完全一致。
- 全新 `requests.Session` 再次请求耗时 **10.1 ms**，响应一致，说明缓存位于服务端进程内并跨会话生效。
- 详情缓存完整数据 TTL 为 24 小时，不完整数据 TTL 为 300 秒，配置来自 `config.py`。

### 限流

- 新会话首个推荐请求返回 200，紧接着的第二个请求返回 429，等待 1.3 秒后恢复 200。
- 5 秒窗口内的突发序列中，第 10 个请求触发 `请求过于频繁，请5s后重试` 并设置 5 秒冷却；冷却中返回 `请4s后重试`；冷却结束后恢复 200。
- 限流响应耗时在 6.9–14.5 ms 之间，请求在进入推荐计算前被拒绝。

### 边界与接口

- 空 `games`、缺少 `weight`、空 `appids` 均返回 400，并返回对应错误信息。
- CORS 预检返回 200，回显请求 `Origin`，允许 POST 与 `content-type` 请求头。
- 同一会话连续 3 次 `/api/game-details` 请求都返回 200，未触发 429，也没有下发 `device_id` Cookie。
- 两个输入权重都为 0 时，`POST /api/recommend` 返回 HTTP 500 与 `{"error":"np.int64(-1)"}`。测试页面将这一行为记录在“实现观察”中，并提出在权重归一化前校验总和与符号的改进方向。

可重复执行的验证脚本与原始记录：

- [`test-record.html`](test-record.html)：合并后的测试记录，包含首轮接口实测、补充接口实测、页面展示测试、结论与复现步骤。
- [`scripts/verify_deployment.py`](scripts/verify_deployment.py)：自动核对六组复现性、详情缓存、边界响应、CORS、连续详情请求与 1 秒限流序列。运行方式：

  ```bash
  python3 -m pip install -r requirements-dev.txt
  python3 scripts/verify_deployment.py
  ```

- [`data/recommendations.json`](data/recommendations.json)、[`data/additional-tests.json`](data/additional-tests.json)：完整响应、请求体、状态码与耗时。
- [`data/raw/`](data/raw/)：首轮测试原始 JSON 响应。

### 展示页自检

- 六个样本标签逐一加载，每个内嵌快照显示 12 条结果，封面为空或加载失败的数量为 0；静态快照顶部提示条可见。
- 标签键盘切换、导航高亮、hero 封面跳转、图库筛选、灯箱打开/关闭/方向键切换与焦点返回均已实际运行。
- 390、375、320、768、1024、1440 像素宽度下没有页面级横向滚动。
- axe-core 4.10.2 审计：主页面在 1440×960 与 390×844 下均无违规；六个内嵌快照均无违规。
- 控制台未捕获错误；首次加载的外部资源为 0，所有 CSS、JS、字体、封面与截图都来自本地。
- 桌面灯箱的 Escape、按钮关闭、ArrowRight 切换与焦点返回均通过；移动端灯箱完整位于视口内。
- `scripts/check_site.py` 通过 565 项静态引用、结构、跨页锚点、数据一致性与可访问性检查。
- 合并后的测试记录页本身也在 1440×960 与 390×844 下通过布局与 axe-core 检查；详情见 [测试记录 · 页面展示测试](test-record.html#page-display)。

## 设计与参考

- 设计系统由 [ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) 的 `--design-system` 流程生成，原始输出保存在 [`design-system/grec-showcase/MASTER.md`](design-system/grec-showcase/MASTER.md)。
- 实际页面使用 Steam 商店的深蓝配色与原 GREC 的青色主操作色；部署实例入口已移除。此次覆盖规则记录在 [`design-system/grec-showcase/pages/home.md`](design-system/grec-showcase/pages/home.md)。
- 2026-12-18 的 Steam 商店浏览器检查记录见 [`docs/visual-reference.md`](docs/visual-reference.md)。
- 字体为 Noto Sans SC、Barlow Condensed 和 JetBrains Mono，均采用 SIL Open Font License，许可文本在 [`assets/fonts/licenses/`](assets/fonts/licenses/)。

## 目录结构

```text
GREC_presentation/
├── index.html                    # 展示页入口
├── test-record.html              # 合并后的测试记录页
├── src/index.template.html       # 展示页模板
├── scripts/
│   ├── build_index.py            # 从模板与数据生成 index.html
│   ├── check_site.py             # 本地引用、跨页锚点、结构与数据检查
│   └── verify_deployment.py      # 部署实例实测脚本
├── assets/
│   ├── css/main.css
│   ├── css/test-record.css       # 测试记录页样式
│   ├── js/main.js
│   ├── fonts/                    # 字体子集与许可
│   └── img/
│       ├── games/                # 81 个游戏封面
│       └── screens/              # 截图缩略图与全尺寸图
├── embeds/                       # 六类结果页的静态快照
├── data/
│   ├── recommendations.json
│   ├── additional-tests.json
│   ├── screenshots-manifest.json
│   ├── covers-manifest.json
│   └── raw/                      # 首轮 API 原始响应
├── raw/                          # 浏览器抓取原始截图与 DOM
├── docs/                         # 技术说明、设计参考、截图预览
├── design-system/                # skill 输出与页面覆盖
└── requirements-dev.txt
```

## 重新生成

页面本身不需要构建。若修改了模板、实测数据或文案，可以重新生成：

```bash
python3 -m pip install -r requirements-dev.txt
python3 scripts/build_index.py
python3 scripts/check_site.py
```

`build_index.py` 读取 `data/recommendations.json`、`data/covers-manifest.json`、`data/screenshots-manifest.json`，并将实测结果写入六个面板、验证摘要、截图画廊和耗时图表。`test-record.html` 是直接维护的静态测试记录页，不依赖构建步骤。

字体已按当前页面文字生成子集。修改中文文案后，如新增文字在自托管子集中缺失，浏览器会自动回退到本地 Noto Sans 字体；如需保持完全自托管，请重新生成字体子集。

## 来源与许可

- 原项目：[YsLtr/GREC](https://github.com/YsLtr/GREC)，检查版本 v2.7，提交 `f888880`。
- 测试目标（内网实例，不对外开放）：`http://172.18.20.118:5001`
- 数据集：[Steam Dataset 2025](https://www.kaggle.com/datasets/crainbramp/steam-dataset-2025-multi-modal-gaming-analytics)，CC BY 4.0。
- 游戏封面、游戏名称和游戏截图的权利归各自权利人所有；封面与截图的来源记录在 [`docs/image-credits.md`](docs/image-credits.md)。
- 展示页与 Valve 或 Steam 没有关联。
- 原项目的许可信息请以原仓库中的文件为准。原仓库 `LICENSE` 文件为 GNU GPL v3，README 中标注为 MIT；本展示页不对原项目代码重新授权。
