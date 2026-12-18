# Glama TDQS Audit & Scoped-Endpoint Optimization Plan (`sorftime-seller-agent`)

> **Snapshot note**: the tool counts below were captured on 2026-12-16 (133 root / 56 Amazon tools). As of 2026-12-18 the live root endpoint exposes **147** tools (67 Amazon). The TDQS diagnosis and the scoped-endpoint recommendation still apply.

**Current Baseline (Observed on Glama `io.github.DannylydST/sorftime-seller-agent`, Snapshot: `2026-12-16 UTC`)**:
- **Connector TDQS**: **`C` (`2.9 / 5.0`)** across `133` scored tools (`meanTdqs: 3.3`, `minTdqs: 2.3`)
- **Sub-scores**: `completeness: 4 / 5`, `disambiguation: 3 / 5`, **`toolCountAppropriateness: 1 / 5`**
- **Server Listing Health**: `Healthy (100.0%)`, `glama.json` verified, MIT License verified

---

## 1. Root Cause of `C (2.9 / 5.0)` — Why Root Endpoints Penalize Tool Appropriateness

Glama's Tool Definition Quality Score (TDQS) directly flags exposing **`133` tools on one flat root server** (`https://mcp.sorftime.com`):
1. **Surface size penalty (`toolCountAppropriateness: 1/5`)**: Root server exposes `133` tools, well above Glama's 25-tool threshold for a single agent surface.
2. **Naming variance across platforms**: Root tools mix omitted Amazon prefixes (`product_search`, `category_report`) with prefixed platform tools (`tiktok_product_search`, `walmart_product_detail_by_product_id`, `shopee_del_favorite_keyword`), and mix `request` / `detail` / `report` / `search` synonyms.
3. **Parameter & alias variance**: Tool parameters vary slightly across endpoints (e.g., `amz_site` vs `site`, `search_name` vs `keyword`), lowering `disambiguation` (`3 / 5`).

---

## 2. How Domain-Scoped Endpoints Already Solve 7/8 Surfaces (`<= 25` Tools)

Switching users and registry profiles to the existing 8 domain-scoped `streamable-http` endpoints drops every specialized surface near or below Glama's `25`-tool threshold while sharing one `Account-SK`:

| Scope | Endpoint URL | Tool Count (`2026-12-14` Verified) | Meets `<= 25` Target | Knowledge Reference |
|---|---|---:|:---:|---|
| Root (Compatibility Fallback) | `https://mcp.sorftime.com` | `133` | No (`1/5` score driver) | [SKILL.md](../SKILL.md) |
| Amazon | `https://mcp.sorftime.com/amazon` | `56` | Split into read vs monitor sub-profiles if needed | [references/platforms/amazon.md](../references/platforms/amazon.md) |
| Walmart | `https://mcp.sorftime.com/walmart` | `21` | **Yes (`<= 25`)** | [references/platforms/walmart.md](../references/platforms/walmart.md) |
| TikTok Shop | `https://mcp.sorftime.com/tiktok` | `20` | **Yes (`<= 25`)** | [references/platforms/tiktok.md](../references/platforms/tiktok.md) |
| Shopee | `https://mcp.sorftime.com/shopee` | `19` | **Yes (`<= 25`)** | [references/platforms/shopee.md](../references/platforms/shopee.md) |
| TEMU | `https://mcp.sorftime.com/temu` | `11` | **Yes (`<= 25`)** | [references/platforms/temu.md](../references/platforms/temu.md) |
| 1688 | `https://mcp.sorftime.com/1688` | `7` | **Yes (`<= 25`)** | [references/platforms/ali1688.md](../references/platforms/ali1688.md) |
| Social (Reddit & Quora) | `https://mcp.sorftime.com/social` | `7` | **Yes (`<= 25`)** | [references/platforms/social.md](../references/platforms/social.md) |
| Mercado Libre | `https://mcp.sorftime.com/mercado` | `2` | **Yes (`<= 25`)** | [references/platforms/mercado.md](../references/platforms/mercado.md) |

---

## 3. Actionable Roadmap to Reach Tier `A` on Glama

1. **Publish / highlight scoped connector listings first**: Prioritize the `<= 25`-tool scoped connectors (`/walmart`, `/tiktok`, `/shopee`, `/temu`, `/1688`, `/social`) in documentation and Glama submissions so `toolCountAppropriateness` jumps from `1/5` toward `5/5`.
2. **Standardize schema descriptions at server origin (`mcp.sorftime.com`)**:
   - Ensure every required field explicitly specifies enum values, format examples (`YYYY-MM-DD`, domain code), and expected empty-result vs parameter-error distinction.
   - Normalize tool verb descriptions so `*_request` vs `*_detail` vs `*_report` state exact return granularity (single entity summary vs historical array vs market aggregate) to lift `disambiguation` (`3 -> 5`).
3. **Keep progressive disclosure strict in skill docs**: Keep `SKILL.md` minimal (`12.4 KB`) and route agents directly to `references/platforms/*.md` (`47.2 KB`) only for the requested marketplace.
