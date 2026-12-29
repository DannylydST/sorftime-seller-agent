# Sorftime Seller Agent — See How Winning Sellers Make Money Before You're Too Late

<p align="center">
  <img src="assets/hero-extension.png" alt="Sorftime — AI-powered Amazon product research, competitor analysis, keyword research, and marketplace intelligence for 6 platforms" width="100%">
</p>
<p align="center"><em>10 years of top-seller playbooks &amp; methodologies · 40+ global marketplaces · 160+ data dimensions · Backed by Sorftime's AI data supply chain</em></p>

<p align="center">
  <img src="assets/platform-logos.png" alt="Amazon · Walmart · TikTok Shop · Shopee · TEMU · 1688" width="100%">
</p>

> **Built by active cross-border sellers running our own global stores on this exact MCP stack daily.** Backed by 10 years of top-seller playbooks and 22 multi-dimensional methodologies. Uncover low-PPC Hidden Profit Index niches (most launches still use low, controlled PPC; true zero-PPC only happens in select long-tail pockets), rival Sponsored Products ad playbooks, 1688-to-retail price gaps, and pre-deposit design-patent or shopper return traps — in 1 AI prompt instead of $200–$300/mo of dashboard hopping.
>
> Open source (MIT). Works with Claude Code, Codex, Cursor, Google Antigravity, OpenClaw, and any MCP-compatible AI agent across Amazon, Walmart, TikTok Shop, Shopee, TEMU, 1688, Mercado Libre, and Reddit/Quora.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![GitHub Release](https://img.shields.io/github/v/release/DannylydST/sorftime-seller-agent?label=Release&color=blue)](https://github.com/DannylydST/sorftime-seller-agent/releases/latest)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)](https://python.org)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey)]()
[![Live Seller Intel](https://img.shields.io/badge/Live%20Seller%20Intel-Margin%20%C2%B7%20Ads%20%C2%B7%20Patents-orange)]()
[![Free Trial](https://img.shields.io/badge/Free%20Trial-500%20Credits%20%287d%29-brightgreen)](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp)
[![Agent-Agnostic](https://img.shields.io/badge/Agent-Claude%20%7C%20Codex%20%7C%20Cursor%20%7C%20Antigravity%20%7C%20OpenClaw-purple)]()
[![Sorftime Seller Agent MCP server](https://glama.ai/mcp/servers/DannylydST/sorftime-seller-agent/badges/score.svg)](https://glama.ai/mcp/servers/DannylydST/sorftime-seller-agent)

> 🎁 **New accounts**: [Claim 500 free credits / 7 days (2.5× standard, MCP & CLI shared) →](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) (opens the portal sign-in page — click **Sign up** with email or Google, then activate via Stripe or PayPal on Quick Start).
> 💎 **Existing accounts**: enter code **`DANNYVIP`** on Purchase Points for **+5,000 credits/mo (+20%)** on the `$29.9/mo` plan or **+10% bonus** on 1-year packs (`$29.9+`; excludes `$9.9` first-order special).

<p align="center">
  <img src="assets/company-intro.png" alt="Sorftime — The most comprehensive overseas e-commerce data company globally. 97% market segment coverage across global platforms. Real-time consumer trend insights from social media. Core philosophy: marketplace data reflects transactions that already happened, social media reveals demand that is brewing." width="100%">
</p>

---

## 7 Questions Global Sellers Ask Before Launching or Scaling

1. **Low, Controlled PPC Launches (Hidden Profit Index)**: *"Find Amazon US niches with high Hidden Profit Index where new listings capture organic sales on low, controlled PPC (with near-zero ad spend only in select long-tail pockets)."*
2. **3.7★ Low-Review Breakout**: *"Find high-selling Amazon items under 4.0★ with weak listings and summarize the top 2 fixable 1–3★ shopper complaints."*
3. **Overnight APEX Design-Patent Trap**: *"Screen this product image and keyword for active US/EU design patents before I wire a factory deposit."*
4. **Silent 6-Month Return-Rate Killer**: *"Pull the last 6 months of shopper return-reason clusters and negative review spikes for this demand niche."*
5. **Same 1688 SKU, Cross-Platform & Fee-Cliff Spread**: *"Match this SKU on 1688 for factory quotes and carton specs, compare Amazon vs Walmart retail pricing, and check FBA landed margin."*
6. **TikTok Shop Velocity → Amazon Spillover**: *"Find rising TikTok Shop product/video surges and check if Amazon search demand is starting to inflect."*
7. **Reverse-Engineer Rival SP Ad Structure**: *"Pull this competitor ASIN's Sponsored Products keyword, ad-group, and campaign map."*

---

## Built on Multi-Platform Data, 160+ Dimensions & 22 Analysis Methodologies

What powers daily seller decisions:

1. **Continuously Expanding Multi-Platform Coverage**: Amazon, Walmart, TikTok Shop, Shopee, TEMU, 1688, Mercado Libre, and Reddit/Quora — new platforms and endpoints are added regularly. Run `python scripts/probe_endpoints.py` to check live availability anytime.
2. **10 Years of Top-Seller Experience · 160+ Data Dimensions**: Sales history, organic-vs-ad traffic share, Sponsored Products ad structures, 1–3★ shopper reviews, return-reason clusters, design patents, and 1688 factory quotes in one unified stack.
3. **10 Years of Top-Seller Playbooks (22 Multi-Dimensional Methodologies)**: Full-set index ranking (`references/methodology-cards/`) with zero hard-threshold cliff effects — e.g. Hidden Profit Index, Low-Review Winner, Cross-Platform Price-Gap, and Pre-Deposit Risk Screening.

> **Note on platform-scoped endpoints**: Loading the full multi-platform toolset uses more model context window. Connect to a platform-scoped endpoint (`/amazon`, `/walmart`, `/tiktok`, `/shopee`, `/temu`, `/1688`, `/social`, `/mercado`) when working on a single marketplace.

---

## 📦 Install (3 steps)

**1. Put the skill folder into your AI tool's skills directory** (keep the folder intact):

| Tool | Directory |
|---|---|
| Claude Code | `~/.claude/skills/` (Windows: `C:\Users\<you>\.claude\skills\`) |
| ZCode | `~/.zcode/skills/` |
| OpenClaw | your active workspace's skills directory |
| Other Agent-Skills-compatible tools | that tool's skills directory |

**2. Get your Account-SK** — international developers register at [open-intl.sorftime.com (500-credit referral link)](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) (opens the sign-in screen — click **Sign up** with email or Google; activate **500 credits / 7 days**, `2.5×` default `200`, via Stripe or PayPal on Quick Start; existing accounts enter code `DANNYVIP` on Purchase Points for `+5,000/mo` `+20%` on `$29.9/mo` or `+10%` on 1-year packs `$29.9+`). Mainland China users can register at [open.sorftime.com](https://open.sorftime.com) (phone/WeChat, CNY). Then open Quick Start or the **MCP Service** page → copy your **Account-SK**. One subscription covers all platforms; usage is billed in credits across all channels (`1` Request = `5` credits on former Request-metered endpoints).

**3. Tell your AI**: *"Configure Sorftime for me, my key is <paste Account-SK>"* — it installs, verifies, and runs your first query. Manual alternative: `python scripts/install.py --key <KEY>` (Windows: use `python`, not `python3`).

Prefer the official one-click path? The **MCP Service** page generates a copy-paste instruction for your AI (single- or multi-platform), configuring native MCP servers named `sorftime-<platform>` — this skill then automatically serves as the knowledge layer for data queries (no extra key setup needed; batch scripts still want a one-time local key via install.py).

**Skill family**: this repo is the **all-platform master skill**; the official download slot `oss.sorftime.com/download/skill/sorftime-mcp.zip` is being updated to this build (it currently serves an older v3.x). Platform-specific editions (`sorftime-amazon`, `sorftime-walmart`, `sorftime-shopee`, `sorftime-tiktok`, `sorftime-temu`, `sorftime-ali1688`, `sorftime-mercado`, `sorftime-social`) are built from the same source — same Account-SK works everywhere.

---

## 🔑 Configure `SORFTIME_MCP_KEY` (Claude Code, Cursor & Antigravity)

`SORFTIME_MCP_KEY` holds your Account-SK credential provisioned from [open-intl.sorftime.com](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) (international, Email/Google sign-up with **500 credits / 7 days** via this referral link — activate via Stripe or PayPal; existing users enter `DANNYVIP` for `+20%` monthly / `+10%` 1-year packs) or [open.sorftime.com](https://open.sorftime.com) (Mainland China).

> **Install & portal note**: International users should register on [open-intl.sorftime.com](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) (click **Sign up** if redirected to the sign-in screen). There is **no** `npx -y sorftime-seller-agent` npm package — install from Git (`python3 scripts/install.py`) or connect directly via Streamable HTTP MCP (`https://mcp.sorftime.com/?key=<YOUR_ACCOUNT_SK>`). Full walkthrough: [Claude Code / Cursor / Codex MCP Setup Wiki](https://github.com/DannylydST/sorftime-seller-agent/wiki/Claude-Code-Cursor-Codex-MCP-Setup) · [Full AI Reference (`llms-full.txt`)](llms-full.txt).

### 1. Persist `SORFTIME_MCP_KEY` locally (`~/.sorftime/env`)

```bash
# Unattended installer — saves SORFTIME_MCP_KEY to ~/.sorftime/env and registers MCP config
python3 scripts/install.py --unattended --key <YOUR_ACCOUNT_SK>

# Or set in your current shell session (macOS / Linux):
export SORFTIME_MCP_KEY="<YOUR_ACCOUNT_SK>"

# Windows PowerShell:
$env:SORFTIME_MCP_KEY = "<YOUR_ACCOUNT_SK>"
```

### 2. Streamable HTTP MCP config for Claude Code, Cursor & Google Antigravity

Add `sorftime` to `.mcp.json` (Claude Code), `~/.cursor/mcp.json` (Cursor), or `~/.gemini/antigravity/mcp_config.json` (Google Antigravity):

```json
{
  "mcpServers": {
    "sorftime": {
      "type": "streamable-http",
      "url": "https://mcp.sorftime.com/?key=<YOUR_ACCOUNT_SK>"
    }
  }
}
```

For lower tool-selection noise, replace the root URL with any platform-scoped endpoint: `https://mcp.sorftime.com/amazon`, `/walmart`, `/shopee`, `/tiktok`, `/temu`, `/1688`, `/mercado`, or `/social` (appending `?key=<YOUR_ACCOUNT_SK>`).

---



<details>
<summary>Release History (v4.0.0 – v5.2.20)</summary>

## 🆕 What's New (December 18, 2026) — v5.2.20: Consumer & Unmet Demand, Related Exposure, Shop Search (15 New Tools)

- **🆕 15 new tools on the root endpoint (132 → 147)** — Amazon 55 → 67, Shopee 19 → 20, TikTok Shop 20 → 21, TEMU 11 → 12:
  - **Amazon consumer demand family (10)**: `consumer_demand_market_search`, `consumer_demand_search`, `consumer_demand_product_request`, `unmet_demand_request`, `unmet_demand_search_from_name`, `unmet_demand_trend`, `unmet_demand_keywords`, `unmet_demand_review_insights`, `unmet_demand_return_reasons`, `unmet_demand_top_products` — demand-side market discovery with a shared `demand_id` (US-only; real data verified through the matching CLI endpoints on 2026-12-18).
  - **Amazon +2**: `global_consumer_preference_analysis` — MCP-only global consumer preference analysis template (`product_name` / `product_definition`, no site parameter; live MCP call returned the rendered template on 2026-12-18; supersedes v5.2.18's `multisite_launch_global`, which is no longer in the live tool list); `related_product_exposure` — exposure in other products' detail-page related positions over the last 7 days (ad and organic hosts, variation family included, live data). Shared `product_reviews` filters `query_startdt` (yyyy-MM-dd start) and `star` (1–5, 10=negative 1–3 stars, 11=positive 4–5 stars, comma-separated) remain in the live schema.
  - **Platforms +3**: Shopee `shopee_shop_search` (search shops by name / product ID / brand, live data), TikTok `tiktok_shop_query` (search sellers by store name / product ID, live data), TEMU `temu_shop_search` (documented; live returns `Code=11 No data available` — data backfilling).
- **🔄 Schema refresh**: `tool-matrix.md`, bridge static schemas and test fixtures regenerated via `sync_manager.py`; 6 existing tool descriptions refreshed.
- **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (December 14, 2026) — v5.2.18: 11-Site Global Launch Planner & Amazon Review Filtering

- **🌍 11-Site Global Launch Planner (`multisite_launch_global`)**: New Amazon & root-endpoint analysis framework comparing product forms, price bands, and shopper demand across 11 sites (Amazon `US / GB / DE / FR / JP / CA / SA / BR` + Shopee `MY / ID / TH`) paired with 1688 supplier verification (root 132 → **133 tools**, amazon 55 → **56**).
- **⭐ Amazon Review Filtering (`product_reviews`)**: Added optional `star` (`1–5`, `10`=1–3 stars negative, `11`=4–5 stars positive, comma-separated e.g. `1,2,3`) and `query_startdt` (`yyyy-MM-dd`) parameters for targeted review mining. **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (December 9, 2026) — v5.2.17: Zero-Binary Package Guard & Official MCP Registry Automation

- **🌐 Official MCP Registry live (`io.github.DannylydST/sorftime-seller-agent`)**: Published via GitHub Actions OIDC (`server.json` + `.github/workflows/publish-mcp.yml`) with `v5.2.16` and `v5.2.17` (`isLatest: true`) active at [registry.modelcontextprotocol.io](https://registry.modelcontextprotocol.io/v0.1/servers?search=sorftime).
- **📦 Zero-binary root package builder**: Removed two unreferenced workflow PNG files from source and added fail-closed `assert_no_binaries()` checks in `build/build_packages.py` + `build/build_root_package.py`. Tooling scope remains **132 MCP tools** across **8 platform-scoped endpoints** (`55` Amazon tools). **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (December 4, 2026) — v5.2.16: Category Market Reports on All Platforms + Direct Analysis Skills

- **📊 `*_category_report` on 4 platforms** (Walmart / Shopee / TEMU / TikTok): category market statistical reports — sales scale, monopoly concentration, review/star averages, platform-specific extras (WFS fee & seller share on Walmart, listing days on Shopee). TEMU & TikTok live-verified with real data; Walmart & Shopee call-verified (data coverage varies by category).
- **🇺🇸 Amazon**: `category_low_price_products` (low-price store product list, 20/page, US-only) and `variation_sales_trend` (monthly sales history by ASIN — live data).
- **🗣️ Analysis skills reshaped**: `category_voc` + `product_financial_analysis` now serve the analysis instructions directly (the `*_skill` variants retired); `product_reviews` requires `page`; `product_trend` adds daily granularity (`period=Daily`) and a date window (earliest 24 months back). Root endpoint: 127 → **132 tools**; amazon: 54 → **55**. **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (December 2, 2026) — v5.2.13: Category VOC Analysis & Product Financial-Analysis Skills

- **🗣️ `category_voc_skill` + `category_voc_basedata`** (Amazon): voice-of-customer analysis pair — fetch the VOC analysis instructions, then the category's top-200 products by monthly sales, and produce the structured VOC JSON (pain points, satisfaction drivers, usage scenarios, cross-category comparison).
- **💰 `product_financial_analysis_skill`** (Amazon): product financial-analysis instructions for a product name + site, to run with the product-data tools.
- Pass the marketplace site (`amz_site` / `site`) — the server rejects calls without it. Root endpoint: 124 → **127 tools**; amazon: 51 → **54**. **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (December 1, 2026) — v5.2.12: Google Antigravity Support

- **🔌 Antigravity auto-detected & configured**: the installer recognizes Google Antigravity (`~/.gemini/config`) alongside Claude Code / OpenClaw / Cowork, and `install.py --target antigravity` safely merges the `sorftime` server into `~/.gemini/config/mcp_config.json` — timestamped backup first, existing MCP servers preserved, `url` field only (no `httpUrl`/`baseUrl`/`/sse`).
- **🧩 Schema re-synced** against the live server (124 tools). **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (November 30, 2026) — v5.2.11: Loosened Required Params & Marketplace-Site Requirement

- **🔓 Required params loosened**: `category_products` now needs only `node_id` (`query_start`/`query_date` optional — for combining historical Top 100); `keyword_list`'s `keyword_category` filter is now optional (values 1-9, comma-separated, OR logic); `temu_product_search` requires `node_id` only.
- **🌐 Marketplace site param required at call time**: pass `amz_site` (US/GB/DE/FR/IN/CA/JP/ES/IT/MX/AE/AU/BR/SA) to `category_products`, `keyword_support_site` to `keyword_list`, `site` (`US`/`EU`) to `temu_product_search` — the server rejects calls without it. Live-verified with real data.
- Tool count unchanged (root 124 / amazon 51). **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (November 21, 2026) — v5.2.10: Category Realtime Product List

- **📊 `category_products_extended`** (Amazon): realtime product list of a category — for analyzing both the overall market and the long tail. Live schema-verified; data backfilling (returns "No data available" for now — reported honestly).
- Root endpoint: 123 → **124 tools**; amazon: 50 → **51**. **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (November 20, 2026) — v5.2.8: SP Ad Structure & Category Snapshot

- **📢 `product_sp_ad_structure`** (Amazon): reverse-engineer a competitor's Sponsored Products ads — keywords, ad groups, campaigns and first-seen timestamps by ASIN. Live-verified with real data.
- **📊 `category_products_extended_report`** (Amazon): category market snapshot aggregating Best Sellers Top100 + listings above a monthly-sales threshold (not real-time; server-side error on call for now — reported honestly).
- **🏷️ `keyword_category` filter** added to `keyword_list` / `keyword_list_from_history` / `category_keywords` — filter trending keywords by category (comma-separated, per the official category table).
- Root endpoint: 121 → **123 tools**; amazon: 48 → **50**. **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (November 19, 2026) — v5.2.7: Mercado Libre Search Goes Live

- **🏪 First Mercado Libre business tool**: `mercado_product_search_from_keyword` — real-time keyword product search, 20 items/page, Brazil site only (`site=401`). Live schema-verified; data pending account package activation (returns "No data available" for now — reported honestly).
- Root endpoint: 120 → **121 tools**; mercado endpoint: 1 → 2. **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (November 10, 2026) — v5.2.5: Keyword Parameter Fix & Static-Schema Sync

- **🐛 Fixed reverse parameter rewrite**: the bridge was rewriting the current `keyword` parameter of `product_search` to the retired `search_name` (stale static schema + over-eager alias), which the server silently ignored and returned an unrelated default best-seller list. `keyword` now passes through untouched; legacy `search_name` callers are still auto-corrected to `keyword`.
- **🧹 9 tool schemas regenerated from the live server** (`product_search`, `product_search_from_history`, `product_trend`, `keyword_trend`, `category_report`, `*_search_from_name`, `ali1688_product_search`) — plus a 30-day freshness guard on the local schema cache and `audit_static_schemas.py` (static vs live drift gate) so this class of staleness can't hide again.
- Tool counts unchanged (root 120 · amazon 48). **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (November 6, 2026) — v5.2.4: Natural-Language Keyword Search & Seller Profiles

- **🔍 `keyword_search_from_name`** (Amazon, 2 credits): describe a product in natural language and get matched trending keywords (20 per page). Live schema-verified; data coverage is backfilling (returns "No data available" for now — reported honestly).
- **🏪 `seller_detail`** (Amazon): full seller profile by name or ID — nationality/region, launch date, product count, feedback volume, province/city. Same backfill status.
- **♻️ Quora trio re-mounted on the Amazon endpoint** (server-side: removed 2026-10-27, restored 2026-11-06; social endpoint unchanged). Root endpoint: 118 → **120 tools**; amazon endpoint: 43 → **48**.
- **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (October 27, 2026) — v5.0–v5.2: Patent Suite, Dual-Site Registration & Dual-Channel Access

- **⚖️ Amazon patent suite (v5.2.0)**: 3 live-verified tools — `patent_search_from_image` (design-patent image search, up to 100 hits with similarity scoring; `query_mode` effectively required), `patent_search_from_keyword` (keyword / company / inventor / publication-number search, filterable by patent type, legal status, country, applicant, classification), and `patent_request` (full detail by publication number — LOC/IPC/CPC classes, legal status, dates, patent figures). Data via Zhihuiya.
- **📦 Richer product & keyword data (v5.2.0)**: `walmart_product_content` and `shopee_product_content` (complete image sets, attributes, variant details; Shopee adds shop coupons & location); `product_trend` gains `DailySalesVolume`; `keyword_search_results` gains `position_type` (all / organic / ads only). Root endpoint: 113 → **118 tools**.
- **🌏 Official dual-site registration (v5.1)**: international [open-intl.sorftime.com](https://open-intl.sorftime.com) (email/Google, PayPal/Stripe — primary for global developers) and mainland China [open.sorftime.com](https://open.sorftime.com) (phone/WeChat, CNY). Register on whichever site suits you — its Account-SK works across ALL platform endpoints with a shared quota; each site's pricing is shown on its own page.
- **🔌 Dual-channel data access (v5.0.0)**: Channel A — one-key configure the official `sorftime-<platform>` native MCP services from the site's **MCP Service** page; this skill auto-detects them and serves as the knowledge layer (data queries need no local key; batch scripts still want a one-time key via install.py). Channel B — the built-in bridge via `install.py` (default). Auto-routed; no config juggling.
- **🧱 Same-source platform packages**: all 8 platform editions rebuild from this single repo (fix once, rebuild all); each ships a user README with a 3-step quickstart.
- **[Full changelog →](CHANGELOG.md)**

---

## 🆕 What's New (October 10, 2026) — v4.0.0: Platform-Split Endpoints & Modular Packages

- **🌐 MCP split by platform (8 endpoints)**: Sorftime MCP now ships one endpoint per platform — `mcp.sorftime.com/{amazon|walmart|shopee|tiktok|temu|1688|mercado|social}` — with the root endpoint kept as the all-platform compatible default (118 tools = exact union of the 8 endpoints at that time; 120 as of 2026-11-06). One Account-SK works across all endpoints with a shared quota. Endpoint resolution: `SORFTIME_MCP_URL` env > per-package `platform.json` (generated from `config/platforms.json`) > root.
- **📦 Platform packages via a single-source builder**: `build/build_packages.py` generates 8 self-contained skill packages (`sorftime-amazon`, `sorftime-walmart`, `sorftime-shopee`, `sorftime-tiktok`, `sorftime-temu`, `sorftime-ali1688`, `sorftime-mercado`, `sorftime-social`) from this repo — each with a platform-tailored hot layer, its own platform knowledge page, and a pre-wired endpoint. Fix once, rebuild all.
- **🧠 Knowledge restructured for progressive disclosure**: SKILL.md shrinks 58KB → 7KB; onboarding scripts, per-platform tool tables, gotchas, content QA and script guides move into `references/` (8 new `references/platforms/*.md` pages). The model reads what it needs, when it needs it.
- **🎵 TikTok suite fully renamed server-side (breaking)**: the old 7 tools are retired; 18 new tools ship under the `*_request` / `*_search_from_name` convention — now with product search (30+ filters) plus five new search families: **shops, authors, brands, videos, hashtags**. Same-args renames are auto-remapped; behavior-changed tools fail cleanly instead of mis-calling.
- **✨ New Amazon capabilities (verified live)**: `common_usage_query` (quota balance, zero-arg, every endpoint; briefly named `usage_query` early on), `category_low_price_search` (Amazon Haul low-price-mall category intelligence), `product_content` (listing bullets/A+ content/shopper-focus teardown), `seller_search` + `seller_search_from_name` (40+ seller filters), and the Quora intel trio. `seller_search`/`quora_*` are live but still backfilling data coverage (verified no-data across 3 valid param sets each — reported honestly).
- **🔧 New ops tooling**: `scripts/probe_endpoints.py` — one-command health check across all 9 endpoints with tool counts and credit balance, `--matrix` regenerates the tool matrix grouped by endpoint. `healthcheck.py` is now endpoint-aware (works on any platform endpoint, detects rotated keys via pseudo-tools, shows remaining credits).
- **[Full changelog →](CHANGELOG.md)**

</details>

---

## 🔍 Try & Inspect on Glama

[![Sorftime Seller Agent MCP server](https://glama.ai/mcp/servers/DannylydST/sorftime-seller-agent/badges/score.svg)](https://glama.ai/mcp/servers/DannylydST/sorftime-seller-agent)

Inspect the verified listing on [Glama MCP Servers](https://glama.ai/mcp/servers/DannylydST/sorftime-seller-agent) before installing locally:

- Browse all 147 MCP tools and review the quality & health score
- Test the server online directly via [MCP Inspector](https://glama.ai/mcp/inspector)

---

## 🆕 What's New (August 10, 2026)

- **🎯 v3.6.0 Instruction Priority — Obey the Seller**: Precise instructions execute **directly** (no routing, no methodology cards, no lens imposition) — ask for "product_search yoga mat sorted by sales, data only" and you get exactly that, unfiltered and unembellished. Ambiguous/exploratory requests still get the guided flow. The Closed-Loop workflow is now an **opt-in reference** (runs only via `/goal`/`/loop` or explicit request); daily queries never enter it.
- **🔇 Risk folding for pros**: `pro`/`factory`/`brand` profiles collapse the risk table to a footnote + one-line 🔴hard hints (`--show-risks` to expand); `newbie`/`grower` keep full warnings + safe-shortlist. Risk stays advisory — never blocks, never hides.
- **🛡️ v3.5.0 Advisory Risk Model** — The 4-tier risk system is now **advisory, not blocking**. Products are **never hidden**. Every result carries a risk badge (`🔴hard`/`🟡capital`/`🟠ops`/`⚠️trap`/`🟢safe`) with a specific warning, surfaced AFTER the results. The seller — or an independent review agent — makes the final call. This kills the false-positive blocking other tools suffer from: non-slip yoga mats are no longer "apparel", alcohol wipes are no longer "chemicals", microwave-safe containers are no longer "large appliances". Matches the skill's own "no hard thresholds, full-set ranking" principle.
- **🧐 Independent Shortlist Review** — New `scripts/review_shortlist.py` runs a deterministic second-opinion (category-relevance, margin sanity, IP/trademark, review anomalies, seasonal windows, compliance red flags) emitting `GO / CAUTION / NO-GO`. SKILL.md §1.1.5 adds a **mandatory post-selection review protocol**: Layer 1 script + Layer 2 fresh-context independent sub-agent red-team. `picker.py --json` wires discovery → review seamlessly.
- **🔀 mcp SDK 1.x/2.x dual-support** — The local bridge now runs natively on **both** mcp 1.x and 2.x (version-branched Server API, per the official 2.0 migration guide), plus a self-heal guard for unsupported SDK majors. No more "MCP 2.0 not yet supported" errors on any device — the skill self-repairs on first start.
- **🧪 Agent-level verified** — 3 independent agents exercised the skill end-to-end (beginner blue-ocean, pro competitor teardown, Walmart discovery), surfacing and fixing real doc-vs-code gaps (keyword-pollution false-GO, non-existent `--mode` refs, `product_reviews` pagination).
- **[Full changelog →](CHANGELOG.md)**

<details>
<summary>August 4, 2026 updates</summary>


- **🔄 Closed-Loop Product Selection Workflow** — The flagship end-to-end pipeline. Covers product discovery → supply chain → financial analysis → risk assessment → **7-member independent AI Seller Review Panel** → Go/No-Go deliverable → post-launch monitoring. Dual-path (HPI Product-First + Market-First with auto-routing). 6 business models, 7 platform adapters. One command: `/goal /sorftime-seller-agent Execute Closed-Loop Product Selection for yoga mats on Amazon US. Seller: beginner, $10000, private-label.` [Wiki](https://github.com/DannylydST/sorftime-seller-agent/wiki/Closed-Loop-Product-Selection-Workflow) · [Case Study](https://github.com/DannylydST/sorftime-seller-agent/wiki/Workflow-Case-Study)
- **🤖 7-Member Independent Seller Review Panel** — GO/CAUTION/NO-GO verdicts are no longer algorithmic thresholds. 7 independent AI sub-agents, each role-playing a different seller perspective (Peer, Mentor, Conservative, Opportunity, Platform Specialist, Financial Auditor), vote on every product with weighted scoring. Platform Specialist and Financial Auditor hold veto power. Panel may override algorithm. Validated: 20 rounds, 82.7% avg adoption.
- **💾 Data Persistence** — Every phase auto-saves to `${SORFTIME_OUTPUT_DIR}`. 9 files per run: raw API data, P&L calculations, panel votes, self-contained Markdown deliverable, copy-paste-ready monitoring command. Cross-platform.
- **📊 product_traffic_terms field trap documented** — The `exposure_position` field ("Organic"/"Ad"/"Ad,Organic") is the correct way to assess organic traffic. The non-existent `organic_searched_percentage` field returns false zeros. Now hard-coded into the skill's gotchas.

<details>
<summary>August 3, 2026 updates</summary>

- **🧠 HPI 5D Signal Scoring workflow** — Built-in skill workflow. Finds products with low ad dependency, low reviews, stable pricing, growing sales, and climbing BSR. 10 categories tested, 71 verified products.
- **⚡ 58 Loop & Goal templates** — [Wiki](https://github.com/DannylydST/sorftime-seller-agent/wiki/Loop-Goal-Command-Templates) with ready-to-run commands. HPI verified shortlist, full-market blind scan, category cross-mining.

</details>

<details>
<summary>July 31, 2026 updates</summary>

- **🛡️ MCP 2.0 compatibility hardened**, **📚 Wiki live**, **1688 factory sourcing**, **Shopee regional marketplaces**, **Amazon + Walmart audit**.

</details>

---

## ⚡ Quick Start

### 1. Create a free account
**Registration**: International users sign up via [open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) (Email / Google; activate **500 credits / 7 days**, `2.5×` default `200`, via Stripe or PayPal on Quick Start); Mainland China users can sign up at [open.sorftime.com](https://open.sorftime.com) (Phone / WeChat, CNY). Existing international accounts can enter code `DANNYVIP` on Purchase Points for **+5,000 credits/mo (+20%)** on `$29.9/mo` or **+10% bonus** on 1-year packs (`$29.9+`; excludes `$9.9` first-order special), shared across MCP, CLI, and API.

### 2. Install
```bash
git clone https://github.com/DannylydST/sorftime-seller-agent.git
cd sorftime-seller-agent
python3 scripts/install.py
```

### 3. Ask your AI
```
"Find blue ocean products in yoga mats on Amazon US for a beginner"
"Analyze this Amazon competitor: ASIN B07H9PZDQW — traffic keywords, pricing, sales trend"
"Calculate my Amazon FBA profit: price $29.99, cost $8.50, weight 1.2lb"
"Pull Shopee MY phone case category Top 20 — who's selling, what prices, brand share"
"Compare this product's price between Walmart and Amazon"
```

---

## 👤 Who Is This For

| If you are a… | You can… |
|---|---|
| **Amazon FBA seller** | Product discovery, competitor reverse-ASIN, keyword research, profit calculator, listing audit, review mining |
| **Walmart marketplace seller** | Category scanning, keyword ranking, product trend tracking, cross-platform price gap analysis (Walmart vs Amazon) |
| **Shopee / TikTok Shop / TEMU seller** | Category research, market analysis, product trend monitoring, shop competitor intelligence |
| **Dropshipper / arbitrage seller** | Cross-platform price comparison, 1688 factory sourcing, multi-marketplace opportunity scanning |
| **E-commerce agency / VA** | Batch competitor analysis, keyword library building, automated monitoring for clients |

---

## 🧠 What You Can Do

|     | Use Case | Example Prompt |
|-----|----------|---------------|
| 🔍 | **Amazon Product Research** | "Find blue ocean kitchen products under $30 on Amazon US for a beginner seller" |
| 💎 | **Hidden Profit Index** ⭐ | "Scan the yoga mat category — surface products with high hidden profit potential that other tools miss" |
| 🎯 | **Competitor Analysis (Reverse ASIN)** | "Break down ASIN B07H9PZDQW — monthly sales, traffic keywords, pricing history, FBA fees" |
| 🔑 | **Amazon Keyword Research** | "What are the best long-tail keywords for yoga mats? Show search volume and competition" |
| 💰 | **Amazon FBA Profit Calculator** | "Calculate FBA profit: $29.99 selling price, $8.50 unit cost, 1.2lb weight" |
| 📊 | **Market & Category Analysis** | "Analyze the blender category on Amazon US — brand monopoly, pricing trends, market gaps" |
| 🏪 | **Shopee Market Research** | "Pull Shopee MY phone case category Top 20 — brands, pricing bands, shop types, sales distribution" |
| 🛒 | **Walmart Product Research** | "Find blue ocean products on Walmart US under $25 with low review counts" |
| 🎬 | **TikTok Shop Intelligence** | "Show me top-selling TikTok Shop US beauty products and their video authors" |
| 📈 | **Automated Price & Sales Monitoring** | "Watch ASIN B07H9PZDQW and alert me when price drops below $15 or sales spike 50%" |
| 🌏 | **Cross-Platform Arbitrage** | "Find products priced 30%+ higher on Walmart than Amazon US — low competition on Walmart side" |

---

## 🤔 Why This Exists

Amazon sellers spend **$29–$229/month** on marketplace research tools. You log into dashboards, click through menus, export CSV files, then manually analyze in spreadsheets.

**Worse — most tools only show you what you ask for.** Filter by minimum reviews, filter by minimum price, sort by sales. A product with 13 reviews, 106 units/month, healthy margins, and zero ad competition gets filtered out before you ever see it. That's the product you should be looking at.

**Sorftime Seller Agent replaces that workflow with conversation — and finds the products other tools hide from you.**

```
Before: Log in → navigate → click → export → analyze manually  (15–30 min)
After:  "Find blue ocean yoga mat products on Amazon US" → results in 20 seconds
```

---

## 🆚 How It Compares

| | Traditional Seller Tools | **Sorftime Seller Agent** |
|---|-------------------------|--------------------------|
| **Interface** | GUI dashboards | **AI conversation (natural language)** |
| **Platforms** | Amazon only (typical) | **6 platforms** — Amazon, Walmart, TikTok Shop, Shopee, TEMU, 1688 |
| **Data depth** | Basic product metrics | **160+ dimensions + 20 proprietary indices** including Hidden Profit Index ⭐, Blue Ocean Finder, and 17+ methodology cards |
| **AI integration** | None — manual operation | **MCP-native** — any AI agent can query and analyze |
| **Works with** | Browser only | **Claude Code · Codex · Cursor · OpenClaw · Hermes · Pi · any MCP agent** |
| **Automation** | Manual workflows | **Agent auto-execution** — scheduled monitoring, batch analysis |
| **Pricing** | $29–$229/month | **Free trial + usage-based paid tiers** |
| **Setup** | 20+ minutes | **Under 3 minutes** |
| **Open source** | Closed source | **MIT license** — inspect, modify, contribute |

---

## 🤖 Agent-Friendly by Design

<p align="center">
  <img src="assets/agent-friendly-demo.gif" alt="Same skill running in Claude Code, Codex, Cursor, and OpenClaw — one skill, four AI agents, six marketplaces" width="100%">
</p>

**Not a Claude Code plugin. Not an API wrapper.** A self-contained MCP bridge + intelligence layer that any MCP-compatible AI agent can load and use immediately.

| Agent / IDE | Setup |
|-------------|-------|
| **Claude Code** | Auto-detected by `mcporter`, one-command install — under 3 min |
| **Codex (OpenAI)** | Import as MCP server — under 5 min |
| **Cursor** | MCP config auto-generated by `install.py` — under 3 min |
| **OpenClaw** | Native skill directory support — under 3 min |
| **Hermes / Pi / any MCP agent** | Standard `tools/list` → `tools/call` protocol — under 5 min |

**What makes it agent-agnostic:**

- **MCP-first architecture** — 147 tools across 8 domain-scoped endpoints, auto-synced with Sorftime server. Pure MCP protocol.
- **Zero agent-specific code** — No Claude-only prompts. No Cursor-only config.
- **Auto-detection** — `install.py` detects your environment and outputs the right config snippet.
- **Self-contained** — Ships with its own Python venv, bridge, cache, and schema store. Python 3.10+ is the only dependency.
- **Bilingual** — English and Chinese input, auto-routed to the right analysis pipeline.

---

## 💬 Example Conversations

### Hidden Profit Index (Sorftime exclusive ⭐)
> **You**: "Show me products quietly making money on Amazon US — the ones other tools miss."
>
> **Agent**: *[potential_product — Hidden Profit Index scan]*
> "Found a non-slip yoga mat: $29.99, 4.6 stars, **only 13 reviews, 106 units/month**. Near-zero ad competition. Price stable, category rank climbing. Every other tool filters this out because 'reviews < 50.' Hidden Profit Index: 13.44 — top of the category. Low barriers, healthy margins, real demand. The kind of product most sellers never see."

### Amazon product discovery (blue ocean)
> **You**: "Find blue ocean products in kitchen storage on Amazon US. Beginner seller, $5K budget."
>
> **Agent**: *[category scan + competition filter]*
> "5 opportunities with low brand concentration, <500 reviews on top listings, healthy margins. #1: Under-sink organizers — 15K monthly searches, only 3 competitors with >100 reviews, estimated margin 35–42%."

### Amazon competitor deep-dive (reverse ASIN)
> **You**: "Reverse ASIN B07H9PZDQW — traffic keywords, pricing strategy, sales trend."
>
> **Agent**: *[ProductDetail + TrafficTerms + CompetitorKeywords]*
> "Gaiam Yoga Block — 40K monthly sales, 4.7 stars, $18.99. Top traffic keywords: 'yoga block' (52K), 'yoga blocks 2 pack' (28K), 'cork yoga block' (15K). FBA fee: $12.82. Top competitor ASINs: B07XJ5YV8G, B09XMQ5J8W."

### Amazon FBA profitability
> **You**: "Sourcing yoga mats at $8.50. Selling at $29.99, 1.2lb. Worth it on Amazon FBA?"
>
> **Agent**: *[FBA fee estimation + profit calculation]*
> "Gross margin: 38%. Break-even: 9 units/day. Return rate sensitivity: profit stays positive up to 12% returns. Verdict: viable — proceed."

### Amazon keyword research
> **You**: "Keyword strategy for a new yoga mat listing on Amazon US."
>
> **Agent**: *[KeywordDetail + KeywordExtends + KeywordSearchResults]*
> "Top opportunities: 'extra thick yoga mat' (147K searches, low competition), 'non slip yoga mat' (98K), 'yoga mat with strap' (52K). Avoid 'yoga mat' (1.4M, saturated — Amazon Basics + Gaiam dominate)."

### Shopee category market analysis
> **You**: "Shopee Malaysia phone case market — Top 20 products, pricing bands, shop types."
>
> **Agent**: *[shopee_category_request]*
> "20 products, RM2.38–RM102.37. Ugreen Flagship Store leads with 3.5K monthly sales at RM13.90. 13 brands, all regular shops (no flagship in Top 20). 9/20 products under RM5 — low-end dominates."

### Cross-platform arbitrage (Walmart vs Amazon)
> **You**: "Find products selling 30%+ higher on Walmart than Amazon US."
>
> **Agent**: *[Cross-platform gap scan]*
> "3 products with significant gaps. 'Premium Yoga Block Set' — $34.99 Walmart vs $24.99 Amazon (40% premium). Only 3 Walmart sellers vs 12 on Amazon — low competition entry point."

---

## 🌍 Supported Marketplaces

| Platform | Data Available | Sites |
|----------|---------------|-------|
| **Amazon** | Products · Keywords · Categories · Reviews · Traffic · Trends · FBA Profit | 14 sites (US, GB, DE, FR, IT, ES, JP, CA, MX, AU, IN, AE, SA, BR) |
| **Walmart** | Products · Keywords · Categories · Traffic · Trends · Variations | US |
| **TikTok Shop** | Products · Categories · Authors · Videos · Trends | 8 sites (US, GB, ID, JP, MY, PH, TH, VN) |
| **Shopee** | Products · Keywords · Categories · Shops · Trends · Shop Intelligence | 8 sites (MY, PH, VN, TH, ID, SG, TW, BR) |
| **TEMU** | Products · Categories · Shops · Trends | US, EU |
| **1688** | Products · Variations · Similar items | CN |

---

## 📦 Installation

**Prerequisites**: Python 3.10+ · [open-intl.sorftime.com (500 free credits)](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) (international — click **Sign up**) / [open.sorftime.com](https://open.sorftime.com) (mainland China) · Any MCP-compatible AI agent

```bash
git clone https://github.com/DannylydST/sorftime-seller-agent.git
cd sorftime-seller-agent
python3 scripts/install.py     # One-click: venv, deps, MCP config
python3 scripts/healthcheck.py # Verify
```

> **Note**: There is no `npx -y sorftime-seller-agent` npm package; use Git clone + Python above or connect directly to the Streamable HTTP MCP URL (`https://mcp.sorftime.com/?key=<YOUR_ACCOUNT_SK>`).

**Platforms**: macOS · Linux · Windows (Python 3.10+)

---

## 🙋 FAQ

**Q: Is this official Sorftime?**
Yes. Built by [@DannylydST](https://github.com/DannylydST) at Sorftime Data Technology. Connects to Sorftime's official MCP API via [open-intl.sorftime.com](https://open-intl.sorftime.com) (International) or [open.sorftime.com](https://open.sorftime.com) (Mainland China).

**Q: Is it really free?**
Standard new accounts start with `200` credits / `7` days, and signing up via [this referral link](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) grants **500 credits / 7 days** (`2.5×` default — enough for `16` full 3-marketplace runs or `4` 4-layer Go/No-Go audits) once activated via Stripe or PayPal on Quick Start. Existing international accounts can enter code `DANNYVIP` on Purchase Points for **+5,000 credits/mo (+20%)** on `$29.9/mo` or **+10% bonus** on 1-year packs (`$29.9+`; excludes `$9.9` first-order special).

**Q: Which AI agents can I use?**
Any MCP-compatible agent: **Claude Code, Codex (OpenAI), Cursor, Google Antigravity, OpenClaw, Hermes, Pi**, and more. `install.py` auto-detects your environment.

**Q: Where do I get my MCP Key?**
Sign up at [open-intl.sorftime.com (500-credit link)](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) (International) or [open.sorftime.com](https://open.sorftime.com) (Mainland China) → activate your trial on Quick Start or open the **MCP Service** page → copy your **Account-SK**.

**Q: Can I use this without an AI?**
Yes — all scripts work standalone: `python3 scripts/picker.py --keyword "yoga mat"`. But AI-driven analysis with the 20 methodology cards unlocks the full value.

**Q: What methodology cards are included?**
**Hidden Profit Index, Blue Ocean Finder, Competitor Deep-Dive, Keyword Strategy, Cross-Platform Price Gap**, and 15 more. Full-ranking models — no hard thresholds that hide borderline opportunities. See `references/methodology-cards/`.

**Q: Does this work for non-US Amazon marketplaces?**
Yes — all 14 Amazon sites: US, GB, DE, FR, IT, ES, JP, CA, MX, AU, IN, AE, SA, BR. Plus Walmart US, 8 Shopee regions, 8 TikTok regions, TEMU US/EU, and 1688 CN.

---

## 🔀 Sorftime Seller Agent (MCP) vs Sorftime Data CLI

Both open-source projects draw from the same Sorftime multi-marketplace data pipeline and share one Account-SK credit pool, built for different workflows:

| Dimension | **Sorftime Seller Agent** (this repo) | **[Sorftime Data CLI](https://github.com/DannylydST/sorftime-data-cli)** |
|---|---|---|
| **Interface** | **147 MCP tools** across 8 platform endpoints | **167 API endpoints** via `sorftime api <Endpoint> '<json>'` |
| **Best For** | Conversational AI research, competitor deep-dives, VOC & financial modeling | Automated ETL pipelines, cron monitoring, batch ASIN/keyword scripts (`jq`/Python) |
| **Output Style** | Agent-ready structured markdown & methodology workflows | Deterministic raw JSON responses |
| **Runtime** | Python 3.10+ (`mcp>=1.0.0,<2.0.0`) | npm package `sorftime-cli` |

---

## 📖 Documentation

- **[Wiki](https://github.com/DannylydST/sorftime-seller-agent/wiki)** — Platform guides, methodology cards, troubleshooting, glossary
- **[Structured Docs Hub (GitHub Pages)](https://dannylydst.github.io/sorftime-seller-agent/)** — Search-friendly overview, FAQ schema, and setup links
- **[Discussions (Setup & Q&A)](https://github.com/DannylydST/sorftime-seller-agent/discussions)** — Ask setup questions and browse pinned multi-marketplace guides
- **[AI Index (`llms.txt`)](llms.txt)** · **[Full AI Reference (`llms-full.txt`)](llms-full.txt)** — Machine-readable specs and anti-drift install facts
- **[📚 Product Selection Methodology (Multi-Platform)](https://github.com/DannylydST/sorftime-seller-agent/wiki/Product-Selection-Methodology)** — The unified seller framework: shelf vs. interest-based e-commerce, resource screen → full-set ranking → validation → 3-scenario ROI → build → monitor & exit. Includes live Nov 2026 cases (iPhone 17 case CPC 2.2× in 19 months, Covers 10× seasonality, TikTok cleaning-brush creator matrices)
- **[⚡ Loop & Goal Templates](https://github.com/DannylydST/sorftime-seller-agent/wiki/Loop-Goal-Command-Templates)** — 58 automation recipes: daily monitoring, weekly refresh, monthly Hidden Profit Index scans
- **[SKILL.md](SKILL.md)** — Full skill reference: tools, parameters, gotchas
- **[CHANGELOG.md](CHANGELOG.md)** — Version history
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — How to contribute
- **[SUPPORT.md](SUPPORT.md)** — Getting help

---

## 🔧 Maintenance

### Dependencies

This skill requires **MCP SDK 1.x** (not 2.x — breaking changes). The `requirements.txt` locks to `mcp>=1.0.0,<2.0.0`.

```bash
# If you hit "MCP 2.x is not yet supported" or AttributeError on startup:
python3 scripts/install.py --upgrade

# This force-reinstalls all dependencies at the correct versions.
```

### Updating

```bash
git pull                        # Pull latest skill updates
python3 scripts/install.py      # Rebuild venv (if deps changed)
python3 scripts/healthcheck.py  # Verify everything works
```

### Troubleshooting

| Symptom | Solution |
|---------|----------|
| `AttributeError: 'Server' object has no attribute...` | `python3 scripts/install.py --upgrade` |
| `MCP 2.x is not yet supported` | `python3 scripts/install.py --upgrade` |
| `ModuleNotFoundError: mcp` | Run `python3 scripts/install.py` |
| Connection test fails | Check MCP Key, network, firewall |

---

## 📄 License

MIT © [DannylydST](https://github.com/DannylydST) · Sorftime Data Technology

---

*Built for sellers. By sellers. Across 8 marketplace & social endpoints.*
