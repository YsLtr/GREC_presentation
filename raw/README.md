# 浏览器抓取原始文件

本目录保存从内部部署实例（不对外开放）采集原始页面状态时得到的截图与 DOM。

原始记录与采集元数据中的部署地址使用 `deployment-host` 占位符。

- `*-desktop.png`：六个类别在 1440×960 视口下的页面截图。
- `mobile-top.png`、`mobile-results.png`：390×844 视口、DPR 2 的移动端截图。
- `search-desktop.png`：输入 `Hollow` 后搜索下拉的截图。
- `survival-full.png`：生存建造样本的整页截图。
- `dom_*.html`、`dom_*.json`：由浏览器导出的页面 DOM 与采集元数据，`embeds/` 中的静态快照由这些文件生成。

这些文件是原始证据。DOM 中可能带有浏览器扩展注入的节点；生成 `embeds/` 时已移除脚本、扩展节点和扩展样式，并重新绑定本地封面、禁用非功能控件、设置无障碍属性与静态提示条。

对应的优化后资源在 `assets/img/screens/`，数据清单在 `data/screenshots-manifest.json`。
