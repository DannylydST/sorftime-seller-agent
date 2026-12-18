# Changelog

## [2026-12-18] — v5.2.20（消费需求/未满足需求族 + 关联位曝光 + 三平台店铺搜索 · 15 个新工具）

- **根端点工具 132 → 147**（amazon 55→67、shopee 19→20、tiktok 20→21、temu 11→12），与线上 `tools/list`（2026-12-18 实测）一致（v5.2.18 入档的 `multisite_launch_global` 已不在线上清单；同入参 `product_name`/`product_definition` 的 `global_consumer_preference_analysis` 已上线，视为服务端更名/升级，工具清单以线上实测为准）：
  - **Amazon 消费需求/未满足需求族 10 个**（US-only；同名 CLI 端点实测 Code=0 有真数据；`amz_site` 行为必传，缺则报 `Please specify the site to query.`）：`consumer_demand_market_search`、`consumer_demand_search`、`consumer_demand_product_request`、`unmet_demand_request`、`unmet_demand_search_from_name`、`unmet_demand_trend`、`unmet_demand_keywords`、`unmet_demand_review_insights`、`unmet_demand_return_reasons`、`unmet_demand_top_products`。
  - **Amazon +2**：`global_consumer_preference_analysis`（MCP 独有、无 CLI 对应端点；`product_name`/`product_definition` 必填、无站点参数，实测返回全球消费偏好分析指令模板；v5.2.18 的 `multisite_launch_global` 同入参演进）；`related_product_exposure`（ASIN 近 7 天在其它详情页关联位曝光：`Ad`/`Organic` 的 `{HostAsin, PagePosition}`；`amz_site` 行为必传）；**参数**：`product_reviews` 的 `star` / `query_startdt`（v5.2.18 已入档，本次随线上 schema 一致）。
  - **平台 +3**：Shopee `shopee_shop_search`（按名/产品 ID/品牌搜店，实测有真数据）、TikTok `tiktok_shop_query`（按店名/产品 ID 搜卖家，实测有真数据；`tiktok_site` 行为必传）、TEMU `temu_shop_search`（2026-12-18 实测 `Code=11 No data available`，数据回填中如实标注）。
- **Schema 同步**：`scripts/sync_manager.py full` 再生 `scripts/sorftime_bridge.py`（`_FALLBACK_CORE_TOOLS` 147 个线上工具 + 本地 `sorftime_raw_call` 代理 = 148 项）、`references/tool-matrix.md`（147 工具）、`tests/fixtures/*.yaml`（155 个文件：147 现役工具 + `sorftime_raw_call` + 7 个历史遗留）；6 个既有工具描述文本刷新（`category_keywords`、`competitor_product_keywords`、`keyword_detail`、`product_content`、`product_reviews`、`product_trend`）。`CATEGORY_MAP` 增 `consumer_demand_`/`unmet_demand_`/`global_consumer_` → Category、`related_product_` → Amazon Product；移除 `tests/fixtures/multisite_launch_global.yaml`（线上已无此工具）。
- **文档与计数**：`references/platforms/amazon.md`（67 tools + 消费需求段 + related_product_exposure）、`shopee.md`（20）、`tiktok.md`（21）、`temu.md`（12 + Gotchas）、`SKILL.md` 平台表/端点选择、`onboarding.md`、`README.md`（徽章/What's New/对比表）、`llms.txt`、`server.json`（version 5.2.20）、`build/build_packages.py`（平台工具数与描述）。
- **合并**：并入 origin/channel 的 v5.2.18（`product_reviews` 过滤参数、Glama/US-triangulation 文档、onboarding 推荐链接）及其 `tests/full_gate.py` L4 `SORFTIME_ENV_FILE` 隔离、`platform.json` 文档措辞修正。
- 来源：技能广场需求单 R-20261218-001（王童）。
- 注：v5.2.20 相对 v5.2.19 仅订正 CHANGELOG 计数口径（5.2.19 已上架/发布；技能内容相同）。

## [2026-12-14] — v5.2.18（11 站新品布局分析技能 + Amazon 评论星级/时间过滤）

- **Amazon & 根端点新增 `multisite_launch_global`（活 schema + 活调用实测 2026-12-14）**：输入品类词 `product_name` 与场景定义 `product_definition`，返回 11 站新品布局指令模板——对比 Amazon 8 站（`US / GB / DE / FR / JP / CA / SA / BR`）与 Shopee 3 站（`MY / ID / TH`）的产品形态、价格带与买家需求，并结合 1688 供应链核查产出分站点选品与定价建议（实测返回 63KB 完整指令模板）。
- **Amazon `product_reviews` 新增 2 项过滤参数（活 schema + 活调用实测 2026-12-14）**：`star`（`1`–`5` 星、`10`=差评 1–3 星、`11`=好评 4–5 星，支持逗号分隔如 `1,2,3`）与 `query_startdt`（`yyyy-MM-dd` 评论起始日期过滤），默认均为空（全量返回）。
- **工具计数与质量门加固**：根端点 132→**133**、amazon 55→**56**（其余 7 端点不变；静态桥接表移出不存在的 `sorftime_raw_call` 占位条目并入实工具集，`audit_static_schemas.py` 实测 `无漂移`）；同步更新 `references/tool-matrix.md`、`references/platforms/amazon.md`、`SKILL.md`、`server.json`、`README.md`、`llms.txt` 与 fixtures，修复 `SKILL.md`/`README.md` 生成态 `platform.json` 引用使 `L1_static` 绿灯，并为 `tests/full_gate.py` `L4_e2e` 增加临时 `SORFTIME_ENV_FILE` 隔离，避免误覆写用户真实 `~/.sorftime/env`。
- **来源**：周一 `10:00` 技能仓库自动保鲜巡检触发（`accountops-weekly-skill-repos-audit` 检出静态表 vs 线上 `product_reviews` 与工具计数漂移）。

## [2026-12-09] — v5.2.17（根包零二进制根治 · SkillHub 上传闸）

- **源仓删除 2 张孤儿流程图 PNG**（`references/workflows/workflow-flowchart-CN/EN.png`，全仓零引用；流程图正文为 mermaid 文本 `flowchart-CN/EN.md`，智能体消费的是文本）。SkillHub 上传闸禁一切二进制文件，2026-12-09 上传再报「不支持的文件类型 … 禁止上传二进制文件」。
- **根因**：v5.2.6 的「去二进制」只手工剔除过当时的上传变体，既没动源仓也没加打包闸——5.2.11~5.2.16 每次重建（平台包 / 根包）都把两张图带回去，问题复发。
- **沉淀两道闸**：`build/build_packages.py` 打包后 `assert_no_binaries()` fail-closed；新增 `build/build_root_package.py` 固化根包白名单 + 零二进制断言，产出可直接上传的平铺 zip。
- 功能与 v5.2.16 完全一致（工具数 root 132 / amazon 55，无接口/参数变化）。

## [2026-12-04] — v5.2.16（四平台类目报告 + 分析技能换装 + 热门工具参数增强）

- **四平台类目市场统计报告（活 schema+活调用 2026-12-04）**：`walmart_category_report`（Top100：销量规模/品牌卖家垄断度/自营占比/价格带/平均变体数/平均 WFS 费/评论分布）、`shopee_category_report`（Top500：规模/垄断集中度/平均上架天数/评论数/星级；**`shopee_site` 行为必传** VN/ID/SG/TH/MY/TW/PH/BR，实测 site=VN 有真数据）、`temu_category_report`（Top320；`temu_site` 默认 US，实测真数据）、`tiktok_category_report`（Top300；`tiktok_site` 默认 US、schema 枚举 9 站，实测真数据）——均不含产品排名；walmart 实测部分类目 ID 返回 "No relevant data"（先取合法类目 ID，无数据如实告知）。
- **Amazon**：新增 `category_low_price_products`（低价商城类目产品列表 20 条/页，仅 US 站）与 `variation_sales_trend`（ASIN 历史月销序列，实测有真数据）。
- **分析技能换装**：`category_voc`（VOC 分析指令直出）+ `product_financial_analysis`（返回财务测算指令：BOM/一次性投入/头程尾程/平台费/广告/退货/单件毛利/盈亏平衡/回本周期/ROI/24 个月现金流框架）替代退役的 `*_skill` 后缀件（`category_voc_basedata` 数据件保留、仍配对使用）；`product_report` 服务端已下架，文档同步移除。
- **参数增强**：`product_reviews` 新增 `page`（**行为必填**，每页 100 条）；`product_trend` 新增 `period`（`Monthly` 默认/`Daily`，以 schema 枚举为准）与 `query_start`/`query_end`（yyyy-MM-dd 时间窗，最早回溯 24 个月、须 end≥start；按月缺省最近 24 个月、按日缺省最近 180 天）。
- **工具计数**：根端点 127→**132**、amazon 54→**55**、walmart 20→**21**、shopee 18→**19**、tiktok 19→**20**、temu 10→**11**（1688/mercado/social 不变）；tool-matrix/bridge 静态表/fixtures 经 sync_manager 再生。
- 来源：每日保健参数级 drift 巡检触发（audit 抓 2 参数差→活探针扩查揭出 8 新 3 撤），无广场需求单。

## [2026-12-02] — v5.2.13（VOC 买家声音分析对 + 产品财务测算指令）

- **Amazon 新增分析技能指令三件（活 schema 2026-12-02，root+amazon 双端点）**：`category_voc_skill` + `category_voc_basedata`（VOC 买家声音分析对：先取指令再取类目月销 Top200 数据，按指令产出主题级 VOC JSON——痛点/满意驱动/使用场景/跨品类对比，产品数 <10 的分类忽略、只分析最大的前 5 个分类）；`product_financial_analysis_skill`（产品财务测算指令，`product_name` 必填，配合 category_search_from_product_name/product_search_from_name/product_customers_say/category_report 使用）。三件均实测有真数据（指令 Markdown/数据 doc 返回）。
- **站点参数行为必传同款陷阱**：`category_voc_skill`/`category_voc_basedata` 需 `amz_site`、`product_financial_analysis_skill` 需 `site`——缺则服务端报「Please specify the site」；amazon.md 已按行为面记载（`product_customers_say` 独一份用 `site` 的表述同步修正为两件共用）。
- **工具计数**：根端点 124→**127**、amazon 51→**54**，其余端点不变；tool-matrix/bridge 静态表/fixtures 经 sync_manager 再生（Marker 格式）；`probe_endpoints.py --matrix` 增加格式守卫（Marker 格式跳过重写，根治双写者打架）。
- 来源：每日保健工具级 drift 巡检自动触发（root 124→127），无广场需求单。

## [2026-12-01] — v5.2.12（Antigravity 适配 + Schema 同步）

- **Antigravity（Google）接入**：`platform_utils` 新增 `get_antigravity_config_dir()` / `get_antigravity_mcp_config_path()` / `detect_all_agent_envs()`；`detect_agent_env()` / `get_agent_config_dir()` 支持 `~/.gemini/config`、`~/.gemini/antigravity` 与 `ANTIGRAVITY_*` / `AGY_*` 环境。多环境并存时安装器按环境逐一输出（不再只报 `multiple`）。
- **安装器安全写入 Antigravity MCP 配置**：`install.py --target antigravity` 合并写入 `~/.gemini/config/mcp_config.json`——写前备份 `mcp_config.json.bak-<时间戳>`、保留已有 MCP 服务、只写 `"url"`（禁 `httpUrl`/`baseUrl`/旧版 `/sse`）、Key 回显掩码，并打印 `agy mcp add` 快捷命令；`--antigravity-platform` 可选分平台端点与 `--antigravity-server-name` 自定义服务名。
- **Windows 依赖安装健壮化**：改用 venv 解释器 `python -m pip` 安装依赖（部分环境 `Scripts/pip.exe` 启动器静默失败）。
- **Schema 同步**：`sync_manager.py full` 对齐服务端 124 工具（4 新增 + 6 参数变更），bridge 静态表 / tool-matrix / fixtures 已再生。
- 文档：`SKILL.md`、`references/onboarding.md` 增补 Antigravity 配置位、字段禁忌与终端沙箱提示。
- 新增 `tests/test_antigravity.py`（临时目录仿真，不触碰真实配置）。

## [2026-11-30] — v5.2.11（必填放宽 + 站点参数行为必传）

- **三工具必填集变化（活 schema 2026-11-30）**：`category_products` 三必填放宽为 `node_id`（`query_start`/`query_date` 转可选，合并历史 Top100 用——须成对传、跨度 3–40 天、最长回溯近 2 年、最新到 T-2，IN/AU/SA 不支持）；`keyword_list` 的 `keyword_category` 转可选（取值 1=核心词 2=场景词 3=目标人群词 4=品牌词 5=属性词 6=痛点词 7=对比词 8=测评词 9=其他，逗号分隔 OR 逻辑，schema 现内嵌取值说明）；`temu_product_search` 必填收敛为 `node_id`。
- **站点参数行为必传（活调用实测）**：`category_products` 需 `amz_site`、`keyword_list` 需 `keyword_support_site`、`temu_product_search` 需 `site`——缺则服务端报「Please specify the site」；带站点参数实测可调通（前两者返回真数据、temu 过校验）。amazon.md / temu.md 已按行为面记载。
- **桥接静态表同步**：`keyword_list` 必填放开（不再强制 `keyword_category`）、`temu_product_search` 补必填 `node_id`，与线上 schema 对齐。
- 工具数不变（root 124 / amazon 51），tool-matrix 已从服务端再生。
- 来源：每日保健参数级 drift 巡检自动触发，无广场需求单。

## [2026-11-21] — v5.2.10（类目实时产品列表）

- **Amazon 新增 `category_products_extended`**（类目实时产品列表：`node_id` 必填/`page`/`amz_site`，分析类目大盘与长尾市场；`category_products_extended_report` 的实时姊妹件）。2026-11-21 活 schema 验证；实测返回 "No data available"，数据回填中如实标注。
- 工具数：根端点 123→**124**、amazon 50→**51**，其余端点不变。tool-matrix 已从服务端再生。
- **`category_products` 必填参数收紧**（活 schema 2026-11-21：`node_id` → `node_id`+`query_start`+`query_date` 三必填，历史区间起止 yyyy-MM-dd）；amazon.md 已同步。参数级审计只比参数名集合不比必填性，此收紧由审核官直连活 schema 抓出。
- 来源：每日保健 drift 巡检自动触发（root 123→124），无广场需求单。

## [2026-11-20] — v5.2.9（全平台积分结算口径 · R-20261120-001）

- **计费口径切换（王童需求单）**：全平台开放数据（API / CLI / MCP）用量统一以「积分」结算、各通道通用。免费体验包：**200 积分 / 7 天**（无优惠码）、**500 积分 / 7 天**（有优惠码）——README / SUPPORT / references/onboarding.md / 平台包模板（builder）/ install.py / healthcheck.py 全部同步。
- **消耗描述换积分**：原 Request 计量端点按 **1 Request = 5 积分**（本技能文档内的调用计费说明同步换算；MCP 工具描述中的积分数为服务端原文，保持不变）。
- 原 MCP 积分类工具消耗不变（专利 450/150/60 积分等既有标注维持）。

## [2026-11-20] — v5.2.8（SP 广告结构 + 类目扩展报告 + 热词榜类目过滤）

- **Amazon 新增 `product_sp_ad_structure`**（竞品 SP 广告结构反推：`asin` 必填/`page`/`site`，返回关键词/广告组/campaign 及首次记录时间）。2026-11-20 实测**有真数据**（瑜伽垫 ASIN 返回完整 doc 结构）。
- **Amazon 新增 `category_products_extended_report`**（类目市场快照：聚合 Best Sellers Top100+月销门槛以上 listing，非实时产品数据；`node_id` 必填/`rank_range`/`amz_site`）。同日实测调用报服务端错误，如实标注待服务端修复。
- **热词族新增 `keyword_category` 过滤参数**（`keyword_list` / `keyword_list_from_history` / `category_keywords` 三工具）：按关键词类目过滤、多类目英文逗号分隔；取值见官方分类表（schema 未内嵌枚举）；调用需带 `keyword_support_site`。桥接静态表三工具已同步线上版。
- 工具数：根端点 121→**123**、amazon 48→**50**，其余端点不变。tool-matrix 已从服务端再生。
- 来源：每日保健双 drift 巡检自动触发（工具级 +2 / 参数级 +1），无广场需求单。

## [2026-11-19] — v5.2.7（Mercado Libre 首个业务工具上线）

- **Mercado 端点首个业务工具 `mercado_product_search_from_keyword`**（关键词搜品，实时查询、20 条/页、仅巴西站 site=401；参数 `keyword` 必填/`page`/`site`，不传 site 报「Please specify the site」）。2026-11-19 活 schema 验证；当前账号数据包未开——实测返回 "No data available"，如实标注（mercado.md 预写的复查清单已照单执行）。
- 工具数：mercado 端点 1→**2**，根端点 120→**121**，其余端点不变。tool-matrix 已从服务端再生。
- 来源：每日保健 drift 巡检自动触发（root 120→121），无广场需求单。

## [2026-11-10] — v5.2.6（分发包去二进制 · SkillHub 兼容）

- **根包剔除 2 张流程图 PNG**（`references/workflows/workflow-flowchart-CN/EN.png`）：官方 SkillHub 上传闸禁一切二进制文件；两图在包内零引用（流程图文档 `flowchart-CN/EN.md` 本身为 mermaid 文本版，智能体消费的就是文本），剔除零内容损失。根包 92→90 文件，全包零二进制。
- 平台包与 GitHub 仓不受影响（GitHub 可载二进制，PNG 留仓供在线浏览）；广场同步上架 90 文件变体。
- 功能与 v5.2.5 完全一致（工具数 root 120 / amazon 48）。

## [2026-11-10] — v5.2.5（product_search 参数反向改写根治 + 静态 schema 全量对齐线上）

- **根因修复（Kimi Code 报障）**：桥接曾把现行参数 `keyword` 反向改写为废弃 `search_name`（`product_search`），服务端静默忽略后返回默认热销榜——看似成功、数据与请求无关。三层齐修：
  1. `sorftime_bridge.py` 静态 schema 与线上 tools/list 再生对齐（`product_search` 27 参数、`product_search_from_history` 28 参数，均以 `keyword` 为现行名）；
  2. `mcp_client.py` PARAM_ALIASES 纠正候选序——别名纠正只允许「旧名→新名」方向（search_name→keyword），现行名不再降级到废弃名；
  3. schema-store 缓存加 30 天保鲜期，超龄快照自动弃用回退静态表（本机实测 9-07 过期缓存曾压过正确静态表）。
- **同款漂移全量清零**：新增 `scripts/audit_static_schemas.py`（静态表 vs 线上参数集审计，drift 退出码 2），首跑揪出 7 个工具同款滞留（`product_trend` 的 `product_trend_type→type` 改名、`product_search_from_name`/`walmart_product_search_from_name` 缺 `query_type`、`category_report` 缺日期参数等），全部同步线上版，审计清零。
- **修复附带**：`_load_schemas` 文件读取补 `encoding="utf-8"`（Windows GBK 默认曾致中文 schema 读取崩溃）。
- **回归**：规范化单测 8 项全过（keyword 原样保留/from_history 同款/legacy 显式兼容/3 个线上合法 search_name 工具不误改/新参数入表）；真实 MCP 验收 `product_search {"keyword":"ice maker","amz_site":"US"}` 返回 20 条冰格·制冰类相关商品，无 `keyword→search_name` 日志，无默认热销榜。
- 线上三个本就使用 `search_name` 的工具（potential_product / ali1688_similar_product / reddit_post_search）不受影响，实测未误改。
- 工具数无变化（root 120 / amazon 48）。

## [2026-11-06] — v5.2.4（自然语言找词 + 卖家档案 + Quora 重挂 amazon）

- **Amazon 新增 `keyword_search_from_name`**（自然语言找词：描述产品→匹配热搜词摘要数组，2 积分/次、20 条/页；参数 `name`/`keyword_support_site`/`page`）。2026-11-06 活 schema 验证通过；数据铺量中——6 组合法入参实测均返回 "No data available"（含 site=US 与描述性长词），按 v4.0.0 seller_search 先例如实标注，不冒充可用。
- **Amazon 新增 `seller_detail`**（卖家档案：名称/国籍地区/上线时间/在售商品数/feedback 数量/省市等；参数 `name` 必填、`query_type`、`amz_seller_site`）。同上：schema 已验、数据铺量中（Gaiam/Anker/Amazon 多组实测 "No data available"）。
- **Quora 三件套重新挂回 amazon 端点**（服务端 2026-10-27 摘除、2026-11-06 重新挂载，`probe_endpoints.py --matrix` 当日实测；social 端点不变）。v5.2.0 的「amazon 已不挂载」口径按当日事实更新。
- 工具数：根端点 118→**120**、amazon 43→**48**（40 原生 + 3 专利 + 2 新 + 3 Quora）；其余端点不变（walmart 20 / shopee 18 / tiktok 19 / temu 10 / 1688 7 / mercado 1 / social 7）。tool-matrix 已从服务端再生（Sync time 2026-11-06 09:06）。
- 来源：根/平台端点 `tools/list` 活探针 + `tools/call` 实测（2026-11-06）；本次为 drift 巡检自动触发发版（无广场需求单）。

## [2026-10-27] — v5.2.0（专利三件套 + Product Content + 日销量趋势）

- **Amazon 新增专利三件套**（2026-10-27 活 schema + CLI 真数据双验）：`patent_search_from_image`（图搜外观专利，450 积分/最多 100 条；`query_mode` 实际必传，不传返回 null）/ `patent_search_from_keyword`（关键词/公司名/人名/公告号/申请号查专利，60 积分/单页≤30，可按专利类型·法律状态·国家·申请人·分类过滤）/ `patent_request`（专利详情，150 积分、同一公告号同账号首次计费后续免费）；数据源智慧芽（zhihuiya），字段含 LOC/IPC/CPC/GBC 分类、法律状态、申请/公开/预估到期日与专利图组
- **Walmart / Shopee 各 +1 `*_product_content`**（单品内容素材：全图链接/产品属性/变体详情；Shopee 另含店铺优惠券与店铺位置）——walmart 19→20、shopee 17→18
- **Amazon `product_trend` 新增 `DailySalesVolume`（日销量趋势）枚举**；`keyword_search_results` 补 `position_type`（0 全部/1 自然位/2 仅广告）
- **Quora 归属修正**：amazon 端点已不再挂载 Quora 三件套（2026-10-27 实测），文档改为 social + 根端点提供
- 全平台根端点工具数 113→**118**；8 个平台包同源重建

## [2026-10-27] — v5.2.3（根 SKILL 路由行残留）

- 根 SKILL.md「Platform Knowledge Router」Amazon 行去掉 Quora、补专利检索（与 44 行及 amazon.md 口径一致）

## [2026-10-27] — v5.2.2（根 SKILL 两处漏改）

- 根 SKILL.md（手维护，非 builder 生成）：工具数注记 2026-10-10→2026-10-27；Quora 口径改为「根端点也提供，amazon 端点已不挂载」（与 amazon.md 一致）

## [2026-10-27] — v5.2.1（发布后审核修正）

- `references/tool-matrix.md` 用 `scripts/probe_endpoints.py --matrix` 从服务端**重新再生**（此前仅改了计数行、表格仍为旧工具集：amazon 段残留 Quora 三件套、缺专利；walmart/shopee 仍 19/17）——现全段与活端点一致（root 118 / amazon 43 / walmart 20 / shopee 18 …）
- builder 两处：social 包 `related` 残留「Quora 与 amazon 端点双侧同挂」改为现口径；平台包同步注记的实测日期由写死的 2026-10-10 改为 2026-10-27
- 专利口径补出处：数据源=智慧芽（专利图链域名 zhihuiya.com 实测）；「同一公告号同账号首次查询计费、后续免费」出自 MCP 工具描述原文

## [2026-10-13] — v5.1.3（双站表述精度）

- 双站注册表述统一为已验证口径：在哪一站注册就使用该站签发的 Account-SK，该 Key 在全部平台端点通用、配额共享，各站资费以其页面标示为准（SKILL.md / SUPPORT.md / onboarding.md 三处同步）
- onboarding 话术纪律补充：资费差异问题引导用户查看各站页面，不代官方作价格承诺

## [2026-10-12] — v5.1.0 ~ v5.1.2（官方直营 · 国内外双站注册）

- **官方直营注册入口**：注册话术只服务用户动作（注册 → 取 Account-SK → 交回配置），不含机制解释；已有 Key 时不出现任何注册引导
- **双站并列**：大陆站 open.sorftime.com（手机号/微信扫码，人民币付费）与国际站 open-intl.sorftime.com（邮箱/Google 注册，PayPal/Stripe 付费）——SKILL.md、onboarding.md（国内中文/国际英文两版三步话术）、README.md、平台包 README 全部同步
- **官网一键配置双站可用**：两站均设「MCP 服务」页（/mcp），按平台勾选生成的配置指令形态一致
- **全链路口径一致**：安装引导、体检修复提示、首次运行提示、未配置提示、伪工具（Key 轮换）提示、排障表——凡涉及注册或取 Key 之处均为双站口径

## [2026-10-10] — v5.0.3（包内文档与脚本过滤对齐）

- 平台包 SKILL.md Scripts 表按平台过滤（包内不含的引擎不再列出，杜绝死命令）；tiktok 包补 discover_tiktok 入口行
- 平台包 scripts-guide 顶部加包级注（跨平台引擎示例属总技能，本包执行会报文件不存在）
- 构建器 docstring 与过滤行为对齐
## [2026-10-10] — v5.0.2（平台包脚本净化 + 措辞收尾）

- 平台包不再随带其他平台的专属脚本（picker/analyst→Amazon、walmart_*→Walmart、discover_tiktok→TikTok），消除跨平台脚本误导；总技能（全平台包）保留全部脚本
- SKILL.md Onboarding/Environment 两处安装命令补 Windows `python` 提示
## [2026-10-10] — v5.0.1（通道 A 范围修正）

- 通道 A（原生 MCP）知识层范围澄清：数据查询走宿主原生 MCP 工具；批量脚本（picker/monitor 等）内部经技能 bridge 取数、仍需本地 Key（届时跑一次 install.py 即可）——SKILL.md/onboarding/平台包 README 三处同步
- onboarding 连通性验证示例改用全端点通用的 `common_usage_query`；平台包工具清单「其他平台」改为动态生成（含 mercado、不含本包）；生成节间空行修正；README 官方下载位表述如实（换链进行中）
## [2026-10-10] — v5.0.0（双通道接入 + 官网一键配置对齐 + 安装体验重做）

- **双通道数据接入（自动分流）**：通道 A=宿主原生 MCP 服务（官网 MCP 页「一键配置」配置的 `sorftime-<平台>` 系 streamableHttp 服务，服务名与平台包同名）——已配置时本技能自动作为知识层（平台文档/参数 traps/选品方法论/批量脚本），不再要求重复配 Key；通道 B=技能内置 bridge（默认，install.py 一键配置）。官方指令原文（单选/多选两种形态）入 `references/onboarding.md`
- **总技能定位确立**：本技能=全平台总技能+官方分发单元；8 个平台包为同源平台专版，同名对齐官网原生服务名，共存迭代
- **安装体验重做**：每个平台包新增用户 README（技能目录放置对照表+Windows `python` 提示+三步开始+官网一键配置入口）；仓库 README 新增 Install 段
- **平台包工具清单改为端点专属视图**：不再携带全端点矩阵（曾导致跨平台工具误调用），顶部声明本包可用范围与跨包获取方式
- **脚本平台适用性标注**：引擎脚本覆盖 Amazon/Walmart，其余平台 MCP 直调（SKILL.md Scripts 表与 scripts-guide 注明）
- onboarding 排障表补 Windows `python3`→`python` 条目
## [2026-10-10] — v4.0.6（文档勘误）

- social 平台指南分页参数说明补全（`quora_question_search` 支持 `page`）

## [2026-10-10] — v4.0.5（社交平台文档完善 + 发布包精简）

- social 平台指南补全 Quora 三件套工具表与双平台工作流（Reddit/Quora 链路同构，问答平台痛点表述更具体）
- 发布包不再包含仓库内部 QA 手册（含开发环境路径，与技能使用无关）

## [2026-10-10] — v4.0.4（网络兼容性 + 输出健壮性）

- **probe 网络访问标准化**：遵循 http_proxy/https_proxy/no_proxy 环境变量的标准代理解析（未设置则直连），与 bridge 行为一致——需要代理出网的网络环境（企业网/校园网）不再连接失败
- **控制台输出编码健壮化**：异常终端/重定向流下探活输出不中断
- social 端点新增 Quora 三件套（与 amazon 端点双侧同挂，Reddit+Quora 共 7 工具），相关文档与平台包计数同步

## [2026-10-10] — v4.0.3（文档口径统一）

- probe 输出在端点配置异常时结构化降级（完整输出全部端点结果，不中断）
- mercado 页状态与实测对齐（通用配额工具可调用，业务工具待账号开通）；walmart/shopee/tiktok 文档工具计数口径统一「N 业务 + 通用配额」；README 配额工具名更新
## [2026-10-10] — v4.0.2（配额工具服务端改名适配 + 诊断输出优化）

- **usage_query → common_usage_query（服务端当日改名并铺满 9 端点）**：probe/healthcheck 改为动态探测端点工具清单里可用的配额工具名（两个名字都认）；文档口径统一为「全端点通用配额工具」；各平台页/构建器工具数刷新为 10:45 实测（各端点 +1=通用配额工具，mercado 0→1）
- **probe `call_tool` 恢复 Mcp-Session-Id 传播**（配额查询依赖会话头），保留全部异常与非 JSON 响应防护
- **healthcheck 端点解析结构化降级**：敌意 SORFTIME_MCP_URL / platform.json 触发白名单阻断时输出结构化 error 检查项（含修复指引），不再裸 traceback——`--json` 消费方始终拿到完整 JSON
## [2026-10-10] — v4.0.1（端点安全加固）

- **端点解析安全镇流（单点收口）**：`get_mcp_url()` 对任何来源（环境变量 `SORFTIME_MCP_URL` / 包内 `config/platform.json` / 默认值）的解析结果强制 host 白名单（仅 `mcp.sorftime.com`），被篡改的 env/config 直接抛错阻断，凭证不再可能经新路径（healthcheck/probe/sync_manager）静默外发——与 bridge `_assert_official_url` 同一安全模型
- **probe 配额查询加固**：`call_tool` 全链异常与非 JSON 响应防护，配额查询失败不影响 9 端点探活主流程
- **构建器 fail-fast**：平台包 frontmatter 四处替换（name/description/trigger/version）失配即构建中止，杜绝包以错误身份静默产出
## [2026-10-10] — v4.0.0（MCP 按平台拆分适配 + 架构重构）

- **平台拆分适配**：Sorftime MCP 拆分为 8 平台端点（amazon/walmart/shopee/tiktok/temu/1688/mercado/social），根端点保留全平台兼容（113 工具=8 端点并集，2026-10-10 实测）。端点解析链：`SORFTIME_MCP_URL` 环境变量 > 包内 `config/platform.json` > 根端点（`utils/env_config.get_mcp_url()`，bridge/sync_manager 统一走它）
- **平台分发包**：新增构建器 `build/build_packages.py`——从本仓单一事实源产出 8 个自包含平台包（sorftime-amazon/walmart/shopee/tiktok/temu/ali1688/mercado/social，各含平台定制热层+平台知识页+全量脚本+端点预置），清单 `build/dist/manifest-<ver>.json`；同一把 Account-SK 全端点通用，key 仍存用户级 `~/.sorftime/env`
- **热层重构（渐进披露）**：SKILL.md 58KB→7KB——onboarding 话术/Walmart 工具表/TikTok 指南/内容质检/脚本指南全量下沉 `references/`（onboarding/gotchas/scripts-guide/content-quality + platforms/ 8 页）；方法论卡与闭环工作流原位保留
- **TikTok 工具族服务端改名适配**：旧 7 工具全部下线，新 18 工具上线（`*_request`/`*_search_from_name` 规范）；同参等价改名进 mcp_client 自动映射，行为不等价的不映射（干净报错优于错参失败）；`tiktok_product_search` 已存在（30+ 筛选），新增店铺/达人/品牌/视频/话题标签五大搜索族
- **新工具接入**（文档+实测标注）：`usage_query` 配额查询（无参，credit_left）/ `category_low_price_search` 低价商城类目分析 / `product_content` Listing+A+ 内容拆解 / `seller_search(_from_name)` 卖家搜索 / `quora_*` 三件套（挂 amazon 端点）——其中 seller/quora 实测暂无返回数据（数据覆盖铺设中，如实标注）
- **参数口径更新**：`product_search` 搜索参数 `search_name`→`keyword`；`keyword_detail` 站点参数统一为 `amz_site`（其余 keyword 族仍为 `keyword_support_site`）；`category_report_from_history` 已从端点下线
- **新脚本**：`scripts/probe_endpoints.py`（9 端点探活+工具清单+配额；`--matrix` 再生 tool-matrix.md 按端点分组）；healthcheck 升级为端点感知（任意端点握手+伪工具 key 失效检测+credit_left 内嵌）；tool-matrix.md 按端点再生（113 工具带必填参数）
- **Amazon 参数陷阱表按活 schema 重写**；mercado 端点已上线（0 工具，按账号数据包开通）与 social 端点（Reddit 三件套）入档
## [2026-09-20] — v3.7.0-channel.1（安全模型显性化）

- **出站域名白名单**：bridge 新增 `ALLOWED_OUTBOUND_HOSTS=("mcp.sorftime.com",)` 与 `_assert_official_url()`——凭证仅发往官方 MCP 端点，任何非白名单主机立即抛错（代码级强制）
- **命令执行全量显性化**：所有 subprocess 调用点显式 `shell=False`+argv 断言；ASIN/站点输入新增正则白名单校验器（`^[A-Z0-9]{10}$` / `^[A-Z]{2}$`）；execv 引导路径注释固化（包内派生，非用户可控）
- **新增 SECURITY.md**：逐点位的命令执行/凭证流向/文件写入安全说明（供审核与自动分析器直接取用）
- **工作流输出目录安全规范**：category/platform 必须 slug 化+realpath 前缀校验（closed-loop-selection.md）
- 依赖安装：仅显式安装步骤（install.py），运行期零 pip install
## [2026-09-18] — v3.6.2-channel（渠道合作版）

面向合作渠道分发的专用版本，功能与官方版一致，另含：
- **渠道注册入口**：默认推荐渠道专属注册链接（经其注册的账号归属合作渠道，功能与价格和官网完全一致，也可官网直连注册——引导时如实告知，由用户自选）
- **注册引导流程优化**：仅在未配置 Key 时引导注册；已有 Key 直接一键配置并验证，不做多余提示
- **安装与兼容性修复**：全新环境下安装器无法完成依赖安装的问题；Python 3.10–3.12 全版本兼容
- **工具集更新至 97 个**：新增 Reddit 社媒舆情三件套、五平台类目树与按名搜索等 12 个工具
- **安全加固**：移除维护类工具与内部模块，发布包仅含用户功能面；文档与配置全面脱敏

## [2026-09-07] — v3.6.2 (tool sync 86→97 + healthcheck auth-detection fix)

### Updated
- **Tool matrix synced to server (97 tools, +12/-1)**: new — `reddit_comment_request` / `reddit_post_request` / `reddit_post_search` (Reddit social listening, passthrough), `ali1688_category_tree`, `shopee_category_tree`, `temu_category_tree`, `tiktok_category_tree`, `tiktok_similar_product_detail`, `walmart_category_tree`, `walmart_category_search_from_name`, `walmart_product_search_from_name`, `product_search_from_name`; removed — `tiktok_category_name_search`.
- SKILL.md / README.md tool-count references updated (86 → 97); platform coverage now notes Reddit.

### Fixed
- **healthcheck.py false-positive "Connect OK"**: server-side auth failures (`isError: true` / "Authentication required" / `NotAuthorization` / `"error": true`) arrive as normal text with returncode 0 — a stale or rotated key reported a green check. These markers now fail the check.

All notable changes to Sorftime Seller Agent.

---

---

> Earlier release history is available in the public repository.
