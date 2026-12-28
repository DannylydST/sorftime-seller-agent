# US Multi-Marketplace Triangulation Example (`sorftime-seller-agent`)

Using scoped MCP endpoints (`/amazon`, `/tiktok`, `/walmart`) keeps per-platform context minimal while verifying whether strong Amazon volume is backed by healthy retail pricing or already saturated by TikTok creator supply.

---

## Scoped MCP Calls

1. **Amazon US (`https://mcp.sorftime.com/amazon`)**:
   ```json
   {"tool": "product_search_from_name", "arguments": {"amz_site": "US", "name": "led face mask", "page": 1, "query_type": 1}}
   ```
2. **TikTok Shop US (`https://mcp.sorftime.com/tiktok`)**:
   ```json
   {"tool": "tiktok_product_search_from_name", "arguments": {"site": "US", "name": "led face mask", "page": 1, "query_type": 1}}
   ```
3. **Walmart US (`https://mcp.sorftime.com/walmart`)**:
   ```json
   {"tool": "walmart_product_search_from_name", "arguments": {"name": "led face mask", "page": 1, "query_type": 1}}
   ```

---

## Live Output Summary (`sample-snapshot-2026-12-16.json`, Snapshot: `2026-12-16 UTC`)

| Marketplace | Product ID / ASIN | Price | Monthly Volume | Cross-Channel Takeaway |
|---|---|---:|---:|---|
| **Amazon US** | `B0GYCXS7W5` (XSSNVV) | `$149.99` | `7,989` | `4.8` stars (`177` reviews), `$5.94` FBA fee — strong margin headroom |
| **TikTok Shop US** | `1731029020925268225` | `$189.99` | `25` (`0`/wk) | `50` creators / `71` videos already saturated high-ticket demand |
| **TikTok Shop US** | `1732393901530517730` | `$24.90` | `88` (`30`/wk) | `1` creator / `1` video gaining organic weekly lift |
| **Walmart US** | `17408910525` | `$84.99` | `1,326` | `137` reviews with `rollback: false` — steady non-promo retail price |

See [docs/glama-tdqs-optimization.md](../../docs/glama-tdqs-optimization.md) for why scoping endpoints (`/walmart`, `/tiktok`, `/shopee`, `/temu`, `/1688`, `/social`) directly improves tool selection quality (`C 2.9/5.0` on root -> `<= 25` tools per scope).

> **Run it yourself**: Claim **500 free credits / 7 days** (`16` full 3-marketplace runs, `2.5×` standard) via [open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=github_mcp) (activate via Stripe or PayPal on Quick Start). Existing accounts get **+5,000 credits/mo (+20%)** on `$29.9/mo` or **+10%** on 1-year packs (`$29.9+`) with code **`DANNYVIP`**.
