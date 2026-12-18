# Amazon Platform Guide

> Endpoint: `https://mcp.sorftime.com/amazon` · 67 tools（2026-12-18 实测）· Quora 三件套 2026-10-27 曾迁 social、2026-11-06 重新挂回本端点
> Site param: `amz_site` — 14 sites: `US GB DE FR IN CA JP ES IT MX AE AU BR SA`（无 SG）

## Parameter Traps（调错第一原因，先看这张表）

同一业务概念在不同工具里参数名不同，**以目标工具的 inputSchema 为准**（`mcp_client` 已自动纠正常见别名）：

| 概念 | 实际分布（2026-10-10 活 schema） |
|------|------|
| 搜索词 | `product_search` 用 **`keyword`**（旧名 `search_name` 已废弃，自动纠正）；`product_search_from_name` 用 `name`；类目搜索用 `category_name` / `product_name` |
| 站点 | 大多数产品/类目工具用 `amz_site`；`keyword_extends`/`keyword_search_results`/`keyword_list`/`keyword_trend`/收藏夹 5 件套用 `keyword_support_site`；**`keyword_detail` 已统一为 `amz_site`**；**`product_customers_say` 与 `product_financial_analysis` 用 `site`** |
| 类目 ID | `node_id`（`category_search_from_top_node` 用 `top_node`） |
| 产品 ID | `asin`；`similar_product_feature` 例外用 `product_name` |
| 日期 | `yyyy-MM-dd`；`category_report` 历史区间上限 40 天 |

## Tool Reference

### 产品（14）
| 工具 | 必填 | 说明 |
|------|------|------|
| `product_search` | —（全可选） | 实时产品搜索：`keyword`/`price_range_min·max`/`asin`/`node_id`/`brand`/`page` |
| `product_detail` | `asin` | 产品详情（价格/销量/评分/品牌/变体概览） |
| `product_content` ⭐新 | `asin` | Listing 内容拆解：主图组/五点描述/属性表/**买家关注度评分**(`feature`)/A+ 图片——内容分析与 listing 审计的核心，实测有真数据 |
| `product_reviews` | `asin`,`page`,`amz_site` | 评论（`review_type`: Both/Positive/Negative）。**`page` 行为必填**（每页最多 100 条，从 1 起）；可选 `star`（`1`–`5` 星、`10`=差评 1–3 星、`11`=好评 4–5 星，多值逗号分隔如 `1,2,3`）与 `query_startdt`（`yyyy-MM-dd` 起始时间过滤）；缺 `amz_site` 报「Please specify the site」；低量 ASIN 可能返回无评论 |
| `product_variations` | `asin` | 子体 ASIN 列表；部分子体 `attribute`/销量区间可能为空，用前核对 |
| `product_traffic_terms` | `asin` | 流量词反查（搜索量/建议竞价/曝光位）。⚠️ 字段用 `exposure_position`("Organic"/"Ad"/"Ad,Organic")+`latest_organic_position`，**没有** `organic_searched_percentage` 字段，查它恒得 null |
| `product_trend` | `asin`,`type` | 历史趋势。`type`（以 schema 枚举为准）：`SalesVolume`（月销量，默认）/`SalesAmount`（月销额）/`Price`/`ListPrice`/`Rank`（主类目月排名）/`BsrRank`（子类目日排名）/`ReviewCount`/`DailySalesVolume`（日销量，2026-10-27 新增）/`DailySalesAmount`（日销额，2026-12-04 schema 枚举新增）。`period`：`Monthly`（按月，默认）/`Daily`（按日，2026-12-04 新增）；`query_start`/`query_end`（yyyy-MM-dd 时间窗，最早回溯 24 个月、须 end≥start；按月缺省最近 24 个月、按日缺省最近 180 天）。缺 `amz_site` 报「Please specify the site」。返回 `2024年08月=347` 文本格式——bridge/客户端已自动解析为 dict |
| `variation_sales_trend` ⭐新（2026-12-04） | `asin` | 变体/ASIN 历史月销序列（`month` yyyy-MM + `sales_volume`，实测有真数据）；`amz_site` 可选默认 US |
| `product_ranking_trend_by_keyword` | `asin`,`keyword` | 关键词下曝光排名趋势 |
| `product_search_from_name` | `name` | 按名搜索 |
| `product_search_from_history` | —（`search_time` 定位历史时点） | 历史快照搜索 |
| `similar_product_feature` | `product_name` | 子类目产品特征（注意参数是产品名非 ASIN） |
| `competitor_product_keywords` | `asin` | 竞品关键词曝光位 |
| `product_customers_say` | `asin` | "Customers Say" 买家声音摘要（站点参数 `site`） |

### 关键词（12）
`keyword_detail`(`keyword`,`amz_site`) 单词详情 · `keyword_extends`(`keyword`) 拓展词 · `keyword_search_results`(`keyword`,`position_type`：0=全部 1=自然位(默认) 2=仅广告) 关键词下产品 · `keyword_trend`(`keyword`,`type`) · `keyword_list` / `keyword_list_from_history`(`date`) 热词榜（`rank_min/max`、`search_volume_min/max` 过滤；2026-11-20 新增 `keyword_category` 按关键词类目过滤，多类目英文逗号分隔、OR 逻辑，取值 1=核心词 2=场景词 3=目标人群词 4=品牌词 5=属性词 6=痛点词 7=对比词 8=测评词 9=其他（2026-11-30 起该参数转可选、schema 内嵌取值说明，不传=不过滤）；`keyword_support_site` 行为必传——缺则服务端报「Please specify the site」，2026-11-30 实测） · `keyword_search_from_name`(`name`,`keyword_support_site`,`page`) 自然语言找词（描述产品→匹配热搜词，2 积分/次，20 条/页；**数据铺量中——2026-11-06 多组入参实测 "No data available"，如实告知用户**） · 收藏夹 5 件套（`favorite_keyword` / `get_favorite_keyword` / `get_favorite_keyword_dict` / `change_favorite_keyword` / `del_favorite_keyword`，站点参数 `keyword_support_site`）

### 类目（11）
`category_report`(`node_id`) 类目 Top100 销量报告 · `category_trend`(`node_id`,`trend_index`) · `category_name_search`(`category_name`) · `category_search_from_top_node`(`top_node`) · `category_search_from_product_name`(`product_name`) · `search_categories_broadly` 多维宽搜 · `category_tree` · `category_products`(`node_id`,`amz_site` 两者行为必传——缺 `amz_site` 服务端报「Please specify the site」，取值 US/GB/DE/FR/IN/CA/JP/ES/IT/MX/AE/AU/BR/SA；`query_start`/`query_date` 可选=yyyy-MM-dd 历史区间起止，用于合并历史 Top100——须成对传（单传返回空结果）、跨度 3–40 天、最长回溯近 2 年、最新到 T-2，IN/AU/SA 不支持；计费：实时查询 10 requests/次，历史查询 10 requests/3 天（向上取整、单次封顶 50）；2026-11-30 活 schema+活调用实测放宽) ⭐新 类目下产品 · `category_keywords`(`node_id`,`keyword_category`)（实测常无数据） · `category_products_extended_report`(`node_id` 必填,`rank_range`,`amz_site`) ⭐新（2026-11-20）类目市场快照（聚合 Best Sellers Top100+月销门槛以上 listing，非实时产品数据；实测调用报服务端错误，待服务端修复） · `category_products_extended`(`node_id` 必填,`page`,`amz_site`) ⭐新（2026-11-21）类目实时产品列表（分析类目大盘与长尾市场；实测返回 No data available，数据回填中如实告知）

### 消费需求与未满足需求（10）⭐新（2026-12-18 上线；CLI 同名端点实测 Code=0 有真数据，仅 US 站）
需求侧市场发现（与类目侧互补）；列表/搜索端点拿 `demand_id`，再下钻延伸端点。**这 10 个仅 US 站**（`amz_site` 仅允许 US；CLI 侧 domain 2 实测 401）。⚠️ **`amz_site` 行为必传**——schema 标可选，不传服务端返回 `Please specify the site to query.`（2026-12-18 实测 `consumer_demand_search`；同族工具均带 `amz_site`，一律显式传）。
- `consumer_demand_market_search`（`page`；27 组 min/max 筛选全可选，如 `node_id`、`avg_product_sales_volume_360d_min/max`、`search_volume_90d_min/max`、`advertising_product_ratio_*`、`top100_*`、`monopoly_top3_*`）— 消费需求选市场（需求+市场指标：`DemandId`/`Name`/`SearchVolume90`/`AverageProductSaleCount360`…）
- `consumer_demand_search`（`query_type` 1=NodeId / 2=ASIN / 3=关键词，`name`）— 用已知线索定位消费需求（如 `{"query_type": 3, "name": "yoga mat"}`）
- `consumer_demand_product_request`（`demand_id` 必填，`page`）— 该需求点击量 Top 产品
- `unmet_demand_request`（`node_id` + 20 个 min/max 筛选项在 schema 的 `required` 里全列；`page`、`amz_site`）— 未被满足的消费需求筛选。⚠️ **MCP 服务端强制 required**：2026-12-18 实测只传 `amz_site` 报 `An error occurred invoking 'unmet_demand_request'`，把 20 个筛选项填上有效范围值后才返回数据（CLI 同端点则接受 `{}`，两者行为不一致）
- `unmet_demand_search_from_name`（`demand_name` 必填，`page`）— 按需求名模糊检索
- `unmet_demand_trend`（`demand_id`,`trend_index` 0–14 指标枚举）— 月度趋势（最多 2 年、单指标/次）
- `unmet_demand_keywords`（`demand_id`,`page`）— 需求相关关键词与指标
- `unmet_demand_review_insights`（`demand_id`,`sentiment` 1=正面 2=负面）— 评论主题洞察（提及率 + 6 个月趋势）
- `unmet_demand_return_reasons`（`demand_id`）— 退货原因主题（近 6 个统计月）
- `unmet_demand_top_products`（`demand_id`,`page`）— 近 90 天点击量 Top100 商品

### 低价商城 ⭐新（2026-10-10 实测有真数据）
`category_low_price_search` — 低价商城类目搜索，全参数可选。返回每个类目的低价带产品数/低价带月销/全类目月销/均价/评分/评论数/新品占比/自营占比/第三方占比/平均重量(0.01lb)/体积(0.01in³)/上架天数等。**低价商城(Haul)选品与竞店分析的核心工具**，配合 `average_weight/volume` 过滤可精确锁定轻小件。 · `category_low_price_products` ⭐新（2026-12-04）(`node_id` 必填,`page`,`amz_site`) — 低价商城类目产品列表（20 条/页）；**仅 US 站**（缺/非 US 报「Low-price store only supports US site.」；2026-12-04 实测返回 No data available，数据回填中如实告知）

### 卖家搜索 ⭐新（工具已上线，数据铺量中——2026-10-10 三种合法参数实测均返回 "No data available"，如实告知用户）
`seller_search` — 40+ 筛选维度（中国卖家/产品数/品牌数/Top10 占坑数/月销/FBM 数/A+ 数/无品牌占比/均价/评论/变体/在线日期/feedback），`node_id` 圈定类目。`seller_search_from_name`(`query_type` 1=按卖家名 2=按品牌)。
`seller_detail`(`name` 必填,`query_type`,`amz_seller_site`) — 卖家档案详情：名称/国籍地区/上线时间/在售商品数/feedback 数量/省市等（计费以实际扣减为准，工具描述未标注；**2026-11-06 上线，数据铺量中——多组入参实测 "No data available"，如实告知用户**）。

### 专利（3）⭐新（2026-10-27 上线；外观侵权排查/竞品专利组合分析）
| 工具 | 必填 | 说明 |
|------|------|------|
| `patent_search_from_keyword` | `keyword` | 关键词/公司名/人名/公告号/申请号查专利（60 积分，单页最多 30 条）。筛选：`patent_type`（1 发明申请/2 发明授权/3 实用新型/4 外观设计，数组）、`legal_status`（1 失效/2 有效/3 审查中/4 PCT 失效/5 PCT 审查中/6 状态不明，数组）、`country`（WO/EP/CN/EM/JP/KR/US…数组）、`applicant`、`publication_no`、`application_no`、`class_type`（1 LOC/2 IPC）+`class_no`、`page_index`。返回：Photo/Title/PublicationNo/Applicant/ApplicationDate/PublicationDate |
| `patent_search_from_image` | `image` | 图搜外观专利（450 积分，最多 100 条）。`image` 支持 URL/Base64（产品占比>80%、干净背景、jpg/png<4M）；**`query_mode` 实际必传**（1=智能联想推荐 / 2=以图搜图；不传返回 `null`，2026-10-27 实测）；可选 `country`/`loc_class_no`（如 `["07-01"]`）/`legal_status`/`product_keyword`/`applicant` |
| `patent_request` | `publication_no` | 专利详情（150 积分；同一公告号同账号**首次查询计费、后续免费**）。返回：Title/PublicationNo/PatentType(4=外观)/Country/Inventor/Applicant/LOC·IPC·CPC·GBC 分类/LegalStatus/ApplicationDate/PublicationDate/EstimatedExpiryDate/Photos[] |

> 专利图链域名=zhihuiya.com（智慧芽，实测）；`publication_no` 从两个搜索工具的结果里取（如 `CN308683395S`）。「首次查询计费、后续免费」出自 MCP 工具描述原文。Quora 三件套 2026-11-06 重新挂回本端点（social 端点仍含，见 social.md）。

### 隐赚指数（Sorftime 独家方法论）
`potential_product` — 全参数可选：**不传 `search_name` = 全品类跨排名**，传 = 关键词域内。返回 `potential_index` 综合评分（相对值：低门槛×低广告×高利润加权）。⚠️ 高分不豁免类目风险——食品/保健/电子合规/季节品/授权品牌必须对照四层风险咨询制亮牌（永不隐藏，见 `references/scripts-guide.md`）。完整方法论 → `references/methodology-cards/tactical/invisible-profit.md`

### 广告（2）⭐（2026-11-20 / 2026-12-18 上线；CLI 同名端点实测有真数据）
`product_sp_ad_structure`(`asin` 必填,`page`,`site`) — 竞品 SP（Sponsored Products）广告结构：返回该 ASIN 及其变体投放的关键词/广告组/campaign 及首次记录时间，可重建竞品广告打法（doc 字段：asin/keyword/ad_group_id/campaign_id/first_record_time…）。 · `related_product_exposure` ⭐新（2026-12-18）(`asin` 必填,`amz_site` 行为必传——缺则报 `Please specify the site to query.`，实测) — ASIN 关联位曝光：近 7 天在其它产品详情页关联位的曝光（`Ad` / `Organic` 两组 `{HostAsin, PagePosition}`，变体族一起返回；实测 `asin=B0CB1FW5FC` 返回 5 行）；用于交叉销售机会与竞品关联策略分析。MCP 侧名 `related_product_exposure`（CLI 名 `ASINRelatedExposure`）。

### 分析技能（4）⭐（2026-12-04 / 2026-12-18 实测有真数据）
`category_voc`（`amz_site` 行为必传——缺则报「Please specify the site」）— 类目 VOC 买家声音分析指令（痛点/满意驱动/使用场景/品类对比），与 `category_voc_basedata`（`node_id`,`amz_site` 必传，返回类目月销 Top200 数据）配对使用：先取指令再取数据按指令产出 VOC JSON · `product_financial_analysis`（`product_name` 必填,`site` 行为必传）— 返回产品财务测算指令（自带产品/站点任务上下文）：按指令估算 BOM/一次性投入/头程尾程物流/平台费/广告/退货/单件毛利/盈亏平衡量/回本周期/ROI/24 个月现金流，配合 `category_search_from_product_name`/`product_search_from_name`/`product_customers_say`/`category_report` 取数完成测算 · `global_consumer_preference_analysis` ⭐新（2026-12-18）（`product_name`,`product_definition` 必填；**无站点参数**，跨 Amazon+Shopee 汇总）— 全球消费偏好分析指令模板（实测 MCP 调用返回 `# sorftime-multisite-launch-global — Global Consumer Preference Analysis` 完整模板文案，2026-12-18）；MCP 独有，无 CLI 对应端点

### 通用
`get_time`（服务器时间）· `common_usage_query`（**配额查询**，全端点通用，无参数，返回 `credit_left`——用户问余额/剩余次数就调它）

## Gotchas

- **图搜专利不传 `query_mode` 返回 `Data: null`（不是无结果）**——2026-10-27 实测，必须显式传 1 或 2。
- `category_report_from_history` 已从端点下线（工具清单中不存在）；`category_keywords` 实测常 "No relevant data"——服务端覆盖问题，非调用错误。历史类目数据走 `category_report` 的 `query_date` 参数。
- MCP SDK 锁 1.x、响应 `{doc,data}` 包裹、中文叙事前缀等通用坑 → `references/gotchas.md`
- 大盘方法论（市场全景/竞品深挖/关键词布局等 20 张卡）多数以 Amazon 为主场 → `references/methodology-cards/`
