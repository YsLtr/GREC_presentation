# GREC 补充接口实测：缓存、复现性与边界覆盖

## 一、测试概况

本次补充测试于 2026 年 12 月 18 日 11:33:32 至 11:35:21（Asia/Shanghai，UTC+08:00）完成，目标仍是已部署服务 `http://172.18.20.118:5001`。测试使用 Python 的 `requests` 库直接调用 HTTP 接口，没有使用浏览器，也没有修改 `data/recommendations.json`、站点文件或服务代码。本轮只写入了 `data/additional-tests.json` 和 `docs/additional-api-tests.md` 两个文件。

本轮测试共发出 24 个 HTTP 请求，其中 `GET /api/games` 5 次、`POST /api/recommend` 9 次、`POST /api/game-details` 8 次、`OPTIONS /api/recommend` 2 次。9 次推荐请求都使用全新的 `requests.Session`，并且任意两次推荐请求之间至少间隔 1.3 秒（从上一次响应结束之后开始计时）。`/api/game-details` 端点没有触发限流，但每次调用的耗时仍按同样方法记录。所有请求都收到了 HTTP 响应，没有出现连接失败或超时。

## 二、详情缓存实测

### 2.1 测试对象

本次选择 3 个不在此前六组推荐第一页中的 appid：570（Dota 2）、730（Counter-Strike 2）和 440（Team Fortress 2）。测试前通过 `GET /api/games?q=<appid>` 逐一确认了这三个 appid 的名称，并与 `data/recommendations.json` 中六组第一页的 appid 集合核对，三者均未出现。

### 2.2 同一会话的两次调用

测试在同一个 `requests.Session` 中先对 `[570, 730, 440]` 调用一次 `POST /api/game-details`，等待 1.2 秒后再对同一组 appid 调用第二次。两次调用都返回 HTTP 200，详情条目均为 3 条，两次响应的 JSON 内容完全一致。

| 调用 | 状态 | 耗时 (ms) | 与上一次调用的间隔 |
| --- | --- | --- | --- |
| 第 1 次 | 200 | 2790.9 | — |
| 第 2 次 | 200 | 9.9 | 首次响应结束到第二次请求开始为 1.2 秒 |

以 appid 570 为例，两次响应都返回 `is_free` 为 `true`、`price` 为“免费”、`user_score_label` 为“特别好评”、`total_reviews` 为 2850896、`positive_reviews` 为 2280717、`negative_reviews` 为 570179、`user_score_percentage` 为 0.8。首次调用耗时约 2.79 秒，第二次调用仅耗时 9.9 毫秒，第二次比第一次快约 282 倍；第二次响应与首次完全一致。该结果说明首次调用需要从 Steam 获取这组 appid 的详情数据，约 1.2 秒后的第二次调用直接命中了服务端缓存。由于 A 组已经出现明确的耗时差异，任务中备用的“另一组 3 个 appid”重试没有执行。

### 2.3 跨会话确认

为了确认缓存是否只在原会话内生效，测试另开一个全新的 `requests.Session`，再次调用同一组 appid 的 `/api/game-details`。这次跨会话确认实际发送了两次相同请求，两次状态都是 200：第一次耗时 10.9 毫秒，未保存完整响应体；第二次耗时 10.1 毫秒，完整响应已保存，且与 A 组首次成功响应完全一致。该会话在请求前后都没有 Cookie，`session_cookies_after` 为空，而详情接口仍然返回了缓存中的结果。这说明该缓存位于服务端进程内、可以跨客户端会话生效，不依赖 `device_id` Cookie。

### 2.4 缓存边界说明

服务端源码中，`steam_item_cache` 定义在 `app.py` 第 89 行，`_get_steam_item_data` 的缓存读取逻辑在 `app.py` 第 302 至 341 行，缓存键为 appid。TTL 的配置为：完整获取时使用 `CACHE_EXPIRY`（`config.py` 第 4 行，值为 24 小时），未能完整获取时使用 300 秒。本次实测覆盖了数秒内的缓存复用、跨会话复用以及命中响应与首次响应的一致性；TTL 数值由 config.py 与缓存分支代码定义。

## 三、六组推荐结果复现性

测试对六组已确定的输入分别使用全新的 `requests.Session` 重新请求 `POST /api/recommend`，请求参数为 `page=1`、`per_page=12`，并将返回的 appid 顺序与 `data/recommendations.json` 中的记录逐项比较。六组均返回 HTTP 200，每组返回 12 个 appid，顺序与参考记录完全一致，`total` 和 `total_pages` 也与参考记录一致，所有组的 `mismatches` 都是空列表。

| 组 | 状态 | 耗时 (ms) | appid 顺序与参考一致 |
| --- | --- | --- | --- |
| romance | 200 | 556.4 | 是 |
| horror | 200 | 523.3 | 是 |
| management | 200 | 558.6 | 是 |
| survival | 200 | 539.5 | 是 |
| actionrpg | 200 | 542.1 | 是 |
| deckbuilder | 200 | 527.9 | 是 |

六次复现请求的耗时依次为 556.4、523.3、558.6、539.5、542.1 和 527.9 毫秒，最小值 523.3 毫秒，最大值 558.6 毫秒，平均值 541.3 毫秒，中位数 540.8 毫秒。六组的推荐 appid 顺序和分页统计都完全复现，说明在当前部署实例、相同输入和相同参数下，推荐结果能够稳定重现。参考文件 `data/recommendations.json` 在本轮测试中没有被修改。

## 四、边界请求实测

### 4.1 边界请求结果

| 编号 | 请求 | 输入 | 状态 | 耗时 (ms) | 响应要点 |
| --- | --- | --- | --- | --- | --- |
| C1 | `GET /api/games` | `q=324160` | 200 | 13.2 | 返回 1 个结果，名称为 CLANNAD |
| C2 | `GET /api/games` | `q=`（空字符串，未传 `limit`） | 200 | 389.2 | 返回 10 个结果 |
| C3 | `POST /api/recommend` | `{"games":[], "page":1, "per_page":12}` | 400 | 22.9 | `{"error":"No games provided"}` |
| C4 | `POST /api/recommend` | `{"games":[{"appid":324160}], "page":1, "per_page":12}` | 400 | 15.6 | `{"error":"Invalid game data at index 0: 'weight'"}` |
| C5 | `POST /api/recommend` | 两个输入 appid 的 `weight` 均为 0 | 500 | 40.7 | `{"error":"np.int64(-1)"}` |
| C6 | `POST /api/game-details` | `{"appids":[]}` | 400 | 14.7 | `{"error":"No appids provided"}` |
| C7 | `OPTIONS /api/recommend` | `Origin: http://example.test`，`Access-Control-Request-Method: POST` | 200 | 8.3 | 响应体为空，CORS 响应头见 4.3 节 |
| C8 | `OPTIONS /api/recommend` | 在 C7 基础上增加 `Access-Control-Request-Headers: content-type` | 200 | 24.1 | 响应体为空，`Access-Control-Allow-Headers` 为 `content-type` |
| C9 | `POST /api/game-details`（同一会话连续 3 次） | `{"appids":[570,730]}` | 200、200、200 | 6.1、11.2、8.7 | 三次都返回两条详情，没有出现 429 |

### 4.2 空查询与参数错误

`GET /api/games?q=324160` 返回 HTTP 200，响应中只有一个游戏，appid 为 324160，名称为 CLANNAD，封面字段也一并返回。`GET /api/games?q=` 返回 HTTP 200，响应中有 10 个游戏，名称依次为 Counter-Strike、Team Fortress Classic、Day of Defeat、Deathmatch Classic、Half-Life: Opposing Force、Ricochet、Half-Life、Counter-Strike: Condition Zero、Half-Life: Blue Shift 和 Half-Life 2: Demo。由于请求没有传入 `limit`，空查询走的是默认 `limit=10` 的路径。

`POST /api/recommend` 在 `games` 为空数组时返回 HTTP 400，响应体为 `{"error":"No games provided"}`；当游戏对象缺少 `weight` 字段时返回 HTTP 400，响应体为 `{"error":"Invalid game data at index 0: 'weight'"}`。后者的响应直接包含了 Python 的 `KeyError` 文本 `'weight'`，属于把内部异常文本返回给客户端的实际表现。`POST /api/game-details` 在 `appids` 为空数组时返回 HTTP 400，响应体为 `{"error":"No appids provided"}`。

### 4.3 CORS 预检

只带 `Origin` 和 `Access-Control-Request-Method` 的预检请求返回 HTTP 200，响应体为空，响应头包含 `Access-Control-Allow-Origin: http://example.test`、`Access-Control-Allow-Methods: GET, OPTIONS, POST`、`Allow: POST, HEAD, GET, OPTIONS` 和 `Content-Type: text/html; charset=utf-8`。该响应没有返回 `Access-Control-Allow-Headers`，因为预检请求本身没有声明 `Access-Control-Request-Headers`。追加 `Access-Control-Request-Headers: content-type` 后，预检仍返回 HTTP 200，并新增 `Access-Control-Allow-Headers: content-type`，可以满足浏览器发送 JSON POST 前的预检要求。此前 C1 至 C6 中普通 GET 和 POST 响应的 `Access-Control-Allow-Origin` 为 `*`，而预检响应回显了请求的 `Origin`。

### 4.4 权重全 0 的 500 响应

当两个输入游戏 `324160` 和 `1144400` 的 `weight` 都为 0 时，推荐请求在 40.7 毫秒后返回 HTTP 500，响应体为 `{"error":"np.int64(-1)"}`，原始响应文本中不包含 NaN 字样。该响应不是 429，也不是 400，而是一次真实的服务端异常；按照任务要求，测试没有修改服务，也没有重试改变输入。

结合当前源码，`recommendation_system.py` 第 155 行和第 287 行都执行 `weights = weights / np.sum(weights)`，当权重全为 0 时会除以 0 并产生 NaN；查询向量异常后，FAISS 查询返回 -1 索引，协同推荐路径第 318 行再用该索引查字典 `self.vector_index_to_gameid` 时触发异常，响应中的 `np.int64(-1)` 与该路径一致。HTTP 500 状态码和 `{"error":"np.int64(-1)"}` 响应体是本次实测值。

### 4.5 连续详情请求

在同一个全新 `requests.Session` 中，不等待地对 `[570, 730]` 连续调用 3 次 `POST /api/game-details`，三次都返回 HTTP 200，耗时依次为 6.1、11.2 和 8.7 毫秒，没有出现 429。三次请求的 `session_cookies_after` 都是空对象，说明详情接口没有下发 `device_id` Cookie，也没有触发按设备计数的限流检查。该行为验证了详情接口未被限流装饰器拦截；这也与 `app.py` 中 `/api/game-details` 路由没有使用 `check_request_status` 装饰器的实现一致。

## 五、请求计数与耗时汇总

本轮共发出 24 个请求，按端点统计为：`GET /api/games` 5 次、`POST /api/recommend` 9 次、`POST /api/game-details` 8 次、`OPTIONS /api/recommend` 2 次。24 次请求中包括两次内容相同的跨会话缓存确认请求（10.9 毫秒与 10.1 毫秒，前者未保存响应体、后者保存了完整响应），其余请求都对应 `data/additional-tests.json` 中明确记录的成功或失败条目。

关键耗时汇总如下：缓存首次调用 2790.9 毫秒、同会话第二次 9.9 毫秒、跨会话命中 10.9 毫秒和 10.1 毫秒；六组复现请求 523.3 至 558.6 毫秒，平均 541.3 毫秒；边界请求耗时在 8.3 至 389.2 毫秒之间，其中 HTTP 500 的权重全 0 请求耗时 40.7 毫秒；连续 3 次详情请求耗时 6.1、11.2 和 8.7 毫秒。所有耗时均为客户端 `time.perf_counter()` 测得的完整 HTTP 往返时间，包含服务端计算与传输时间。

## 六、结论与发现

1. 详情缓存得到实测确认。对不在六组第一页中的 570、730、440 三个 appid，首次 `POST /api/game-details` 耗时 2790.9 毫秒，约 1.2 秒后的第二次调用只耗时 9.9 毫秒，且两次响应完全一致；全新会话再次调用也仅耗时 10.1 毫秒并返回相同内容。因此，服务端确实对 Steam 详情数据做了缓存，且缓存跨会话生效。
2. 六组推荐结果完全可复现。六组分别用全新会话重新请求 `page=1`、`per_page=12`，返回的 12 个 appid 顺序与 `data/recommendations.json` 完全一致，六组的 `total` 和 `total_pages` 也一致，没有出现任何错位。
3. 边界请求的真实状态码如下：`GET /api/games?q=324160` 返回 200 且只返回 CLANNAD；空 `q` 返回 200 和默认 10 条结果；空 `games` 返回 400 和 `No games provided`；缺少 `weight` 返回 400 和 `Invalid game data at index 0: 'weight'`；空 `appids` 返回 400 和 `No appids provided`；CORS 预检返回 200，并支持 `Content-Type` 请求头。
4. 边界实测覆盖到一个服务端校验缺陷：两个输入权重都为 0 时，`POST /api/recommend` 返回 HTTP 500 和 `{"error":"np.int64(-1)"}`，而不是可读的 400 校验错误。建议在权重归一化前校验权重非负、有限且总和大于 0；对这类请求返回明确的 400 错误。
5. `/api/game-details` 端点没有触发限流。同一会话不等待地连续调用 3 次都返回 200，且没有下发 `device_id` Cookie；这与推荐接口每会话每 1 秒最多 1 次、5 秒最多 10 次的限制形成对照。
6. 缓存 TTL 的 24 小时与 300 秒由 config.py 和缓存分支代码定义。权重全 0 请求的 HTTP 500 与 `{"error":"np.int64(-1)"}` 响应体已经实测记录。

## 七、文件说明

本轮结果保存在 `data/additional-tests.json`，其中包含 `captured_at`、`finished_at`、`base_url`、`reference_file`、`method`、`cache`、`reproducibility`、`boundaries`、`consecutive_details`、`latency_summary` 和 `conclusions` 等字段，以及每个请求的输入、状态码、耗时、响应体或响应要点。`data/recommendations.json` 保持原样，未被修改；本轮没有新增 `data/raw/` 文件。本说明文档保存在 `docs/additional-api-tests.md`。
