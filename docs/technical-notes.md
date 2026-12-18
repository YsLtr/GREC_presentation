# GREC 技术细节与源码依据

本文是展示页技术内容的详细来源笔记。文中的“文件名:行号”引用指向 /home/ysltr/builds/GREC 仓库中的当前文件。代码版本为 commit f888880，前端页面显示的版本为 v2.7。本文整理源码与数据集文档中的事实；接口实测结果记录在 `docs/data-test-notes.md` 与 `docs/additional-api-tests.md`。

## 0. 事实摘要

GREC 是一个基于向量嵌入与评论嵌入的游戏推荐系统。后端使用 Flask 提供 HTTP 接口和静态页面，向量检索使用 faiss-cpu，表格数据使用 pandas 读取，Steam 价格与评价使用 requests 获取（requirements.txt:1-5）。前端是单页文件 front/game_recommender.html，页面显示的版本为 v2.7（front/game_recommender.html:623）。

推荐流程同时启用内容相似度与评论向量相似度。config.py 把内容权重设为 0.3，把评论权重设为 0.7（config.py:7-8, 11-12）。app.py 在调用混合推荐时显式传入这两个值（app.py:384-385, 404-408）。重排阶段使用评论数量和用户评分，两个系数都为 0.5（config.py:19-20）。当前代码在重排时读取的用户评分初值为 0.0，具体原因见第 1.5 节。

| 项目 | 事实 | 依据 |
| --- | --- | --- |
| 运行入口 | 应用入口为 app.py，Flask 以 threaded=True 启动，默认监听 0.0.0.0:5000，可用 GREC_HOST 与 GREC_PORT 覆盖。 | app.py:592-597 |
| 推荐通道 | 内容通道计算游戏嵌入相似度，评论通道计算评论嵌入相似度，配置中的融合权重为 0.3 与 0.7。 | config.py:11-12；recommendation_system.py:424-436 |
| 索引 | 两种索引都在 config.py 中指定为 HNSW，连接数 M 为 16，efConstruction 为 64，efSearch 为 32。 | config.py:14-16；vector_index.py:19-24 |
| 缓存 | Steam 单项缓存完整数据保存 24 小时，不完整数据保存 300 秒。 | config.py:4；app.py:336-342 |
| 前端 | 页面通过 CDN 加载 jQuery 3.6.0，搜索防抖为 500 ms，每页 12 条，并使用无限滚动。 | front/game_recommender.html:646, 651-686, 786, 855-868 |
| 数据集 | 分析报告列出 239,664 个应用、1,048,148 条评论、1024 维 BGE-M3、11.621 GB 与 CC BY 4.0。 | meta_data/Steam游戏数据集分析报告.md:8-9, 16-18, 206 |

## 1. 推荐流程

### 1.1 输入与权重归一化

一次推荐请求由 /api/recommend 接收。接口从 JSON 中读取 games、page 与 per_page，page 的默认值为 1，per_page 的默认值为 10（app.py:379-382）。当 games 为空时，接口返回 400（app.py:387-388）。接口要求每个游戏对象同时包含 appid 与 weight，缺少字段时返回 400 并给出出错下标（app.py:390-401）。

前端在用户点击搜索结果后把游戏加入已选列表，并为新游戏设置默认权重 50。权重滑块的范围为 0 到 100，页面显示百分比（front/game_recommender.html:690-702, 720-721）。页面在提交推荐请求前把权重除以 100，因此接口收到的是 0 到 1 之间的数值（front/game_recommender.html:780-787）。

内容通道与评论通道在计算查询向量前都会对权重做归一化。两个通道都以权重数组除以权重总和的方式完成归一化（recommendation_system.py:148-155, 280-287）。调用方没有提供 weights 时，两个通道都把每个游戏的权重设为 1.0（recommendation_system.py:148-149, 280-281）。代码没有在归一化前检查权重总和，所有游戏权重都为 0 时会出现除以 0 的情况（recommendation_system.py:154-155, 286-287）。

### 1.2 内容通道

内容通道用游戏嵌入向量构造查询向量。函数先创建长度为 1024 的全零向量，再为每个有效 appid 取出嵌入向量，按权重累加到查询向量中（recommendation_system.py:157-165）。如果输入游戏都没有有效嵌入，函数返回字符串错误（recommendation_system.py:167-168）。有效嵌入通过 DataLoader 的 app_id_to_embedding 字典取得（data_loader.py:275-281）。

向量索引在检索前会检查查询向量是否为 None、是否为 NumPy 数组、维度是否等于 1024，以及索引是否已经构建（vector_index.py:39-56）。索引会把查询向量做 L2 归一化（vector_index.py:58-59）。索引在构建时也把库内向量做 L2 归一化，因此 FAISS 返回的内积距离就是余弦相似度（vector_index.py:14-16, 61-70）。

内容通道的候选数量由 k 决定。函数按 search_k 为 k 乘 2 再加输入游戏数量的方式检索，并把返回结果限制在 k 乘 2 以内（recommendation_system.py:170-176, 208-210）。应用调用混合推荐时把最终 k 设为 100，融合函数又把内容通道的 k 设为 200（app.py:404；recommendation_system.py:367）。因此内容通道会检索 400 加输入数量个向量，最多返回 400 个候选。内容通道在返回结果时不排除输入游戏，排除动作由融合函数执行（recommendation_system.py:174-213, 442-444）。

内容通道为每个候选从 applications_df 读取游戏信息，并读取分类映射 user_score 字段（recommendation_system.py:181-206）。

### 1.3 评论通道

评论通道以评论嵌入向量计算相似度。DataLoader 在加载阶段为每个 appid 收集所有评论向量的索引，并把这些向量保存到 appid_to_review_vectors 字典（data_loader.py:230-246）。推荐系统初始化时为每个具有评论向量的游戏计算平均评论向量，再用这些平均向量构建评论索引（recommendation_system.py:87-103）。

评论通道的查询向量由输入游戏的评论向量加权得到。函数对每个目标游戏先计算其评论向量的平均向量，再乘以权重并加入列表（recommendation_system.py:289-297）。函数随后对列表再取一次平均，得到最终查询向量（recommendation_system.py:303-304）。向量索引在检索时会对查询向量做 L2 归一化，因此这次额外的平均只改变查询向量的长度，不改变余弦相似度的排序（vector_index.py:58-63）。

评论通道以 k 加 10 的数量检索评论索引，并最多返回 k 个候选（recommendation_system.py:309-343）。应用把融合阶段的 k 设为 100，融合函数把评论通道的 k 设为 200，因此评论搜索会检索 210 个向量，最多返回 200 个候选（app.py:404；recommendation_system.py:397, 312, 339-341）。当所有输入游戏都没有评论向量时，评论通道返回空列表（recommendation_system.py:299-301）。

评论通道的候选结果固定把 user_score_label 设为“评价不足”，把 user_score_percentage 设为 0.0（recommendation_system.py:335-336）。该通道用评论嵌入的最近邻描述游戏之间的语义接近程度，它没有读取用户与物品的交互矩阵（recommendation_system.py:271-343）。

### 1.4 融合、排除与截断

融合函数按 appid 合并两个通道的候选。内容候选先写入结果字典，评论候选随后写入同一字典；只在一个通道出现的候选把另一个通道的相似度记为 0.0（recommendation_system.py:362-418）。融合函数在计算前把权重按总和归一化，并在总和为 0 时使用 config.py 的 GAME_WEIGHT 与 REVIEW_WEIGHT（recommendation_system.py:347-356）。两个权重随后被限制在 0 到 1 之间（recommendation_system.py:358-360）。

两个通道都启用时，融合相似度的计算公式为：similarity = 0.3 × content_similarity + 0.7 × collaborative_similarity（config.py:11-12；app.py:384-385, 404-408；recommendation_system.py:428-430）。只启用内容通道时，代码直接使用 content_similarity；只启用评论通道时，代码直接使用 collaborative_similarity（recommendation_system.py:431-436）。两个通道都禁用时，融合函数返回错误，而初始化函数也会在启动时拒绝两个开关同时为 false 的配置（recommendation_system.py:27-28, 420-422）。

融合函数每次都会从两路候选构造字典，然后按 similarity 降序排序（recommendation_system.py:438-440）。融合函数在排序之后排除输入游戏，再截取前 k 个结果（recommendation_system.py:442-447）。应用传入的 k 为 100，因此最终候选列表最多包含 100 条（app.py:404）。融合函数最后调用重排函数（recommendation_system.py:449-450）。

由于缺失通道按 0.0 记录，只被一个通道命中的候选会按该通道的权重折减融合相似度。输入游戏在通道检索时没有被排除，它们只在融合阶段被删除（recommendation_system.py:376-444）。

### 1.5 重排

重排函数逐个读取候选的评论数量。评论数量由 get_game_by_appid 返回的应用行中的 recommendations_total 字段取得（recommendation_system.py:234-239）。重排函数同时读取候选的 user_score_percentage，把它作为用户评分（recommendation_system.py:454-470）。

重排公式把评论数量做对数归一化后加入相似度。代码用 log(review_count + 1) 除以 log(max_review_count + 1) 得到 comment_weight，再以 similarity × (1 + 0.5 × comment_weight + 0.5 × user_score_weight) 计算 weighted_score（recommendation_system.py:241-269）。review_count 为 None 或 NaN 时，评论数量权重取 0；applications_df 为空时最大评论数取 1；最大评论数为 0 时评论数量权重取 0（recommendation_system.py:247-256）。user_score 为 None 或 NaN 时，用户评分权重取 0（recommendation_system.py:259-263）。

当前代码在重排时还没有可用的用户评分。DataLoader 把 appid_to_user_score 初始化为空字典（data_loader.py:339-340）。推荐代码只在内容通道中读取该字典，读取不到时返回 positive_rate 为 0.0 的默认值（recommendation_system.py:188-192）。评论通道始终返回 0.0，而重排函数从 user_score_percentage 读取用户评分（recommendation_system.py:335-336, 462-469）。仓库中没有在重排前写入 appid_to_user_score 的路径，因此当前 weighted_score 中的用户评分项为 0。

重排函数把 weighted_score 写回候选字典并降序排序（recommendation_system.py:466-473）。

## 2. 数据读取方式

### 2.1 数据目录与文件

DataLoader 从 data_dir 读取应用表、嵌入向量、嵌入映射和分类数据。app.py 把 data_dir 设为 app.py 所在目录下的 steam_dataset_2025，数据集不在仓库内，因为该目录被 .gitignore 排除（app.py:358-359；.gitignore:10）。

| 文件 | 内容与读取方式 | 依据 |
| --- | --- | --- |
| applications.csv | DataLoader 用 pandas.read_csv 读取应用基础表，后续代码从表中取 name、header_image、recommendations_total 等字段。 | data_loader.py:24-29；app.py:544-551；recommendation_system.py:234-239 |
| applications_embeddings.npy | 代码把该文件当作连续的 float32 原始数据，用 np.fromfile 读取，再按 1024 列重排。 | data_loader.py:38-48 |
| reviews_embeddings.npy | 代码用同样的 np.fromfile 方式读取评论向量，再按 1024 列重排。 | data_loader.py:62-73 |
| applications_embedding_map.csv | 代码读取 appid 与 vector_index 两列，构建 appid 到向量下标的双向映射和 appid 到向量的字典。 | data_loader.py:198-213 |
| reviews_embedding_map.csv | 代码读取 recommendationid 与 vector_index 两列，构建评论 ID 到向量下标的映射。 | data_loader.py:216-222 |
| reviews.csv | 代码只用 usecols 读取 recommendationid 与 appid 两列，用于构建评论到 appid 的映射。 | data_loader.py:224-228 |
| genres.csv 与 application_genres.csv | 代码用 pandas 读取两张表，按 genre_id 与 id 合并后按 appid 分组，收集分类名称。 | data_loader.py:290-310 |
| mappings/embedding_mappings.pkl | 该文件保存应用与评论的嵌入映射，DataLoader 在存在该文件时用 pickle.load 读取。 | data_loader.py:133-169 |
| mappings/genres_mappings.pkl | 该文件保存 appid 到分类名称的映射，DataLoader 在存在该文件时用 pickle.load 读取。 | data_loader.py:171-185, 312-321 |

分析报告给出该数据集的规模。数据集包含 239,664 条应用记录和 1,048,148 条评论（meta_data/Steam游戏数据集分析报告.md:26-28, 69-71）。应用嵌入包含 239,664 个 1024 维 BGE-M3 向量，评论嵌入包含 100 万条以上评论的 1024 维向量（meta_data/Steam游戏数据集分析报告.md:81-95, 17, 206）。代码会完整读取应用嵌入与评论嵌入，单条 1024 维 float32 向量占 4096 字节（data_loader.py:40, 65；meta_data/Steam游戏数据集分析报告.md:206）。

### 2.2 嵌入读取、校验与归一化

嵌入加载由 load_embeddings 完成。函数把 expected_dim 设为 1024，用 np.fromfile 读取原始 float32 数组，然后检查数组长度是否能被 1024 整除（data_loader.py:31-48, 62-73）。代码根据数组长度除以 1024 得到向量数量，并把数组重排为二维形状（data_loader.py:47-48, 72-73）。文件扩展名是 .npy，但读取方式没有调用 np.load，它把文件按无头的连续 float32 数据处理（data_loader.py:38-48, 63-73）。

加载器在重排后调用 _validate_embeddings 检查向量。这项检查核对维度必须为 1024、数组不能包含 NaN、数组不能包含 Inf、向量不能是零向量（data_loader.py:88-109）。加载器随后检查所有向量的 L2 范数是否接近 1.0，判断使用 np.allclose 且绝对容差为 0.01（data_loader.py:53-59, 78-84）。如果范数不满足条件，加载器把每个向量除以其范数，完成归一化（data_loader.py:57-58, 82-83）。

load_embeddings 接受 load_app_embeddings 与 load_review_embeddings 两个开关。推荐系统初始化时把这两个开关分别绑定到内容通道与评论通道的配置（recommendation_system.py:35-40）。因此只启用一个通道时，另一个通道的嵌入文件不会被读取（data_loader.py:37, 62）。

### 2.3 映射 CSV 与 pickle 缓存

DataLoader 生成应用映射时读取 applications_embedding_map.csv。代码用 dict 与 zip 建立 appid 到 vector_index 的映射和反向映射，再用逐行循环把每个 appid 对应的向量写入 app_id_to_embedding（data_loader.py:203-211）。评论映射分三步生成。代码读取 reviews_embedding_map.csv 建立 recommendationid 到 vector_index 的映射，读取 reviews.csv 建立 recommendationid 到 appid 的映射，再把每个 appid 的评论向量下标收集成列表（data_loader.py:216-238）。代码最后把每个 appid 的评论向量下标转换成向量数组（data_loader.py:240-246）。

映射会写入进程外的 pickle 文件。save_embedding_mappings 把应用映射字段写入 embedding_mappings 字典，把评论映射字段也写入同一字典，然后用 pickle.dump 写入 mappings/embedding_mappings.pkl（data_loader.py:111-136）。load_mappings 在文件存在时用 pickle.load 读取，并按开关取出应用字段与评论字段（data_loader.py:138-169）。load_embedding_maps 先调用 load_mappings，它在读取成功后直接返回，不会再次读取 CSV（data_loader.py:187-191）。文件不存在时，load_embedding_maps 才从 CSV 构建映射，并在末尾调用 save_embedding_mappings（data_loader.py:196-249）。

分类映射使用单独的文件。load_genres_data 在 genres_mappings.pkl 存在时直接返回 appid_to_genres（data_loader.py:283-287）。文件不存在时，代码读取 genres.csv 与 application_genres.csv，用 merge 按 genre_id 与 id 合并，再按 appid 分组取出 name 列（data_loader.py:290-310）。代码随后把 appid_to_genres 写入 genres_mappings.pkl（data_loader.py:312-321）。

DataLoader 的 initialize 依次加载应用表、嵌入、嵌入映射和分类映射（data_loader.py:348-356）。推荐系统的 initialize 会选择性地执行这些加载，并在之后构建索引（recommendation_system.py:35-40, 42-135）。

### 2.4 索引构建与加载

推荐系统把索引目录设为 data_dir 下的 indices，并在不存在时创建该目录（recommendation_system.py:30-32）。内容索引与评论索引的文件名由 config.py 的索引类型决定。config.py 把 CONTENT_INDEX_TYPE 与 COLLABORATIVE_INDEX_TYPE 都设为 HNSW，代码把它们转成小写并生成 content_hnsw.index 与 collaborative_hnsw.index（config.py:14-16；recommendation_system.py:44-48, 106-110）。

内容索引的加载过程如下。推荐系统尝试用 VectorIndex.load_index 加载内容索引，并把 app_embeddings 作为向量数据传入（recommendation_system.py:50-55）。加载后代码检查索引类型是否与配置一致（recommendation_system.py:57-64）。加载失败或类型不一致时，代码调用 build_index 重建索引，再调用 save_index 保存（recommendation_system.py:66-75）。VectorIndex.load_index 用 faiss.read_index 读取索引文件，并通过 isinstance 判断索引是 HNSW 还是 FLAT（vector_index.py:89-116）。

向量索引的构建与查询都依赖 L2 归一化。build_index 在加入索引前对整批向量做 L2 归一化（vector_index.py:14-16）。build_index 在 HNSW 分支使用 faiss.IndexHNSWFlat，连接数为 16，距离类型为 faiss.METRIC_INNER_PRODUCT，并把 efConstruction 设为 64、efSearch 设为 32（vector_index.py:19-24）。build_index 在 FLAT 分支使用 faiss.IndexFlatIP（vector_index.py:26-30）。search 在查询前检查维度并归一化查询向量（vector_index.py:35-59）。save_index 保存 FAISS 索引文件和同名的 _vectors.npy 向量文件（vector_index.py:74-87）。

评论索引的加载与内容索引遵循相同流程，但向量数据由代码在启动时重新计算。推荐系统先为每个游戏计算平均评论向量，并建立 gameid 到向量下标的映射（recommendation_system.py:87-103）。随后它把 game_embeddings 传入 load_index，加载失败时调用 build_index 并保存（recommendation_system.py:112-135）。评论索引只在 appid_to_review_vectors 非空时构建（recommendation_system.py:87）。

### 2.5 评论向量聚合

评论向量聚合分为加载与索引构建两步。DataLoader 先把同一 appid 下的所有评论向量下标收集到 appid_to_review_indices，再把对应向量组成数组写入 appid_to_review_vectors（data_loader.py:230-246）。推荐系统初始化时对每个游戏的评论向量数组调用 np.mean，计算该游戏的平均评论向量（recommendation_system.py:92-99）。推荐系统把这些平均向量放入列表，再用列表顺序建立 gameid_to_vector_index 与 vector_index_to_gameid（recommendation_system.py:99-103）。

评论向量在加载时已经做过 L2 归一化（data_loader.py:78-84）。平均评论向量在加入索引前还会在 build_index 中再次做 L2 归一化（recommendation_system.py:130；vector_index.py:14-16）。评论查询也由平均评论向量组成，并会在 search 中再次归一化（recommendation_system.py:294-304；vector_index.py:58-59）。因此，评论通道的最终检索仍然是在归一化向量上计算内积（vector_index.py:61-70）。

## 3. 前后端对接

### 3.1 服务、跨域与页面

Flask 应用把 front 目录设为静态目录，静态路径映射到根路径（app.py:355）。根路径和 /game_recommender.html 都返回 front/game_recommender.html（app.py:577-585）。/favicon.ico 返回 front/favicon.ico（app.py:587-590）。CORS 允许任意来源，允许的方法为 GET、POST、OPTIONS，允许的请求头为 Content-Type（app.py:356）。

页面通过 https://code.jquery.com/jquery-3.6.0.min.js 加载 jQuery 3.6.0（front/game_recommender.html:646）。页面显示的版本为 v2.7（front/game_recommender.html:623）。

### 3.2 接口清单

| 接口 | 输入与输出 | 限流 | 依据 |
| --- | --- | --- | --- |
| GET /api/games | 接口读取 q 与 limit，q 默认空字符串，limit 默认 10；它返回 games 数组，每个元素包含 appid、name 与 cover。 | 该接口没有限流装饰器。 | app.py:515-558 |
| POST /api/recommend | 接口读取 games、page 与 per_page；它返回 recommendations、total、page、per_page 与 total_pages。 | 该接口挂有 check_request_status 装饰器。 | app.py:374-468 |
| POST /api/game-details | 接口读取 appids 数组；它返回 details 字典，字典包含价格、是否免费、评价标签、好评率与评论数。 | 该接口没有限流装饰器。 | app.py:476-513 |
| GET /api/price | 接口读取 appid 并校验为数字；它返回 price、currency 与 is_free。 | 该接口没有限流装饰器。 | app.py:560-575 |

/api/price 存在于后端，但当前前端没有调用这个接口（front/game_recommender.html:646-1031；app.py:560-575）。前端补充价格与评价时使用 /api/game-details（front/game_recommender.html:980-984）。

### 3.3 搜索

前端在搜索框的输入事件上设置 500 ms 防抖。输入事件会先清除上一次的定时器，再设置新的定时器；查询为空时，页面清空搜索结果并返回（front/game_recommender.html:651-665）。定时器到期后，前端向 /api/games 发送 GET 请求，并传入 q 与 limit 为 10 的参数（front/game_recommender.html:665-670）。

后端搜索接口只做名称匹配与 appid 精确匹配，不调用向量检索（app.py:519-540）。接口把 q 转为小写（app.py:519）。q 为纯数字时，接口优先在 appid 列上做精确匹配；没有匹配时，接口改为在 name_lower 列上做子串匹配（app.py:525-534）。q 不是纯数字时，接口直接在 name_lower 列上做子串匹配（app.py:535-537）。接口按 appid 升序排序并截取 limit 条（app.py:539-540）。返回结果中的 cover 优先使用数据集中的 header_image，缺失时拼接头图 URL（app.py:544-552）。

name_lower 是启动时预计算的小写名称列。应用在创建列之前把 name 列的 NaN 填为空字符串，再生成小写列（app.py:366-372）。名称匹配依赖 pandas 的全表字符串操作，当前代码没有为名称建立单独的检索索引（app.py:534-540）。

### 3.4 推荐与分页

前端在用户点击“获取推荐”后先检查已选游戏列表，然后重置页码、加载状态和结果网格（front/game_recommender.html:758-777）。前端构造的请求体包含 games、page 与 per_page。games 中每个元素只有 appid 与换算后的权重，page 为 1，per_page 为 12（front/game_recommender.html:780-787）。

后端在收到请求后调用融合推荐，k 为 100（app.py:403-408）。接口按 start 为 (page - 1) × per_page、end 为 start + per_page 计算切片（app.py:414-417）。响应中的 total 是完整推荐列表长度，total_pages 由 total 与 per_page 计算得到（app.py:462-468）。前端根据 page 与 total_pages 判断是否还有更多结果（front/game_recommender.html:813-819）。应用把候选上限设为 100，每页 12 条，因此在候选达到上限时最多返回 9 页（app.py:404, 467；front/game_recommender.html:786）。

推荐接口在返回前把结果转换成固定字段，包含 appid、name、similarity、short_description、cover、release_date、genres 与价格和评价的占位字段（app.py:436-452）。这些字段由后续的详情请求补充（app.py:476-509）。

### 3.5 无限滚动

前端用 currentPage、isLoading、hasMore 与 currentRequestData 四个变量维护滚动状态（front/game_recommender.html:751-755）。请求成功时，前端把 hasMore 设为 response.page 小于 response.total_pages，并把 currentPage 设为 response.page 加 1（front/game_recommender.html:813-825）。滚动事件在 isLoading 为 true、hasMore 为 false 或 currentRequestData 为空时直接返回（front/game_recommender.html:856-857）。当滚动位置加窗口高度大于等于文档高度减 200 时，前端把 currentRequestData.page 设为 currentPage 并调用加载函数（front/game_recommender.html:859-867）。

加载函数在开始请求时把 isLoading 设为 true，并在页面大于 1 时显示“加载更多...”（front/game_recommender.html:794-800）。请求成功后，前端把返回的卡片追加到瀑布流网格，并调用异步详情函数（front/game_recommender.html:956-966）。没有更多数据时，页面显示“已加载全部推荐”（front/game_recommender.html:816-819, 638-640）。

### 3.6 异步补充价格与评价

推荐接口只返回基础信息，价格与评价通过异步请求补充（app.py:435-451）。页面渲染卡片后，会为每条推荐单独发送一个 /api/game-details 请求（front/game_recommender.html:965-1005）。每个请求的 appids 数组只包含一个 appid（front/game_recommender.html:980-984）。

后端详情接口支持一次传入多个 appid。接口遍历 appids，对每个 appid 调用 get_steam_price 与 get_steam_reviews_score，然后把结果写入 details 字典（app.py:487-504）。两个函数都从同一个单项缓存读取数据（app.py:302-352）。接口返回的字段包括 price、is_free、user_score_label、user_score_percentage、total_reviews、positive_reviews 与 negative_reviews（app.py:496-504）。某个 appid 处理失败时，接口记录错误并继续处理后续 appid（app.py:505-507）。

前端收到详情后更新卡片。页面用返回的 is_free 更新价格样式，用 price 更新价格文本，用 user_score_label 更新评价标签，用 total_reviews 更新评论数量（front/game_recommender.html:1008-1029）。详情请求失败时，页面把价格设为“获取价格失败”，把评价标签设为“获取评价失败”，并把评论数设为 0（front/game_recommender.html:992-1002）。页面在详情返回前使用推荐接口给出的占位值，包括“加载中...”与空的评价标签（front/game_recommender.html:942-946；app.py:444-451）。

## 4. 限流策略

### 4.1 设备标识与状态结构

限流装饰器只挂在 /api/recommend 上（app.py:374-375）。装饰器从请求 Cookie 中读取 device_id；Cookie 不存在时，它用 device_ 加 uuid4 生成一个新的标识（app.py:109-115）。新设备的 device_id 会在处理函数成功返回后写入响应 Cookie，max_age 为 30 天，path 为“/”（app.py:168-184）。

每个 device_id 对应四条内存状态。状态包含 is_processing、request_timestamps、cool_down_until 与 last_request_time（app.py:93-101, 121-127）。client_states 保存在进程内存中，state_lock 是一个 threading.Lock（app.py:102-103）。装饰器用 with state_lock 包裹状态读取与更新（app.py:119-162），并用同一个锁在 finally 中复位 is_processing（app.py:187-190）。

### 4.2 检查顺序

装饰器在检查前先清理 5 秒以前的请求时间戳，然后把当前请求的时间戳加入列表（app.py:129-136）。时间戳的加入发生在所有检查之前，所以被拒绝的请求也会留下时间戳（app.py:135-136）。以下检查与状态更新按代码顺序执行。

| 顺序 | 条件 | 不通过时的行为 | 依据 |
| --- | --- | --- | --- |
| 1 | 当前时间早于 cool_down_until。 | 装饰器返回 429 和“请求过于频繁，请N s后重试”，N 为剩余秒数加 1。 | app.py:138-141 |
| 2 | 当前时间与 last_request_time 的差小于 1.0 秒。 | 装饰器返回 429 和“请求过于频繁，请N s后重试”，N 为 1.0 减间隔后取整再加 1。 | app.py:143-147 |
| 3 | is_processing 为 true。 | 装饰器返回 429 和英文提示“Previous request not completed”。 | app.py:149-151 |
| 4 | 5 秒窗口内的时间戳数量大于等于 10。 | 装饰器把 cool_down_until 设为当前时间加 5 秒，并返回 429 和“请求过于频繁，请5s后重试”。 | app.py:153-157 |
| 5 | 以上检查全部通过。 | 装饰器把 is_processing 设为 true，并把 last_request_time 设为当前时间。 | app.py:160-162 |

处理函数执行期间，is_processing 保持为 true。处理函数返回后，finally 会复位 is_processing（app.py:164-191）。last_request_time 只在全部检查通过时更新（app.py:160-162）。冷却时间只在第 4 项检查触发时设置（app.py:154-157）。

### 4.3 429 响应文案

限流失败时，装饰器统一返回状态码 429 和 JSON 对象（app.py:141, 147, 151, 157）。冷却时间分支和 1 秒间隔分支返回的文案格式是“请求过于频繁，请N s后重试”（app.py:141, 147）。请求在途分支返回的文案是英文“Previous request not completed”（app.py:151）。5 秒窗口分支返回的文案是“请求过于频繁，请5s后重试”（app.py:157）。前端会把后端返回的 error 文本显示在错误区域（front/game_recommender.html:828-840）。

### 4.4 限流边界

限流状态完全保存在进程内存中。client_states 为每个 device_id 创建一个条目，代码没有删除条目的路径（app.py:121-127, 187-190）。请求时间戳列表会在每次请求时清理 5 秒以前的数据，但设备条目本身会一直保留（app.py:129-133）。

限流只覆盖 /api/recommend。其他接口没有装饰器（app.py:476, 515, 560）。因此 /api/game-details 可以被不限次数调用，并触发 Steam 请求（app.py:491-494）。

应用以 threaded=True 在单进程中运行（app.py:595-597）。如果部署改为多进程或多 worker，每个进程会维护独立的 client_states 与 steam_item_cache，限流与缓存不会在进程之间共享（app.py:89, 93-103）。当前代码没有跨进程共享存储（app.py:88-103）。

由于当前请求的时间戳在检查前写入，被 1 秒间隔拒绝的突发请求仍会累积到 5 秒窗口中（app.py:129-157）。后续通过间隔检查的请求可能因此触发 10 次窗口检查并进入冷却（app.py:153-157）。这一点是时间戳写入顺序的直接结果。

## 5. 加速与缓存机制

### 5.1 启动时的数据常驻与索引复用

推荐系统在应用启动时完成数据加载和索引准备。app.py 在模块层创建 GameRecommendationSystem 并调用 initialize，因此数据与索引在进程生命周期内常驻（app.py:358-363）。DataLoader 会把 applications_df、应用嵌入、评论嵌入和各映射保存在内存属性中（data_loader.py:7-22, 327-346）。

索引使用预构建文件减少启动时的构建工作。内容通道与评论通道在启动时先尝试加载已有的 .index 文件，只有加载失败或类型不一致时才重新构建并保存（recommendation_system.py:50-75, 112-135）。索引文件与向量文件位于 data_dir/indices 下（recommendation_system.py:30-32, 48, 110；vector_index.py:81-87）。

嵌入映射使用 pickle 缓存，避免每次启动都从 CSV 重建（data_loader.py:138-169, 187-191）。分类映射也使用 pickle 缓存（data_loader.py:171-185）。应用启动时只加载一次这些数据，后续请求复用内存对象（app.py:362-363；recommendation_system.py:35-40）。

### 5.2 Steam 单项缓存与 TTL

应用为每个 appid 保存一条 Steam 数据缓存。缓存键是 appid，条目包含 timestamp、price_data、review_data 与 ttl（app.py:88-89, 336-343）。读取缓存时，代码检查当前时间与 timestamp 的差是否小于条目的 ttl；ttl 缺失时使用 config.py 的 CACHE_EXPIRY（app.py:307-309；config.py:4）。

缓存 TTL 取决于数据是否完整。价格与评价都从 API 取得时，条目保存 CACHE_EXPIRY，即 24 小时；价格或评价有缺失时，条目保存 300 秒（app.py:330-342）。代码在保存条目前的判断条件是 price_data 与 review_data 都不为 None（app.py:330-334）。未完整取得数据时使用较短缓存，代码注释说明这是为了稍后重试（app.py:340）。

/api/game-details 和 /api/price 使用同一条缓存。get_steam_price 与 get_steam_reviews_score 都调用 _get_steam_item_data，并从同一个 appid 条目中取出价格或评价（app.py:302-352, 487-494, 569）。

### 5.3 分页与异步补充

分页让接口每次只返回当前页的推荐结果。接口计算 start 与 end 后切片（app.py:414-417）。前端每次只渲染当前页的卡片并追加到网格（front/game_recommender.html:956-960）。

异步补充把 Steam 请求移出推荐接口。推荐接口只返回基础信息，并把价格设为“加载中...”，评价标签设为 None（app.py:435-451）。价格与评价在后续的 /api/game-details 请求中补充（app.py:476-509；front/game_recommender.html:965-1005）。推荐接口本身不调用 Steam API，它只调用本地推荐系统（app.py:403-408）。

### 5.4 向量化读取与检索

嵌入文件按整块数组读取。np.fromfile 一次读出全部 float32 数据，代码随后用 reshape 生成二维矩阵（data_loader.py:40-48, 65-73）。向量范数通过 np.linalg.norm 在整批数据上计算，归一化也以整批数组进行（data_loader.py:54-58, 79-83；vector_index.py:15-16）。

检索使用 FAISS 索引完成。VectorIndex 在构建与加载后持有 FAISS 索引对象，检索时一次返回指定数量的距离与下标（vector_index.py:19-33, 63, 74-116）。查询向量先做 L2 归一化，索引使用内积距离，因此返回的距离可以当作余弦相似度使用（vector_index.py:14-16, 58-70）。内容通道与评论通道各自持有一个 VectorIndex，并且都使用 1024 维（recommendation_system.py:11-12）。

名称搜索没有使用向量索引或倒排索引。搜索接口依赖 name_lower 列上的 pandas 子串匹配，并在匹配结果上按 appid 排序后截断（app.py:534-540）。因此搜索请求的扫描范围是完整的 applications_df。

## 6. Steam StoreBrowse 价格与评价

### 6.1 请求构造

应用通过 Steam StoreBrowse WebAPI 获取价格与评价。接口地址为 https://api.steampowered.com/IStoreBrowseService/GetItems/v1/，请求方式是 GET，参数通过 input_json 传递（app.py:25-26, 209-220）。payload 包含 ids、context 与 data_request。ids 中是包含 appid 的对象数组，context 中是 language 与 country_code，data_request 中把 include_reviews 与 include_all_purchase_options 设为 true（app.py:209-216）。代码注释说明该接口不需要 API Key，并且一次请求可以同时取得评价汇总与价格信息（app.py:206-207）。

应用在环境变量中读取 STEAM_PROXY 与 STEAM_TIMEOUT。STEAM_PROXY 非空时，requests 的 http 与 https 代理都会使用该地址（app.py:17, 31-36）。STEAM_TIMEOUT 的默认值为 15 秒（app.py:18）。请求头包含固定的 User-Agent 和值为 en-US 的 Accept-Language（app.py:19-23）。

返回结果由 _fetch_steam_store_item 解析。代码先检查响应体中的 response.store_items 数组；数组为空时返回 None（app.py:223-226）。代码取 store_items 的第一项，并检查 success 是否等于 1；不等于 1 时返回 None（app.py:227-230）。

### 6.2 区域回退

应用按固定顺序尝试三个区域上下文。STEAM_REGION_CONTEXTS 依次为 CN 与 chinese、US 与 english、GB 与 english（app.py:27-29）。对于每个上下文，代码调用 _fetch_steam_store_item 取得 item，然后依次尝试解析价格与评价（app.py:313-326）。代码在 price_data 为 None 时记录价格，在 review_data 为 None 时记录评价（app.py:323-326）。当价格与评价都不为 None 时，循环提前结束（app.py:327-328）。如果某个区域的 item 为空或请求抛出异常，代码继续尝试下一个区域（app.py:316-322）。

价格与评价可以来自不同区域。代码对两个字段分别判断是否为 None，只有两项都齐全时才提前结束（app.py:323-328）。因此某个区域只返回评价而另一个区域只返回价格时，最终结果会组合两个区域的数据（app.py:313-326）。

循环结束后，代码用 api_complete 记录价格与评价是否都取得（app.py:330）。

### 6.3 价格解析

价格解析在 _parse_steam_price 中完成。函数根据区域代码选择货币，CN 对应 CNY，US 对应 USD，GB 对应 GBP，未知区域使用 USD（app.py:232-235）。item 的 is_free 为真时，函数返回“免费”并把 is_free 设为 true（app.py:236-237）。函数优先读取 best_purchase_option，字段为空时从 purchase_options 数组取第一项（app.py:238-242）。函数从选项中读取 formatted_final_price，字段为空时返回 None（app.py:243-246）。

### 6.4 评价汇总解析

评价解析在 _parse_steam_reviews 中完成。函数先检查 item 的 reviews 是否为字典；不是字典时返回 None（app.py:250-252）。函数按顺序选择 summary_unfiltered、summary_filtered 与 summary_language_specific 中的第一个非空项，三项都为空时返回 None（app.py:253-258）。

函数从汇总中读取 review_count 与 percent_positive。总评论数由 review_count 转为整数，好评率由 percent_positive 取整数（app.py:259-260）。代码用总评论数乘以好评率再除以 100 计算好评数，并用总数减好评数计算差评数，差评数下限为 0（app.py:261-263）。函数把 positive_rate 设为 percent_positive 除以 100（app.py:268）。

评价标签先查英文到中文的映射表，映射失败时按评论数与好评率生成标签（app.py:264-266）。映射表包含 Overwhelmingly Positive、Very Positive、Mostly Positive、Mixed、Mostly Negative、Very Negative、Overwhelmingly Negative、Positive、Negative 与 No Reviews 十项（app.py:39-50）。备用规则按评论总数与好评率选择标签，具体条件如下。

| 评论总数与好评率条件 | 标签 | 依据 |
| --- | --- | --- |
| 总评论数不少于 500 且好评率不低于 0.95。 | 好评如潮 | app.py:57-58 |
| 总评论数不少于 500 且好评率低于 0.20。 | 差评如潮 | app.py:59-60 |
| 总评论数不少于 50 且好评率不低于 0.80。 | 特别好评 | app.py:61-62 |
| 总评论数不少于 50 且好评率低于 0.20。 | 特别差评 | app.py:63-64 |
| 总评论数不少于 10 且好评率不低于 0.70。 | 多半好评 | app.py:65-66 |
| 总评论数不少于 10 且好评率低于 0.40。 | 多半差评 | app.py:67-68 |
| 总评论数不少于 10 且不满足以上条件。 | 褒贬不一 | app.py:69-70 |
| 总评论数小于 10 或总数为 0。 | 评价不足 | app.py:54-55, 71 |

### 6.5 数据源回退与缓存

API 无法给出价格时，代码使用本地数据集的价格快照回退。_dataset_price_fallback 从 rec_system.data_loader.applications_df 中取出对应 appid 的行（app.py:275-282）。行的 is_free 为真时，函数返回“免费”（app.py:283-286）。函数读取 mat_final_price 并把分值除以 100，再与 mat_currency 拼成价格文本；货币为空时使用 USD（app.py:288-294）。行中存在 mat_discount_percent 且大于 0 时，函数在价格文本后追加折扣百分比（app.py:295-297）。appid 不存在、价格缺失或处理出现异常时，函数返回“暂无价格”（app.py:299-300）。

API 无法给出评价时，代码使用默认评价数据。默认数据把 positive_rate 设为 0.0，把 total_reviews、positive_reviews 与 negative_reviews 设为 0，把标签设为“评价不足”（app.py:194-201, 333-334）。

每个 appid 的结果会写入 steam_item_cache。条目包含 timestamp、price_data、review_data 与 ttl（app.py:336-343）。api_complete 为 true 时 ttl 使用 CACHE_EXPIRY，否则使用 300 秒（app.py:330-342）。缓存条目在下一次请求到来时被读取或覆盖，代码没有后台清理任务（app.py:307-343）。

## 7. 代码事实与文档差异

### 7.1 融合权重以当前 v2.7 配置与代码为准

README 第 239-240 行写有“70%相似度 + 30%评论权重”和 weighted_score = 0.7 × base_score + 0.3 × review_weight（README.md:229-243）。这段内容描述的是旧版重排公式中的系数，它不是 config.py 中内容通道与评论通道的融合权重。config.py 当前把 GAME_WEIGHT 设为 0.3，把 REVIEW_WEIGHT 设为 0.7，它们分别作为内容通道与评论通道的权重（config.py:11-12）。app.py 在调用混合推荐时显式传入这两个配置值（app.py:384-385, 404-408）。

recommendation_system.py 第 345 行的函数签名仍保留 game_weight=0.7 与 review_weight=0.3 的默认值（recommendation_system.py:345）。app.py 显式覆盖了这两个默认值，因此 /api/recommend 实际使用的是 0.3 与 0.7（app.py:384-385, 407-408）。展示页在描述融合权重时必须写内容 0.3、评论 0.7，并注明以当前 v2.7 的 config.py 与代码为准（config.py:11-12；app.py:404-408）。

### 7.2 差异清单

| 项目 | 文档中的说法 | 当前代码的行为 | 依据 |
| --- | --- | --- | --- |
| 向量检索实现 | README 展示的是 NumPy 归一化、点积与 argsort 的检索实现。 | 当前代码使用 FAISS 的 HNSW 索引与 IndexHNSWFlat 进行检索。 | README.md:143-170；vector_index.py:19-33, 61-70 |
| 重排公式 | README 给出的公式是 weighted_score = 0.7 × base_score + 0.3 × review_weight。 | 当前公式是 similarity × (1 + 0.5 × 评论权重 + 0.5 × 用户评分)，并且包含用户评分项。 | README.md:229-243；recommendation_system.py:241-269 |
| 搜索范围 | README 使用方法称用户可以输入游戏名或者游戏描述。 | 搜索接口只匹配 appid 与 name_lower，不匹配 short_description 等描述字段。 | README.md:403-407；app.py:519-540 |
| 每页数量 | README 的请求与响应示例使用 per_page 为 10。 | 后端默认值为 10，前端固定发送 12。 | README.md:419-439；app.py:382；front/game_recommender.html:786 |
| 接口数量 | README 列出推荐、游戏详情与游戏搜索三个接口。 | 后端还存在 GET /api/price，当前前端没有调用它。 | README.md:411-477；app.py:560-575 |
| 限流描述 | README 说明了 1 秒 1 次、5 秒 10 次与设备 ID。 | 当前代码另外实现了 is_processing 单请求在途、5 秒冷却与英文 429 提示。 | README.md:307-315；app.py:93-191 |
| 推荐响应字段 | README 的流程说明称返回结果包含评论数量。 | 接口响应不包含 review_count 与 weighted_score，重排字段只存在于推荐系统内部。 | README.md:247-252；app.py:436-452 |

## 8. 边界与改进方向

### 8.1 推荐与请求边界

前端按卡片逐个发送详情请求。后端 /api/game-details 支持 appids 数组（app.py:476-509），前端却为每条推荐单独发送只含一个 appid 的请求（front/game_recommender.html:970-1005）。按每页 12 条计算，一页会触发 12 个详情请求（front/game_recommender.html:786）。改进方向是前端把当前页的 appid 合并成一次批量请求，或由后端在推荐响应后提供批量补充入口。

限流装饰器只挂在 /api/recommend 上。其他接口没有装饰器（app.py:374-375, 476, 515, 560）。客户端可以高频调用详情接口，并触发对 Steam 的请求（app.py:491-494）。改进方向是给详情接口加上限流，或按设备限制外部请求的发起频率。

重排阶段读取的用户评分在当前代码中恒为 0。推荐阶段的内容通道返回默认 positive_rate 为 0.0，评论通道固定返回 0.0，而 appid_to_user_score 初始化为空字典且没有写入路径（recommendation_system.py:188-192, 335-336, 462-469；data_loader.py:339-340）。改进方向是在重排前用已缓存的 Steam 评价填充 appid_to_user_score，或把重排放到价格与评价补充之后执行。

权重没有做边界校验。两个通道在归一化前不检查权重总和（recommendation_system.py:148-155, 280-287），前端滑块允许用户把权重设为 0（front/game_recommender.html:697, 720, 783）。所有游戏权重为 0 时会出现除以 0，负权重也没有被拒绝。改进方向是校验权重为有限非负数且总和大于 0，并在前端阻止全零提交。

融合公式对单通道候选存在固定折减。只被内容通道命中的候选只获得 0.3 倍内容相似度，只被评论通道命中的候选只获得 0.7 倍评论相似度（recommendation_system.py:376-436）。改进方向是在某一通道缺失时用另一通道的相似度补位，或只在存在的通道之间重新归一化权重。

输入游戏在候选检索之后才被排除。融合函数先收集两路候选并排序，再在结果中排除输入游戏（recommendation_system.py:438-444）。输入游戏可能占用内容通道 400 个候选与评论通道 200 个候选的位置。改进方向是在通道检索或截断之前排除输入游戏。

分页请求会重复完整推荐计算。每次 /api/recommend 请求都会重新执行 k 为 100 的融合推荐（app.py:403-417）。分页只减少响应内容的数量。改进方向是按键为 games 与 weights 的请求参数缓存一次融合与重排结果，再从缓存切片返回。

### 8.2 状态、缓存与索引边界

Steam 单项缓存没有锁。steam_item_cache 的读取与写入没有使用 state_lock（app.py:88-89, 307-343），而 Flask 以 threaded=True 运行（app.py:597）。多个详情请求可能同时为同一个 appid 调用 Steam。改进方向是为缓存加锁，或合并同一个 appid 的并发请求。

限流状态与缓存都保存在进程内。client_states 与 steam_item_cache 是模块级内存对象（app.py:88-103），应用以单进程 threaded=True 启动（app.py:595-597）。部署为多进程或多 worker 后，每个进程会各自计数与缓存。改进方向是使用共享存储，或在部署时保持单进程。

设备状态与缓存条目没有清理机制。client_states 为每个 device_id 建条目且没有删除路径，steam_item_cache 没有容量上限或定时清理（app.py:121-127, 307-343）。改进方向是按最后访问时间清理过期设备条目，并为缓存设置容量上限与淘汰策略。

映射缓存缺少版本与完整性校验。load_mappings 在 pickle 存在时直接返回（data_loader.py:143-169），如果该文件缺少评论字段，load_embedding_maps 不会从 CSV 重建，评论索引不会构建（data_loader.py:187-251；recommendation_system.py:87-88）。改进方向是在 pickle 中写入数据版本与字段清单，并在缺少字段时按 CSV 重建。

索引加载没有校验向量数量与映射顺序。加载过程只检查文件是否存在以及索引类型（vector_index.py:89-116；recommendation_system.py:55-64, 116-125）。评论索引的 gameid 顺序在每次启动时按字典顺序重建，映射本身没有持久化（recommendation_system.py:99-103）。改进方向是持久化 gameid 顺序并校验索引中的向量数量。

DataLoader 定义了两次 __init__。第 7-22 行与第 327-346 行各有一个初始化函数，后者覆盖前者（data_loader.py:7-22, 327-346）。改进方向是删除重复定义，保留单一的初始化路径。

推荐流程存在重复的 DataFrame 查询。内容通道为每个候选调用 get_game_by_appid，该函数在 applications_df 上按 appid 过滤；重排阶段又调用一次 get_review_count_by_appid，并让每个候选的计算重新求全表最大评论数（data_loader.py:253-262；recommendation_system.py:182, 234-269, 458-460）。改进方向是预建 appid 到行索引的字典，并缓存最大评论数。

嵌入文件的读取方式依赖文件格式。加载器用 np.fromfile 把 .npy 文件当作连续 float32 原始数据（data_loader.py:40, 65）。如果替换为带 NPY 头的标准 NumPy 文件，当前读取逻辑需要调整。改进方向是显式区分原始二进制与标准 NPY，或在加载前校验文件格式。

### 8.3 数据与部署边界

数据目录不在仓库中。app.py 从自身目录下的 steam_dataset_2025 读取数据（app.py:359），该目录被 .gitignore 排除（.gitignore:10）。部署时需要单独准备约 11.621 GB 的数据集（meta_data/Steam游戏数据集分析报告.md:8）。改进方向是把数据目录做成配置项，并在数据缺失时给出明确的启动错误。

跨域与设备标识的设计依赖客户端。CORS 允许任意来源（app.py:356），device_id 由客户端 Cookie 提供（app.py:110-115）。限流可以被清除 Cookie 或更换标识绕过。改进方向是限制允许的来源，并接受服务端签发的设备标识。

## 9. 补充实测（2026-12-18）

补充测试通过已部署的接口完成。对 570、730、440 的首次详情请求耗时 2790.9 毫秒，1.2 秒后的第二次请求耗时 9.9 毫秒，全新会话请求耗时 10.1 毫秒；六组推荐结果在全新会话中复现，appid 顺序逐项一致；空 games、缺少 weight 与空 appids 均返回 400，CORS 预检返回 200；两个输入权重都为 0 时返回 HTTP 500 与 `{"error":"np.int64(-1)"}`。完整记录见 `docs/additional-api-tests.md`。
