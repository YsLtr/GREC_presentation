# GREC 展示页自检记录

## 环境

- 日期：2026-12-18（Asia/Shanghai）
- 展示页本地地址：`http://127.0.0.1:8091/`
- 页面源码：当前仓库 `index.html`
- 浏览器：Chrome，通过 `agent-browser-cli` 驱动
- 移动端模拟：CDP 设备指标覆盖，视口 390×844、375×812、320×700，DPR 2
- 可访问性工具：axe-core 4.10.2（测试时注入；不随展示页分发）
- 静态检查：`python3 scripts/check_site.py`

## 结果摘要

| 测试项 | 结果 |
| --- | --- |
| 六个样本标签切换 | 全部通过；每次仅一个面板可见 |
| 六个静态快照内容 | 每个含 12 张卡片、12 张本地封面、1 条静态提示条；破损封面 0 |
| 标签键盘操作 | ArrowRight 将焦点与选中项从恋爱冒险切到恐怖合作 |
| hero 封面跳转 | 点击经营模拟封面后选中项与面板切换，页面滚动到 `#live-test` |
| 章节导航 | 滚动到性能章节后导航项 `#performance` 获得 `aria-current="location"` |
| 图库筛选 | 全部 10、桌面结果 6、移动端 2、交互与长页 2；aria-pressed 与 live region 同步 |
| 灯箱（桌面与移动端） | 打开、图片加载、标题/说明/计数、ArrowRight 切换、Escape 关闭、按钮关闭与焦点返回均通过 |
| 移动端灯箱适配 | 390×844 下对话框 374×474，图片 353×236，完整位于视口内 |
| 移动端宽度 | 390、375、320 px 下页面无横向滚动；768、1024、1440 px 同样无页面级横向溢出 |
| 首屏字体 | Noto Sans SC、Barlow Condensed 500/600、JetBrains Mono 均为 loaded |
| 图库懒加载 | 滚动到图库后 10/10 张图片加载完成，破损图片 0 |
| 控制台错误 | 0 |
| 首次加载外部资源 | 0；所有 CSS、JS、字体、封面与截图都来自本地 |
| axe-core（主页面，1440×960） | 违规 0 |
| axe-core（主页面，390×844） | 违规 0 |
| axe-core（六个内嵌快照） | 均违规 0 |
| 静态引用与数据一致性 | 449 项检查通过 |
| 部署 API 验证 | 全部通过；权重全 0 返回 HTTP 500 已作为现行边界记录 |

## 页面交互实测明细

1. 页面加载后默认选中“恋爱冒险”，只渲染对应的结果面板；其余五个 iframe 使用 `data-src` 延迟加载。
2. 依次点击六个标签，每个标签的 `aria-selected` 变为 true，其余为 false；进入的面板各加载 12 条结果。
3. 对标签列表执行 ArrowRight 后，焦点从 `tab-romance` 移到 `tab-horror`，选中面板同步切换。
4. 点击 hero 中的 Two Point Campus 封面（经营模拟），经营模拟面板被激活，`#live-test` 滚动到视口顶部，导航高亮位置更新。
5. 滚动到图库后使用筛选按钮切换四组条件，可见卡片数量和 live region 文本与筛选项一致。
6. 灯箱打开后焦点落在关闭按钮；按 ArrowRight 后标题从“恋爱冒险结果页”切到“恐怖合作结果页”，计数从 `1 / 10` 变为 `2 / 10`；关闭后焦点返回触发它的链接。
7. 移动端打开灯箱时，图片、关闭按钮与前后切换按钮都在视口内；关闭后页面滚动锁定状态被清除。
8. 桌面灯箱按 Escape 后关闭，焦点返回触发它的截图链接，页面滚动锁定状态在 close 事件完成后清除。

## 可访问性处理

- 主页面：单一 h1、顺序标题、跳转链接、带标签的 tablist/tabpanel、带名称的 iframe、原生 dialog、44 px 触控目标、可见焦点样式、`prefers-reduced-motion` 降级。
- 内嵌快照：脚本全部移除；搜索与权重控件禁用；增加 `role="main"`、静态提示条 region、搜索框与权重滑块的可访问名称；移除按钮有包含游戏名的名称；评分徽章与评论数对比度提高到 WCAG AA；关于区的内联链接加上下划线；滑块值按页面标签同步。
- 测试前隐藏浏览器自动化扩展和翻译扩展注入的悬浮层。它们不属于站点代码，也不随站点分发。

## 可复现命令

```bash
# 站点静态检查
python3 scripts/check_site.py

# 部署实例实测（需要 requests；会访问已部署服务）
python3 -m pip install -r requirements-dev.txt
python3 scripts/verify_deployment.py
```

部署 API 的首轮原始数据与补充数据分别见 `docs/data-test-notes.md` 和 `docs/additional-api-tests.md`。
