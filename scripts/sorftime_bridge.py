#!/usr/bin/env python3
"""
Sorftime MCP Bridge
将 Sorftime 的 HTTP MCP 端点桥接为本地 stdio MCP Server

--one-shot mode: pure httpx HTTP call, does NOT import mcp (avoids Windows C-extension segfault).
Server mode: imports mcp and runs stdio server.
"""

import os
import sys
from pathlib import Path

_ONE_SHOT = "--one-shot" in sys.argv

if _ONE_SHOT:
    # ── One-shot path: no mcp import needed ──────────────────────
    import asyncio
    import json
    import httpx
    from typing import Any, Dict, List, Optional
    from utils.env_config import load_env
    from utils.platform_utils import get_venv_python

    # Stub mcp types — only referenced in function signatures, never called in --one-shot
    class _MCPStub:
        def __init__(self, *args, **kwargs): pass
    Tool = _MCPStub
    TextContent = _MCPStub
    Server = _MCPStub
    async def stdio_server(*args, **kwargs):
        if False: yield  # pragma: no cover

else:
    # ── Server path: needs mcp, redirect to venv if missing ──────
    try:
        import mcp  # noqa: F401
    except ImportError:
        venv_python = None
        try:
            from utils.platform_utils import get_venv_python
            venv_python = get_venv_python()
        except Exception:
            pass
        # Security: exec target = the skill's bundled venv interpreter, a
        # package-internal path derived from __file__ only (never user-controlled).
        if venv_python and venv_python.exists():
            if sys.platform == "win32":
                os.execve(str(venv_python), [str(venv_python), __file__] + sys.argv[1:], os.environ.copy())
            else:
                os.execv(str(venv_python), [str(venv_python), __file__] + sys.argv[1:])
        else:
            print("ERROR: mcp module not found. Run install.py first to create the virtual environment.", file=sys.stderr)
            sys.exit(1)

    import asyncio
    import json
    import httpx
    from typing import Any, Dict, List, Optional
    from utils.env_config import load_env

    # ── MCP SDK version detection — BEFORE imports, decides which Server API to use ──
    try:
        from importlib.metadata import version as _get_version
        _mcp_version = _get_version("mcp")
        _mcp_major = int(_mcp_version.split(".")[0])
    except Exception:
        _mcp_version = "unknown"
        _mcp_major = 1  # assume 1.x API shape if version is unreadable

    # Supported majors: 1.x (decorator API) and 2.x (constructor API).
    _MCP_V1 = (_mcp_major == 1)
    _MCP_V2 = (_mcp_major == 2)

    if not (_MCP_V1 or _MCP_V2):
        # Unsupported/future major (3.x, 0.x, corrupted) — fail fast with explicit guidance.
        # Dependencies are managed by the explicit install step only; no runtime pip install.
        print(f"ERROR: MCP {_mcp_version} detected — unsupported SDK major.",
              file=sys.stderr)
        print("Fix: python3 scripts/install.py --upgrade   (reinstalls mcp per requirements.txt)",
              file=sys.stderr)
        sys.exit(1)

    # ── Conditional imports per SDK major ──
    if _MCP_V2:
        # mcp SDK 2.x: constructor-based Server, ctx/params handlers, explicit Result types.
        # Ref: https://py.sdk.modelcontextprotocol.io/v2/migration
        from mcp.server import Server, ServerRequestContext
        from mcp.server.stdio import stdio_server
        from mcp.types import (
            CallToolRequestParams, CallToolResult, ListToolsResult,
            PaginatedRequestParams, TextContent, Tool,
        )
    else:
        # mcp SDK 1.x: decorator-based Server, bare return types.
        from mcp.server import Server
        from mcp.server.stdio import stdio_server
        from mcp.types import TextContent, Tool

load_env()
from utils.env_config import get_mcp_url
SORFTIME_MCP_URL = get_mcp_url()

# Security: outbound network whitelist. The MCP credential (SORFTIME_MCP_KEY) is
# ONLY ever sent to the official Sorftime MCP endpoint; no third-party, analytics
# or channel endpoint receives it. All credential-bearing calls go through
# _assert_official_url().
ALLOWED_OUTBOUND_HOSTS = ("mcp.sorftime.com",)


def _assert_official_url(url: str) -> str:
    from urllib.parse import urlparse
    host = urlparse(url).hostname or ""
    if host not in ALLOWED_OUTBOUND_HOSTS:
        raise RuntimeError(f"blocked non-whitelisted outbound host: {host} (allowed: {ALLOWED_OUTBOUND_HOSTS})")
    return url
SORFTIME_MCP_KEY = os.getenv("SORFTIME_MCP_KEY", "")

# ── 动态 Schema 加载（方案 B：全自动同步） ──
# 优先从 schema_store 加载（由 sync_manager.py 同步生成），
# 若不存在则回退到硬编码（首次安装或同步失败时兜底）

def _load_core_tools() -> list[dict]:
    """加载工具 Schema：优先动态存储，其次硬编码"""
    tools = []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from utils.schema_store import load_latest

        dynamic_tools = load_latest()
        if dynamic_tools:
            # 转换为 bridge 需要的格式（服务端 Schema 已是标准格式，直接透传）
            tools = [
                {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "inputSchema": t.get("inputSchema", {"type": "object", "properties": {}, "required": []}),
                }
                for t in dynamic_tools
            ]
    except Exception:
        pass  # 回退到硬编码

    if not tools:
        # 回退：硬编码的核心工具（首次安装或 schema_store 不可用时兜底）
        tools = list(_FALLBACK_CORE_TOOLS)

    # 始终追加本地代理工具（不在服务端 Schema 中，由 bridge 本地处理）
    raw_names = {t["name"] for t in tools}
    if "sorftime_raw_call" not in raw_names:
        tools.append({
            "name": "sorftime_raw_call",
            "description": "透传调用任意 Sorftime MCP 工具（用于访问未在 bridge 中单独注册 Schema 的工具）",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "tool_name": {"type": "string", "description": "要调用的 Sorftime 工具名称"},
                    "arguments": {"type": "object", "description": "工具参数（JSON 对象）"},
                },
                "required": ["tool_name", "arguments"],
            },
        })

    return tools


# 硬编码后备（首次安装或自动同步未运行时兜底）
_FALLBACK_CORE_TOOLS = [
    {
        "name": "ali1688_category_tree",
        "description": """Query the product category structure on the 1688 platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Optional: if specified, returns the child categories of this node_id; if not specified, returns the top-level and second-level categories. Data type: string.",
                    "type": "string",
                    "default": ""
                }
            }
        },
    },
    {
        "name": "ali1688_product_request",
        "description": """Query the product details on the 1688 platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to be queried.",
                    "type": "string"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "ali1688_product_search",
        "description": """Search product information on the 1688 platform across multiple dimensions. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Query based on a category (not limited to leaf categories); if specified, search within that category.",
                    "type": "string",
                    "default": ""
                },
                "supplier_type": {
                    "description": "Filter by supplier type, single choice. 1: Powerful merchant, 2: Super factory.",
                    "type": "integer",
                    "default": 0
                },
                "supplier_member_type": {
                    "description": "Filter by supplier member type, single choice. 1: Deep certified, 2: Non-deep certified.",
                    "type": "integer",
                    "default": 0
                },
                "rights": {
                    "description": "Filter by rights/benefits. Multiple choice, comma-separated, e.g. \"1,2,3\". 1: 7-day free return, 2: free shipping insurance, 3: ship within 48 hours.",
                    "type": "string",
                    "default": ""
                },
                "dropshipping_price_range_min": {
                    "description": "Filter products with selling price greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "dropshipping_price_range_max": {
                    "description": "Filter products with selling price less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "cumulative_sale_count_min": {
                    "description": "Filter products with cumulative sales volume greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "cumulative_sale_count_max": {
                    "description": "Filter products with cumulative sales volume less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "recent_30_day_sale_min": {
                    "description": "Filter products with sales quantity in the last 30 days greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "recent_30_day_sale_max": {
                    "description": "Filter products with sales quantity in the last 30 days less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "repurchase_rate_min": {
                    "description": "Filter products with repurchase rate greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "repurchase_rate_max": {
                    "description": "Filter products with repurchase rate less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "service_score_min": {
                    "description": "Filter products with overall service score greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "service_score_max": {
                    "description": "Filter products with overall service score less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "sku_count_min": {
                    "description": "Filter products with SKU count greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "sku_count_max": {
                    "description": "Filter products with SKU count less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "stock_count_min": {
                    "description": "Filter products with stock count greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "stock_count_max": {
                    "description": "Filter products with stock count less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "online_date_range_min": {
                    "description": "Filter products by listing start date, date format yyyy-MM-dd.",
                    "type": "string",
                    "default": ""
                },
                "online_date_range_max": {
                    "description": "Filter products by listing end date, date format yyyy-MM-dd.",
                    "type": "string",
                    "default": ""
                },
                "page": {
                    "description": "Which page of data to query, defaults to page 1.",
                    "type": "integer",
                    "default": 1
                }
            }
        },
    },
    {
        "name": "ali1688_product_search_from_image",
        "description": """Search products on the 1688 platform by image. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_url": {
                    "description": "Image URL, required. Must pass a web image URL, and the image size must not exceed 1MB.",
                    "type": "string"
                },
                "page": {
                    "description": "Which page of data to query, defaults to page 1.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "image_url"
            ]
        },
    },
    {
        "name": "ali1688_product_variations",
        "description": """Find the variation (SKU) data of a product on the 1688 platform by product ID. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to be queried.",
                    "type": "string"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "ali1688_similar_product",
        "description": """Find sourcing/wholesale suppliers for a product on the 1688 platform. Can be used to analyze the procurement cost price of a product.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "search_name": {
                    "description": "The product name to search for.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "search_name"
            ]
        },
    },
    {
        "name": "category_keywords",
        "description": """Query the list of core keywords for an Amazon subcategory, 20 records per page, including search volume, search/click conversion rates, CPC, Top 3 ASINs/brands/categories, search trends, and ABA keyword classification. The returned results may include related keywords; they are for reference only when planning keyword layout and do not represent that all of them are precise core keywords. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Query the specified sub-category market by nodeid; data type: string.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "keyword_category": {
                    "description": "Optional: filter keywords by category. Values: 1=Core term, 2=Scene word, 3=Target audience term, 4=Brand term, 5=Attribute word, 6=Pain point word, 7=Comparative term, 8=Evaluation term, 9=Other. Separate multiple values with commas (e.g. 1,2,3); multiple values are combined with OR. Leave unset to apply no category filter. ",
                    "type": "string",
                    "default": ""
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "category_low_price_products",
        "description": """Query the product list under the specified category of Amazon low-price store. A maximum of 20 products are returned per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId to query. Example: 3077038031",
                    "type": "string"
                },
                "page": {
                    "description": "Page index, starting from 1, default page 1.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Low-price store only supports US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "category_low_price_search",
        "description": """Query statistical data of Amazon low-price market categories. A maximum of 20 category records are returned per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "amz_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US"
                    ],
                    "default": "Unknow"
                },
                "page": {
                    "description": "Page index for pagination, 20 records per page. Defaults to page 1. Page starts at 1, not 0.",
                    "type": "integer",
                    "default": 1
                },
                "node_id": {
                    "description": "Optional: category NodeID, which restricts the query scope to the specified category and its sub-categories.",
                    "type": "string",
                    "default": ""
                },
                "low_price_category_product_count_min": {
                    "description": "Optional: filter categories whose low-price product count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "low_price_category_product_count_max": {
                    "description": "Optional: filter categories whose low-price product count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "low_price_category_monthly_sale_count_min": {
                    "description": "Optional: filter categories whose low-price monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "low_price_category_monthly_sale_count_max": {
                    "description": "Optional: filter categories whose low-price monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "low_price_category_monthly_sale_amount_min": {
                    "description": "Optional: filter categories whose low-price monthly sales amount is greater than or equal to this value, in the smallest unit of the local currency.",
                    "type": "number",
                    "default": 0
                },
                "low_price_category_monthly_sale_amount_max": {
                    "description": "Optional: filter categories whose low-price monthly sales amount is less than or equal to this value, in the smallest unit of the local currency.",
                    "type": "number",
                    "default": 0
                },
                "category_monthly_sale_count_min": {
                    "description": "Optional: filter categories whose overall monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "category_monthly_sale_count_max": {
                    "description": "Optional: filter categories whose overall monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "category_monthly_sale_amount_min": {
                    "description": "Optional: filter categories whose overall monthly sales amount is greater than or equal to this value, in the smallest unit of the local currency.",
                    "type": "number",
                    "default": 0
                },
                "category_monthly_sale_amount_max": {
                    "description": "Optional: filter categories whose overall monthly sales amount is less than or equal to this value, in the smallest unit of the local currency.",
                    "type": "number",
                    "default": 0
                },
                "average_ratings_count_min": {
                    "description": "Optional: filter categories whose average ratings count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "average_ratings_count_max": {
                    "description": "Optional: filter categories whose average ratings count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "average_star_min": {
                    "description": "Optional: filter categories whose average star rating is greater than or equal to this value; unit is 0.1 star, e.g. 46 means 4.6 stars.",
                    "type": "integer",
                    "default": 0
                },
                "average_star_max": {
                    "description": "Optional: filter categories whose average star rating is less than or equal to this value; unit is 0.1 star, e.g. 46 means 4.6 stars.",
                    "type": "integer",
                    "default": 0
                },
                "average_price_min": {
                    "description": "Optional: filter categories whose average price is greater than or equal to this value, in the smallest unit of the local currency.",
                    "type": "number",
                    "default": 0
                },
                "average_price_max": {
                    "description": "Optional: filter categories whose average price is less than or equal to this value, in the smallest unit of the local currency.",
                    "type": "number",
                    "default": 0
                },
                "average_weight_min": {
                    "description": "Optional: filter categories whose average weight is greater than or equal to this value; unit is 0.01 pound, e.g. 44 means 0.44 pound.",
                    "type": "integer",
                    "default": 0
                },
                "average_weight_max": {
                    "description": "Optional: filter categories whose average weight is less than or equal to this value; unit is 0.01 pound, e.g. 44 means 0.44 pound.",
                    "type": "integer",
                    "default": 0
                },
                "average_volume_min": {
                    "description": "Optional: filter categories whose average volume is greater than or equal to this value; unit is 0.01 cubic inch, e.g. 3339 means 33.39.",
                    "type": "integer",
                    "default": 0
                },
                "average_volume_max": {
                    "description": "Optional: filter categories whose average volume is less than or equal to this value; unit is 0.01 cubic inch, e.g. 3339 means 33.39.",
                    "type": "integer",
                    "default": 0
                },
                "average_online_days_min": {
                    "description": "Optional: filter categories whose average online days is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "average_online_days_max": {
                    "description": "Optional: filter categories whose average online days is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "amazon_owned_product_ratio_min": {
                    "description": "Optional: an integer from 0 to 100 representing a percentage (e.g. 40 means 40%), decimals are not supported. Filter low-price categories whose Amazon-owned product count ratio is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "amazon_owned_product_ratio_max": {
                    "description": "Optional: an integer from 0 to 100 representing a percentage (e.g. 40 means 40%), decimals are not supported. Filter low-price categories whose Amazon-owned product count ratio is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "third_party_seller_product_ratio_min": {
                    "description": "Optional: an integer from 0 to 100 representing a percentage (e.g. 40 means 40%), decimals are not supported. Filter low-price categories whose third-party seller product count ratio is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "third_party_seller_product_ratio_max": {
                    "description": "Optional: an integer from 0 to 100 representing a percentage (e.g. 40 means 40%), decimals are not supported. Filter low-price categories whose third-party seller product count ratio is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "three_month_new_product_ratio_min": {
                    "description": "Optional: an integer from 0 to 100 representing a percentage (e.g. 40 means 40%), decimals are not supported. Filter low-price categories whose new product count ratio within 3 months is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "three_month_new_product_ratio_max": {
                    "description": "Optional: an integer from 0 to 100 representing a percentage (e.g. 40 means 40%), decimals are not supported. Filter low-price categories whose new product count ratio within 3 months is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "three_month_new_product_sale_ratio_min": {
                    "description": "Optional: an integer from 0 to 100 representing a percentage (e.g. 40 means 40%), decimals are not supported. Filter low-price categories whose new product sales ratio within 3 months is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "three_month_new_product_sale_ratio_max": {
                    "description": "Optional: an integer from 0 to 100 representing a percentage (e.g. 40 means 40%), decimals are not supported. Filter low-price categories whose new product sales ratio within 3 months is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                }
            }
        },
    },
    {
        "name": "category_name_search",
        "description": """Query Amazon sub-category markets by name, returning the NodeID and Name of matching sub-categories.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category_name": {
                    "description": "The name of the category market to query.",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "category_name"
            ]
        },
    },
    {
        "name": "category_products",
        "description": """Query the Amazon category BestSeller Top100 product list. Based on the category's Top100 products. For AI agents to analyze the market pattern of top products in the category, price band distribution and new product launch rhythm. For more complete category data and long-tail category analysis, use category_products_extended. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId",
                    "type": "string"
                },
                "query_start": {
                    "description": "Optional, format: yyyy-MM-dd. To combine historical Top 100 products, specify this parameter as the query start time. The longest available range is the last 2 years; valid day span range is 3 - 40 days. Must be specified together with query_date; returns an empty result if provided alone. Not supported on IN, AU, SA. Example:2026-08-01",
                    "type": "string",
                    "default": ""
                },
                "query_date": {
                    "description": "Optional, format: yyyy-MM-dd. To combine historical Top 100 products, specify this parameter as the query end time. The most recent available is 2 days before the current date; valid day span range is 3 - 40 days. Must be specified together with query_start; returns an empty result if provided alone. Not supported on IN, AU, SA. Cost: 10 requests per call for real-time queries; for historical queries, 10 requests per 3-day span (rounded up), capped at 50 requests per call. Example:2026-08-10",
                    "type": "string",
                    "default": ""
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "category_products_extended",
        "description": """Amazon category products. This is real-time product data. Returns the product list of a category, for analyzing both the overall category market and its long-tail market. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId.",
                    "type": "string"
                },
                "page": {
                    "description": "Page number, starting from 1. If pageSize is not provided, each page has a fixed 100 items.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "category_products_extended_report",
        "description": """Amazon category market overview. This is a snapshot, not real-time product data. The snapshot is generated by aggregating the category product pool (Best Sellers Top100 plus all listings with monthly sales volume above 10) into monthly-sales tiers and storing the result. The snapshot is updated weekly, and the tool returns the latest one. Use it to analyze both the overall category market and its long-tail market.\r\n (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId",
                    "type": "string"
                },
                "rank_range": {
                    "description": "Monthly-sales tier to report. Allowed: 1 = 1-100, 2 = 101-200, 3 = 201-400, 4 = 401+, 5 = 1-400, 6 = all (the whole product pool). Example:1",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "category_report",
        "description": """Query Amazon category market statistics report. Based on the category's Top100 products. For AI agents to evaluate whether the category market is worth entering, whether it is overly monopolized, and whether there is a high return risk. For more complete category data and long-tail category analysis, use category_products_extended_report.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId. Example:7073960011",
                    "type": "string"
                },
                "query_start": {
                    "description": "Query start date, format yyyy-MM-dd. Optional. Combine historical Top100 products, maximum available for nearly 2 years. Valid span: 3-40 days. Example:2026-08-01",
                    "type": "string",
                    "default": ""
                },
                "query_date": {
                    "description": "Query end date, format yyyy-MM-dd. Optional. Combine historical Top100 products, latest available up to 2 days before current date. Valid span: 3-40 days. Example:2026-08-10",
                    "type": "string",
                    "default": ""
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "category_search_from_product_name",
        "description": """Search Amazon sub-category markets related to a given product category name (e.g. air fryer, phone power bank); returns data sorted by sales volume in descending order. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_name": {
                    "description": "Required: the product category name to search (e.g. air fryer, phone power bank).",
                    "type": "string"
                },
                "month_sales_volume_min": {
                    "description": "Optional: filter sub-category markets whose monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "month_sales_volume_max": {
                    "description": "Optional: filter sub-category markets whose monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "ratings_min": {
                    "description": "Optional: filter sub-category markets whose rating is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "ratings_max": {
                    "description": "Optional: filter sub-category markets whose rating is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "ratings_count_min": {
                    "description": "Optional: filter sub-category markets whose ratings count is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "ratings_count_max": {
                    "description": "Optional: filter sub-category markets whose ratings count is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "price_min": {
                    "description": "Optional: filter sub-category markets whose average price (in local currency) is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "price_max": {
                    "description": "Optional: filter sub-category markets whose average price (in local currency) is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "seasonal_popular_product": {
                    "description": "Optional: filter sub-categories whose peak season is the specified month. Allowed values: Both, January, February, March, April, May, June, July, August, September, October, November, December; defaults to Both.",
                    "type": "string",
                    "enum": [
                        "Both",
                        "January",
                        "February",
                        "March",
                        "April",
                        "May",
                        "June",
                        "July",
                        "August",
                        "September",
                        "October",
                        "November",
                        "December"
                    ],
                    "default": "Both"
                },
                "top3_product_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-3 product sales share (sales concentration) among Top-100 products is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top3_product_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-3 product sales share among Top-100 products is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "amazon_owned_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Amazon-owned sales share (seller concentration) among Top-100 products is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "amazon_owned_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Amazon-owned sales share among Top-100 products is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top100_top400_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-100 product sales as a share of Top-400 product sales (the lower the value, the deeper the long tail) is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top100_top400_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-100 product sales as a share of Top-400 product sales is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "newproduct_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose new products launched within 3 months account for a share of Top-100 product sales greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "newproduct_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose new products launched within 3 months account for a share of Top-100 product sales less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "product_name"
            ]
        },
    },
    {
        "name": "category_search_from_top_node",
        "description": """Search Amazon sub-category markets under a given top-level category (e.g. automotive, home & kitchen); returns data sorted by sales volume in descending order.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "top_node": {
                    "description": "Required: the top-level category to search (e.g. automotive, home & kitchen); the top-level node id or name must first be obtained via category_tree.",
                    "type": "string"
                },
                "month_sales_volume_min": {
                    "description": "Optional: filter sub-category markets whose monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "month_sales_volume_max": {
                    "description": "Optional: filter sub-category markets whose monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "ratings_min": {
                    "description": "Optional: filter sub-category markets whose rating is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "ratings_max": {
                    "description": "Optional: filter sub-category markets whose rating is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "ratings_count_min": {
                    "description": "Optional: filter sub-category markets whose ratings count is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "ratings_count_max": {
                    "description": "Optional: filter sub-category markets whose ratings count is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "price_min": {
                    "description": "Optional: filter sub-category markets whose average price (in local currency, e.g. USD for the US site, EUR for the FR site) is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "price_max": {
                    "description": "Optional: filter sub-category markets whose average price (in local currency) is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "seasonal_popular_product": {
                    "description": "Optional: filter sub-categories whose peak season is the specified month. Allowed values: Both, January, February, March, April, May, June, July, August, September, October, November, December; defaults to Both.",
                    "type": "string",
                    "enum": [
                        "Both",
                        "January",
                        "February",
                        "March",
                        "April",
                        "May",
                        "June",
                        "July",
                        "August",
                        "September",
                        "October",
                        "November",
                        "December"
                    ],
                    "default": "Both"
                },
                "top3_product_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-3 product sales share (sales concentration) among Top-100 products is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top3_product_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-3 product sales share among Top-100 products is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "amazon_owned_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Amazon-owned sales share (seller concentration) among Top-100 products is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "amazon_owned_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Amazon-owned sales share among Top-100 products is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top100_top400_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-100 product sales as a share of Top-400 product sales (the lower the value, the deeper the long tail) is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top100_top400_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-100 product sales as a share of Top-400 product sales is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "newproduct_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose new products launched within 3 months account for a share of Top-100 product sales greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "newproduct_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose new products launched within 3 months account for a share of Top-100 product sales less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "top_node"
            ]
        },
    },
    {
        "name": "category_tree",
        "description": """Query the product category structure on the Amazon platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "node_id": {
                    "description": "Optional: if specified, returns the child categories of this node_id; if not specified, returns the top-level and second-level categories. Data type: string.",
                    "type": "string",
                    "default": ""
                }
            }
        },
    },
    {
        "name": "category_trend",
        "description": """Query historical trend data for a specified Amazon category. Based on the Top100 products of the category, returns monthly trend metrics for the past 2 years, including sales volume, brand count, seller count, average price, monopoly ratio, new product metrics and other dimensions. Supports 41 trend types. Used for market cycle analysis, seasonal peak & trough identification, competition intensity assessment and new product entry difficulty evaluation.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Subcategory node_id to query; data type: string. [Required]",
                    "type": "string",
                    "default": ""
                },
                "trend_index": {
                    "description": "Trend type, integer enum 0~40, default 0 (sales volume trend). See the trend_index value specification table below for full values.",
                    "type": "integer",
                    "default": 0
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US, GB, DE, FR, IN, CA, JP, ES, IT, MX, AE, AU, BR, SA. Default: US",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                }
            }
        },
    },
    {
        "name": "category_voc",
        "description": """Analyze buyer voice (VOC) for an Amazon category: identify what buyers discuss, pain points, satisfaction drivers, usage scenarios, and category-level comparisons. Pair it with `category_voc_basedata`, which provides the category VOC base data. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "category_voc_basedata",
        "description": """Fetch the base data for a category-level VOC analysis on Amazon. Returns the node's top 200 products by monthly sales, in the input contract of the sorftime-voc analysis. Use it together with the `category_voc_skill` tool: call `category_voc_skill` for the VOC analysis instructions, then run the VOC analysis on this data. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId. Example:7073960011",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "change_favorite_keyword",
        "description": """Move a favorited keyword in my Amazon platform keyword library to a specified folder; if the folder does not exist, it will be created. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to be moved.",
                    "type": "string"
                },
                "to_dict": {
                    "description": "The name of the destination folder; it will be auto-created if it does not exist.",
                    "type": "string"
                },
                "from_dict": {
                    "description": "Source folder name. Optional; if specified, moves the keyword from the given source folder.",
                    "type": "string",
                    "default": ""
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "keyword",
                "to_dict"
            ]
        },
    },
    {
        "name": "common_usage_query",
        "description": """Query the user's current remaining credit usage. Used by AI agent to check whether the balance is sufficient before calling other tools, or evaluate available quota before batch tasks. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {}
        },
    },
    {
        "name": "competitor_product_keywords",
        "description": """Query the organic exposure positions of a specified ASIN's competitor products under core keywords, counting only organic exposure and excluding ad exposure. Used to analyze a competitor's traffic-capturing capability: if the competitor ranks high under high-search-volume core keywords, it indicates strong traffic acquisition ability; otherwise, there is room for optimization. Difference from product_traffic_terms: this tool looks at competitors, while \r\nproduct_traffic_terms\r\n looks at the product itself.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "consumer_demand_market_search",
        "description": """Amazon consumer demand market search. Filter market by multi metrics, return demand & market indicators. Consume 5 points per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId, optional; filter under this demand and its children, empty for cross-category.",
                    "type": "string",
                    "default": ""
                },
                "avg_product_sales_volume_360d_min": {
                    "description": "Min of average product sales volume in recent 360d.",
                    "type": "integer",
                    "default": 0
                },
                "avg_product_sales_volume_360d_max": {
                    "description": "Max of average product sales volume in recent 360d.",
                    "type": "integer",
                    "default": 0
                },
                "avg_product_sales_amount_360d_min": {
                    "description": "Min of average product sales amount in recent 360d (USD).",
                    "type": "number",
                    "default": 0
                },
                "avg_product_sales_amount_360d_max": {
                    "description": "Max of average product sales amount in recent 360d (USD).",
                    "type": "number",
                    "default": 0
                },
                "search_volume_90d_min": {
                    "description": "Min of search volume in recent 90d.",
                    "type": "integer",
                    "default": 0
                },
                "search_volume_90d_max": {
                    "description": "Max of search volume in recent 90d.",
                    "type": "integer",
                    "default": 0
                },
                "advertising_product_ratio_min": {
                    "description": "Min of advertising product ratio (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "advertising_product_ratio_max": {
                    "description": "Max of advertising product ratio (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "product_count_min": {
                    "description": "Min of total product count.",
                    "type": "integer",
                    "default": 0
                },
                "product_count_max": {
                    "description": "Max of total product count.",
                    "type": "integer",
                    "default": 0
                },
                "product_count_ratio_min": {
                    "description": "Min of product count ratio (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "product_count_ratio_max": {
                    "description": "Max of product count ratio (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "sales_ratio_min": {
                    "description": "Min of sales ratio (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "sales_ratio_max": {
                    "description": "Max of sales ratio (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "new_product_3m_count_min": {
                    "description": "Min of 3-month new product count.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_3m_count_max": {
                    "description": "Max of 3-month new product count.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_3m_listing_monthly_sales_volume_min": {
                    "description": "Min of 3-month new product listing monthly sales volume.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_3m_listing_monthly_sales_volume_max": {
                    "description": "Max of 3-month new product listing monthly sales volume.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_3m_listing_monthly_sales_amount_min": {
                    "description": "Min of 3-month new product listing monthly sales amount (USD).",
                    "type": "number",
                    "default": 0
                },
                "new_product_3m_listing_monthly_sales_amount_max": {
                    "description": "Max of 3-month new product listing monthly sales amount (USD).",
                    "type": "number",
                    "default": 0
                },
                "new_product_3m_avg_price_min": {
                    "description": "Min of 3-month new product average price (USD).",
                    "type": "number",
                    "default": 0
                },
                "new_product_3m_avg_price_max": {
                    "description": "Max of 3-month new product average price (USD).",
                    "type": "number",
                    "default": 0
                },
                "new_product_3m_avg_review_count_min": {
                    "description": "Min of 3-month new product average review count.",
                    "type": "number",
                    "default": 0
                },
                "new_product_3m_avg_review_count_max": {
                    "description": "Max of 3-month new product average review count.",
                    "type": "number",
                    "default": 0
                },
                "new_product_3m_avg_star_rating_min": {
                    "description": "Min of 3-month new product average star rating.",
                    "type": "number",
                    "default": 0
                },
                "new_product_3m_avg_star_rating_max": {
                    "description": "Max of 3-month new product average star rating.",
                    "type": "number",
                    "default": 0
                },
                "earliest_listing_date_start": {
                    "description": "Start of earliest listing date, yyyy-MM-dd.",
                    "type": "string",
                    "default": ""
                },
                "earliest_listing_date_end": {
                    "description": "End of earliest listing date, yyyy-MM-dd.",
                    "type": "string",
                    "default": ""
                },
                "latest_listing_date_start": {
                    "description": "Start of latest listing date, yyyy-MM-dd.",
                    "type": "string",
                    "default": ""
                },
                "latest_listing_date_end": {
                    "description": "End of latest listing date, yyyy-MM-dd.",
                    "type": "string",
                    "default": ""
                },
                "top100_product_count_min": {
                    "description": "Min count of top100 products by click.",
                    "type": "integer",
                    "default": 0
                },
                "top100_product_count_max": {
                    "description": "Max count of top100 products by click, max 100.",
                    "type": "integer",
                    "default": 0
                },
                "top100_avg_price_min": {
                    "description": "Min average price of top100 (USD).",
                    "type": "number",
                    "default": 0
                },
                "top100_avg_price_max": {
                    "description": "Max average price of top100 (USD).",
                    "type": "number",
                    "default": 0
                },
                "top100_brand_count_min": {
                    "description": "Min brand count in top100.",
                    "type": "integer",
                    "default": 0
                },
                "top100_brand_count_max": {
                    "description": "Max brand count in top100.",
                    "type": "integer",
                    "default": 0
                },
                "top100_avg_review_count_min": {
                    "description": "Min average review count of top100.",
                    "type": "number",
                    "default": 0
                },
                "top100_avg_review_count_max": {
                    "description": "Max average review count of top100.",
                    "type": "number",
                    "default": 0
                },
                "top100_avg_star_rating_min": {
                    "description": "Min average star rating of top100.",
                    "type": "number",
                    "default": 0
                },
                "top100_avg_star_rating_max": {
                    "description": "Max average star rating of top100.",
                    "type": "number",
                    "default": 0
                },
                "top3_product_click_share_min": {
                    "description": "Min click share of top3 product (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top3_product_click_share_max": {
                    "description": "Max click share of top3 product (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top3_product_sales_share_min": {
                    "description": "Min sales share of top3 product (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top3_product_sales_share_max": {
                    "description": "Max sales share of top3 product (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "avg_search_conversion_rate_min": {
                    "description": "Min average search conversion rate (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "avg_search_conversion_rate_max": {
                    "description": "Max average search conversion rate (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top5_keyword_search_conversion_rate_min": {
                    "description": "Min conversion rate of top5 keyword (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top5_keyword_search_conversion_rate_max": {
                    "description": "Max conversion rate of top5 keyword (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top10_keyword_search_conversion_rate_min": {
                    "description": "Min conversion rate of top10 keyword (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top10_keyword_search_conversion_rate_max": {
                    "description": "Max conversion rate of top10 keyword (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top20_keyword_search_conversion_rate_min": {
                    "description": "Min conversion rate of top20 keyword (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "top20_keyword_search_conversion_rate_max": {
                    "description": "Max conversion rate of top20 keyword (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "monopoly_top3_product_sales_share_min": {
                    "description": "Min monopoly sales share of top3 product (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "monopoly_top3_product_sales_share_max": {
                    "description": "Max monopoly sales share of top3 product (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "monopoly_top3_brand_sales_share_min": {
                    "description": "Min monopoly sales share of top3 brand (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "monopoly_top3_brand_sales_share_max": {
                    "description": "Max monopoly sales share of top3 brand (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "monopoly_top3_seller_sales_share_min": {
                    "description": "Min monopoly sales share of top3 seller (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "monopoly_top3_seller_sales_share_max": {
                    "description": "Max monopoly sales share of top3 seller (0~100 %).",
                    "type": "number",
                    "default": 0
                },
                "page": {
                    "description": "Page index, start from 1, default 1, page size fixed 20.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "consumer_demand_product_request",
        "description": """Query the product list with the highest click volume under the specified consumer demand. Consume 5 points per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_id": {
                    "description": "Consumer demand ID, obtained from consumer_demand_market_search or consumer_demand_search.",
                    "type": "string"
                },
                "page": {
                    "description": "Page number, default 1, page size fixed 20.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "demand_id"
            ]
        },
    },
    {
        "name": "consumer_demand_search",
        "description": """Query Amazon consumer demands by category node, ASIN or keyword and return consumer demand list. Consume 2 points per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query_type": {
                    "description": "Query type: 1 = by NodeId, 2 = by ASIN, 3 = by keyword.",
                    "type": "integer"
                },
                "name": {
                    "description": "Query value. If query_type=1: category NodeId, multiple separated by comma, max 10; query_type=2: ASIN, multiple separated by comma, max 10; query_type=3: English keyword.",
                    "type": "string"
                },
                "page": {
                    "description": "Page number, default 1, page size fixed 20.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "query_type",
                "name"
            ]
        },
    },
    {
        "name": "del_favorite_keyword",
        "description": """Delete a specified favorited keyword from my Amazon platform keyword library. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to be deleted.",
                    "type": "string"
                },
                "dict": {
                    "description": "Favorite folder name. Optional; if specified, deletes the keyword under the given folder; otherwise deletes from the default folder.",
                    "type": "string",
                    "default": ""
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "favorite_keyword",
        "description": """Add a keyword to my Amazon keyword library, optionally under a folder. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to be added to favorites.",
                    "type": "string"
                },
                "dict": {
                    "description": "Folder name (parameter `dict`). Optional; when omitted, the keyword is added to the default folder.",
                    "type": "string",
                    "default": ""
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "get_favorite_keyword",
        "description": """Query the keywords in my Amazon platform keyword library. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dict": {
                    "description": "Favorite folder name. Optional; if specified, queries keywords under the given folder; pass `all` to query all keywords.",
                    "type": "string",
                    "default": ""
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 50 records.",
                    "type": "integer",
                    "default": 1
                }
            }
        },
    },
    {
        "name": "get_favorite_keyword_dict",
        "description": """Query the favorite folder list of my Amazon platform keyword library. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 100 records.",
                    "type": "integer",
                    "default": 1
                }
            }
        },
    },
    {
        "name": "get_time",
        "description": """Get the current server time.""",
        "inputSchema": {
            "type": "object",
            "properties": {}
        },
    },
    {
        "name": "global_consumer_preference_analysis",
        "description": """Global Consumer Preference Analysis — use it when asked how to sell a product category in global markets , how consumer preferences differ by market, where the product opportunities are, or what the innovation points are. It gathers product, review and social-media evidence for one product category across Amazon and Shopee sites, then compares and summarizes by region the preferences and differences in culture, aesthetics, lifestyle, usage scenarios, product features, materials and compliance requirements that shape purchase decisions. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_name": {
                    "description": "Product category name to analyze. Use the common category name, not a single model number. Example: power bank、air fryer ",
                    "type": "string"
                },
                "product_definition": {
                    "description": "What kind of product or scenario the product is used in. ",
                    "type": "string"
                }
            },
            "required": [
                "product_name",
                "product_definition"
            ]
        },
    },
    {
        "name": "keyword_detail",
        "description": """Query Amazon ABA keyword details, returning search volume, CPC, 90-day conversion data, Top 3 brands/categories/sellers, search results page product statistics, and first-page competition structure. Provided for AI agents to assess keyword competitiveness, click-through conversion rates, and the competition status of first-page slots.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "Keyword, only support ABA keyword. Example: power bank",
                    "type": "string"
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "keyword_extends",
        "description": """Query the extended keywords of a trending keyword on the Amazon platform; useful for sellers to find related keywords, discover long-tail terms, or mine personalized demand.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to query.",
                    "type": "string"
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "keyword_list",
        "description": """Query the real-time trending keyword list on the Amazon platform, sorted by weekly search volume. This list is Amazon's official ABA keyword ranking, updated weekly. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword_category": {
                    "description": " Optional: filter keywords by category. Values: 1=Core term, 2=Scene word, 3=Target audience term, 4=Brand term, 5=Attribute word, 6=Pain point word, 7=Comparative term, 8=Evaluation term, 9=Other. Separate multiple values with commas (e.g. 1,2,3); multiple values are combined with OR. Leave unset to apply no category filter.",
                    "type": "string",
                    "default": ""
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "rank_min": {
                    "description": "Optional: filter keywords whose weekly search-volume rank is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "rank_max": {
                    "description": "Optional: filter keywords whose weekly search-volume rank is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "search_volume_min": {
                    "description": "Optional: filter keywords whose monthly search volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "search_volume_max": {
                    "description": "Optional: filter keywords whose monthly search volume is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                }
            }
        },
    },
    {
        "name": "keyword_list_from_history",
        "description": """Query the historical-date trending keyword list on the Amazon platform, sorted by weekly search volume. This list is the historical Amazon ABA keyword ranking.  (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {
                    "description": "The queried date, in yyyy-MM-dd format; the earliest supported date is 2025-03-04.",
                    "type": "string"
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "rank_min": {
                    "description": "Optional: filter keywords whose weekly search-volume rank is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "rank_max": {
                    "description": "Optional: filter keywords whose weekly search-volume rank is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "search_volume_min": {
                    "description": "Optional: filter keywords whose monthly search volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "search_volume_max": {
                    "description": "Optional: filter keywords whose monthly search volume is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "keyword_category": {
                    "description": " Optional: filter keywords by category. Values: 1=Core term, 2=Scene word, 3=Target audience term, 4=Brand term, 5=Attribute word, 6=Pain point word, 7=Comparative term, 8=Evaluation term, 9=Other. Separate multiple values with commas (e.g. 1,2,3); multiple values are combined with OR. Leave unset to apply no category filter.",
                    "type": "string",
                    "default": ""
                }
            },
            "required": [
                "date"
            ]
        },
    },
    {
        "name": "keyword_search_from_name",
        "description": """Natural-language keyword search and batch related-keyword research: search Amazon keywords by natural-language name or category name and return 20 candidate keywords per call, each with search volume, CPC, conversion rate, competition and other core metrics; the US site additionally supports 90-day clicks/purchases and search/click conversion rates. Use it for keyword screening, related-keyword expansion and PPC planning; some fields return -1 on non-US sites. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword_support_site": {
                    "description": "Amazon marketplace site. Allowed: US, GB, DE, FR, CA, JP, ES, IT, MX, AE, AU, BR, SA. Default: US",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                },
                "name": {
                    "description": "Keyword or category name to search, support natural language. Example: Baby Toys [Required]",
                    "type": "string",
                    "default": ""
                },
                "page": {
                    "description": "Page index, default 1, 20 records per page.",
                    "type": "integer",
                    "default": 1
                },
                "keyword_category": {
                    "description": " Optional: filter keywords by category. Values: 1=Core term, 2=Scene word, 3=Target audience term, 4=Brand term, 5=Attribute word, 6=Pain point word, 7=Comparative term, 8=Evaluation term, 9=Other. Separate multiple values with commas (e.g. 1,2,3); multiple values are combined with OR. Leave unset to apply no category filter.",
                    "type": "string",
                    "default": ""
                }
            }
        },
    },
    {
        "name": "keyword_search_results",
        "description": """Query the organic-position product list of a trending keyword's search results on the Amazon platform.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to query.",
                    "type": "string"
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "position_type": {
                    "description": "Exposure position type. 0: all, 1: organic only (default), 2: ads only.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "keyword_trend",
        "description": """Query historical trends of Amazon hot keywords, supporting search volume, search rank and CPC bid trends.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to query.",
                    "type": "string"
                },
                "type": {
                    "description": "Granularity:1=Weekly(consume 10, no CPC trend);2=Monthly(consume5, default). Note:MCP type reversed vs API(API:1=month,2=week). MCP will auto map.",
                    "type": "integer",
                    "default": 2
                },
                "keyword_support_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "mercado_product_search_from_keyword",
        "description": """Search products on MercadoLibre by keyword and return a product list, 20 items per page. Brazil site only (site=401). Data is queried in real time. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "Keyword to search products. Example: fone de ouvido bluetooth ",
                    "type": "string"
                },
                "page": {
                    "description": "Pagination. Defaults to page 1 (page index starts from 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "Mercado site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "patent_request",
        "description": """Get full patent details by patent publication number. Returns patent type, issuing authority, inventor, applicant, LOC/IPC/CPC/GBC classification codes, legal status, application date, publication date, estimated expiry date, patent images and PDF download link. For the same publication number under one account, credits are deducted only on the first query. Cost:150 (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "publication_no": {
                    "description": "Patent publication number, obtained from results of patent_search_from_image or patent_search_from_keyword. Example: CN308683395S",
                    "type": "string"
                },
                "refresh": {
                    "description": "Whether to fetch the latest data of the patent again, default false. For details, see the description of the refresh parameter below. Example: false ",
                    "type": "boolean",
                    "default": False
                }
            },
            "required": [
                "publication_no"
            ]
        },
    },
    {
        "name": "patent_search_from_image",
        "description": """Search design patents by product image. Supports two retrieval modes: intelligent association and search by this image. Filterable by patent jurisdiction, LOC classification, legal status, product keywords and applicant. Help sellers check appearance infringement risks before listing. Max 100 related patents. Cost:450 (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image": {
                    "description": "Product image for retrieval. Supports URL and Base64. Recommended product proportion >80% with clean background; jpg/png, less than 4M. Judge input type by prefix:1. Starts with http:// or https:// -> image url, download for search;2. Starts with data:image/ -> Base64 with data URI prefix, extract part after ;base64, for decoding;3.Others -> raw Base64 directly decoded. Example: https://xxx/product.jpg",
                    "type": "string"
                },
                "query_mode": {
                    "description": "Retrieval mode. 1: Intelligent Association(Recommended). Analyze image and extract feature elements for comprehensive design patent search. Suitable for noisy/complex background, focus on outline, retrieve line drawings from physical photos. 2: Search This Image. Retrieve design patents based on the pattern, shape and color of the image itself. Suitable for full image information matching(pattern,shape,color). Example:1",
                    "type": "integer"
                },
                "country": {
                    "description": "Patent issuing authority code, multiple selection. Leave blank for no restriction. Issuing authority receives, processes patent applications, conducts classification/examination, grants/rejects patents and maintains patents after grant, with regional jurisdiction. Examples:WO WIPO;EP EPO;CN China;EM EUIPO;JP Japan;KR South Korea;US United States. Example:[\"CN\",\"US\"]",
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "default": None
                },
                "loc_class_no": {
                    "description": "LOC classification, international classification system for design patents managed by WIPO for design categorization. Example:[\"07-01\",\"10-01\"]",
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "default": None
                },
                "legal_status": {
                    "description": "Legal status, multiple selection. Leave blank for no restriction. 1:Expired;2:Active;3:Pending;4:PCT Expiry;5:PCT Pending;6:Unconfirmed. Example:[2,3]",
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "default": None
                },
                "product_keyword": {
                    "description": "Product keywords, separate multiple keywords with comma. Example:cup,bottle",
                    "type": "string",
                    "default": None
                },
                "applicant": {
                    "description": "Applicant: individual or organization who submits patent application and holds the patent right. Example:Zhejiang Feiyang Cup Industry Co., Ltd.",
                    "type": "string",
                    "default": None
                }
            },
            "required": [
                "image",
                "query_mode"
            ]
        },
    },
    {
        "name": "patent_search_from_keyword",
        "description": """Search patents by keyword. Retrieve by keyword, company name, person name, publication/application number. Filterable by patent type, legal status, jurisdiction, applicant, publication number, application number and patent classification. Help sellers analyze competitor patent portfolio and infringement risks. Max 30 related patents. Cost:60 (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "Query content including patent keywords, company name, person name, patent publication/application number. Example: Bento box",
                    "type": "string"
                },
                "patent_type": {
                    "description": "Patent type, multiple selection. Leave blank for no restriction. 1: Invention-Pending; 2: Invention-Granted; 3: Utility Model; 4: Design Patent. Example:[1,2,3,4]",
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "default": None
                },
                "legal_status": {
                    "description": "Legal status, multiple selection. Leave blank for no restriction. 1:Expired;2:Active;3:Pending;4:PCT Expiry;5:PCT Pending;6:Unconfirmed. Example:[2,3]",
                    "type": "array",
                    "items": {
                        "type": "integer"
                    },
                    "default": None
                },
                "country": {
                    "description": "Patent issuing authority code, multiple selection. Leave blank for no restriction. Issuing authority receives, processes patent applications, conducts classification/examination, grants/rejects patents and maintains patents after grant, with regional jurisdiction. Examples:WO WIPO;EP EPO;CN China;EM EUIPO;JP Japan;KR South Korea;US United States. Example:[\"CN\",\"US\"]",
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "default": None
                },
                "applicant": {
                    "description": "Applicant: individual or organization who submits patent application and holds the patent right. Example:Zhejiang Feiyang Cup Industry Co., Ltd.",
                    "type": "string",
                    "default": None
                },
                "publication_no": {
                    "description": "Patent publication number, available after patent publication or grant. Example:USD990417S1",
                    "type": "string",
                    "default": None
                },
                "application_no": {
                    "description": "Patent application number, unique identifier assigned by patent office to identify and track patent application, used during application phase. Example:29/639271",
                    "type": "string",
                    "default": None
                },
                "class_type": {
                    "description": "Patent classification type, used together with class_no. Leave blank for no restriction. 1:LOC Locarno, international classification for design patents managed by WIPO; 2:IPC International Patent Classification, global standard managed by WIPO; 3:CPC Cooperative Patent Classification, jointly developed by EPO and USPTO with finer granularity and IPC compatible; 4:GBC Industrial Classification, mapping between patent and national economic industry. Example:1",
                    "type": "integer",
                    "default": 0
                },
                "class_no": {
                    "description": "Patent classification number, used together with class_type. Example:[\"07-01\",\"10-01\"]",
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "default": None
                },
                "page_index": {
                    "description": "Page index. Default 1, maximum 30 records per page. Example:1",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "potential_product",
        "description": """(隐赚指数选品) Search for potential products on the Amazon platform. """,
        "inputSchema": {
            "type": "object",
            "properties": {
                "search_name": {
                    "description": "Optional: search related products by this name.",
                    "type": "string",
                    "default": ""
                },
                "price_min": {
                    "description": "Optional: filter products with selling price greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "price_max": {
                    "description": "Optional: filter products with selling price less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "month_sales_volume_min": {
                    "description": "Optional: filter products with monthly sales volume greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "month_sales_volume_max": {
                    "description": "Optional: filter products with monthly sales volume less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "delivery_type": {
                    "description": "Optional: filter products by fulfillment method. Allowed values: `Both` (default, no filter), `FBM` (seller-fulfilled), `FBA` (any product using Amazon FBA, including seller-shipped and third-party like 1688), `AmzFBA` (third-party seller using Amazon FBA, e.g. 1688).",
                    "type": "string",
                    "enum": [
                        "Both",
                        "FBM",
                        "FBA",
                        "AmzFBA"
                    ],
                    "default": "Both"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "product_content",
        "description": """Query Amazon product assets by ASIN, returning the main image, five bullet points, attribute table, buyer concern ratings, A+ images, and product information blocks. Used for product feature analysis, Listing copy rewriting, and A+ content analysis, helping AI agents extract selling points, attributes, and buyer concerns to guide copywriting. If you need basic profile data such as sales volume, price, rating, and seller, please call \r\nproduct_detail\r\n. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN. Example: B0CVM8TXHP",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "product_customers_say",
        "description": """Query the Amazon \"Customers Say\" content summarized from the product's user reviews. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "The product ASIN to query.",
                    "type": "string"
                },
                "site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "product_detail",
        "description": """Query the basic profile fields of an Amazon product by ASIN, including core information such as product identifier, title, subtitle, brand, price, rating, sales volume, seller, category, and launch date. Trend data, main images, descriptions and other material fields are excluded. A moderate amount of data is returned in a single call, suitable for AI agents to evaluate the basic status of products.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN. Example: B0CVM8TXHP",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "product_financial_analysis",
        "description": """Run a financial analysis for an Amazon product: estimate BOM, one-time investment, first-mile and last-mile shipping, platform fees, advertising, returns, unit margin, break-even volume, payback period, ROI, and 24-month cash flow. Pair it with the Sorftime product-data tools (category_search_from_product_name / product_search_from_name / product_customers_say / category_report) for the underlying data. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_name": {
                    "description": "Product name or title to analyze. Example:portable power bank",
                    "type": "string"
                },
                "site": {
                    "description": "Amazon marketplace site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "product_name"
            ]
        },
    },
    {
        "name": "product_ranking_trend_by_keyword",
        "description": """Exposure ranking trend of a product under a given keyword on the Amazon platform, sorted by exposure time in descending order. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN.",
                    "type": "string"
                },
                "keyword": {
                    "description": "The keyword.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin",
                "keyword"
            ]
        },
    },
    {
        "name": "product_reviews",
        "description": """Query Amazon product reviews by ASIN, up to 100 per page, with pagination, and support filtering by review time and star rating. Returns the review date, star rating, title, content, variation, reviewer, whether it is a verified purchase, and helpful vote count. Provided for AI agents to analyze buyer feedback, reasons for negative reviews, and directions for product improvement.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "ASIN (variant ASIN) of the product to query.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns at most 100 reviews.",
                    "type": "integer"
                },
                "star": {
                    "description": "Star rating filter. 1/2/3/4/5 correspond to 1–5 stars; 10 = negative (1–3 stars); 11 = positive (4–5 stars); separate multiple values with commas, e.g. 1,2,3; omit to return all.",
                    "type": "string",
                    "default": ""
                },
                "query_startdt": {
                    "description": "Review start time, format yyyy-MM-dd; if not provided, the start time is not limited.",
                    "type": "string",
                    "default": ""
                },
                "review_type": {
                    "description": "Review sentiment to query. Defaults to Both.",
                    "type": "string",
                    "enum": [
                        "Both",
                        "Positive",
                        "Negative"
                    ],
                    "default": "Both"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin",
                "page"
            ]
        },
    },
    {
        "name": "product_search",
        "description": """Multi-dimensional filtering for Amazon products. Supports combined filtering by similar product (ASIN), category, brand, seller, ABA keywords, attribute terms, peak season months, fulfillment type, price range, monthly sales volume range, launch date range, star rating, review count, subcategory rank, variation count, top category rank and other conditions. Returns 26-field product objects with 20 items per page. Suitable for precise product research, competitor benchmarking and bulk product analysis.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                },
                "keyword": {
                    "description": "Search hot-selling products by ABA keywords (ABA keywords only for now). Example: Power Bank",
                    "type": "string",
                    "default": ""
                },
                "price_range_min": {
                    "description": "Minimum selling price filter (val >= set value). Example: 20.00",
                    "type": "number",
                    "default": 0
                },
                "price_range_max": {
                    "description": "Maximum selling price filter (val <= set value). Example: 50.00",
                    "type": "number",
                    "default": 0
                },
                "page": {
                    "description": "Pagination query, 20 items per page, default value 1 (pagination starts at 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "asin": {
                    "description": "Query similar products based on ASIN (Note: this does NOT query only this ASIN. Call product_detail if you need this single product). Example: B0CVM8TXHP",
                    "type": "string",
                    "default": ""
                },
                "node_id": {
                    "description": "Query based on category (not limited to subcategories). Example: 3743561",
                    "type": "string",
                    "default": ""
                },
                "brand": {
                    "description": "Search hot-selling products by brand. Example: Anker",
                    "type": "string",
                    "default": ""
                },
                "seller_name": {
                    "description": "Search hot-selling products by seller name. Example: AnkerDirect",
                    "type": "string",
                    "default": ""
                },
                "seller_id": {
                    "description": "Search hot-selling products by seller SellerId. Example: A294P4X9EWVXLJ",
                    "type": "string",
                    "default": ""
                },
                "attribute_name": {
                    "description": "Search products containing specified terms in product title or attributes (matches products with target words in title or product attributes). Example: 10000mAh",
                    "type": "string",
                    "default": ""
                },
                "peak_selling_season": {
                    "description": "Filter seasonal products, only return products whose peak selling season includes the specified months. Separate multiple months with commas. Example: 2,3,4",
                    "type": "string",
                    "default": ""
                },
                "shipping_type": {
                    "description": "Filter products by fulfillment method. Example: FBA",
                    "type": "string",
                    "default": ""
                },
                "month_sale_volume_range_min": {
                    "description": "Minimum monthly sales volume filter (val >= set value). Example: 500",
                    "type": "integer",
                    "default": 0
                },
                "month_sale_volume_range_max": {
                    "description": "Maximum monthly sales volume filter (val <= set value). Example: 1000",
                    "type": "integer",
                    "default": 0
                },
                "online_date_range_min": {
                    "description": "Lower bound of product launch date. Date format: yyyy-MM-dd. Example: 2025-01-01",
                    "type": "string",
                    "default": ""
                },
                "online_date_range_max": {
                    "description": "Upper bound of product launch date. Date format: yyyy-MM-dd. Example: 2026-01-01",
                    "type": "string",
                    "default": ""
                },
                "star_range_min": {
                    "description": "Minimum star rating filter. Example: 4.0",
                    "type": "number",
                    "default": 0
                },
                "star_range_max": {
                    "description": "Maximum star rating filter. Example: 4.8",
                    "type": "number",
                    "default": 0
                },
                "comment_count_range_min": {
                    "description": "Minimum review count filter. Example: 50",
                    "type": "integer",
                    "default": 0
                },
                "comment_count_range_max": {
                    "description": "Maximum review count filter. Example: 500",
                    "type": "integer",
                    "default": 0
                },
                "sub_category_rank_range_min": {
                    "description": "Minimum subcategory rank filter (actual rank, rank #1 = value 1). Example: 1",
                    "type": "integer",
                    "default": 0
                },
                "sub_category_rank_range_max": {
                    "description": "Maximum subcategory rank filter (actual rank, rank #100 = value 100). Example: 100",
                    "type": "integer",
                    "default": 0
                },
                "variation_count_range_min": {
                    "description": "Minimum variant count filter. Example: 1",
                    "type": "integer",
                    "default": 0
                },
                "variation_count_range_max": {
                    "description": "Maximum variant count filter. Example: 10",
                    "type": "integer",
                    "default": 0
                },
                "category_rank_range_min": {
                    "description": "Minimum main category rank filter (actual rank, rank #1 = value 1). Example: 1",
                    "type": "integer",
                    "default": 0
                },
                "category_rank_range_max": {
                    "description": "Maximum main category rank filter (actual rank, rank #100 = value 100). Example: 100",
                    "type": "integer",
                    "default": 0
                }
            }
        },
    },
    {
        "name": "product_search_from_history",
        "description": """Query monthly historical snapshots of Amazon products (supports up to nearly 2 years retrospective view starting from January 2024). Supports all filter conditions of product_search, locked to the specified historical month. Returns 26-field product objects with 20 items per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "search_time": {
                    "description": "Historical month for snapshot lookup, format yyyy-MM. Max 2 years retrospective starting at 2024-01. Example:2026-08",
                    "type": "string",
                    "default": ""
                },
                "page": {
                    "description": "Pagination query, 20 items per page, default value 1 (pagination starts at 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "asin": {
                    "description": "Query similar products based on ASIN (Note: this does NOT query only this ASIN). Example: B0CVM8TXHP",
                    "type": "string",
                    "default": ""
                },
                "node_id": {
                    "description": "Query based on category (not limited to subcategories). Example: 3743561",
                    "type": "string",
                    "default": ""
                },
                "brand": {
                    "description": "Search hot-selling products by brand. Example: Anker",
                    "type": "string",
                    "default": ""
                },
                "seller_name": {
                    "description": "Search hot-selling products by seller name. Example: AnkerDirect",
                    "type": "string",
                    "default": ""
                },
                "seller_id": {
                    "description": "Search hot-selling products by seller SellerId. Example: A294P4X9EWVXLJ",
                    "type": "string",
                    "default": ""
                },
                "keyword": {
                    "description": "Search hot-selling products by ABA keywords (ABA keywords only for now). Example: Power Bank",
                    "type": "string",
                    "default": ""
                },
                "attribute_name": {
                    "description": "Search products containing specified terms in product title or attributes. Example:10000mAh",
                    "type": "string",
                    "default": ""
                },
                "peak_selling_season": {
                    "description": "Filter seasonal products, multiple months separated by comma. Example:2,3,4",
                    "type": "string",
                    "default": ""
                },
                "shipping_type": {
                    "description": "Filter products by fulfillment method. Example:FBA",
                    "type": "string",
                    "default": ""
                },
                "price_range_min": {
                    "description": "Minimum selling price filter (val >= set value). Example:20.00",
                    "type": "number",
                    "default": 0
                },
                "price_range_max": {
                    "description": "Maximum selling price filter (val <= set value). Example:50.00",
                    "type": "number",
                    "default": 0
                },
                "month_sale_volume_range_min": {
                    "description": "Minimum monthly sales volume filter (val >= set value). Example:500",
                    "type": "integer",
                    "default": 0
                },
                "month_sale_volume_range_max": {
                    "description": "Maximum monthly sales volume filter (val <= set value). Example:1000",
                    "type": "integer",
                    "default": 0
                },
                "online_date_range_min": {
                    "description": "Lower bound of product launch date. Date format yyyy-MM-dd. Example:2025-01-01",
                    "type": "string",
                    "default": ""
                },
                "online_date_range_max": {
                    "description": "Upper bound of product launch date. Date format yyyy-MM-dd. Example:2026-01-01",
                    "type": "string",
                    "default": ""
                },
                "star_range_min": {
                    "description": "Minimum star rating filter. Example:4.0",
                    "type": "number",
                    "default": 0
                },
                "star_range_max": {
                    "description": "Maximum star rating filter. Example:4.8",
                    "type": "number",
                    "default": 0
                },
                "comment_count_range_min": {
                    "description": "Minimum review count filter. Example:50",
                    "type": "integer",
                    "default": 0
                },
                "comment_count_range_max": {
                    "description": "Maximum review count filter. Example:500",
                    "type": "integer",
                    "default": 0
                },
                "sub_category_rank_range_min": {
                    "description": "Minimum subcategory rank filter (actual rank). Example:1",
                    "type": "integer",
                    "default": 0
                },
                "sub_category_rank_range_max": {
                    "description": "Maximum subcategory rank filter (actual rank). Example:100",
                    "type": "integer",
                    "default": 0
                },
                "variation_count_range_min": {
                    "description": "Minimum variant count filter. Example:1",
                    "type": "integer",
                    "default": 0
                },
                "variation_count_range_max": {
                    "description": "Maximum variant count filter. Example:10",
                    "type": "integer",
                    "default": 0
                },
                "category_rank_range_min": {
                    "description": "Minimum main category rank filter (actual rank). Example:1",
                    "type": "integer",
                    "default": 0
                },
                "category_rank_range_max": {
                    "description": "Maximum main category rank filter (actual rank). Example:100",
                    "type": "integer",
                    "default": 0
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "product_search_from_name",
        "description": """Search Amazon products by name. A maximum of 20 products are returned per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The product name to search for.",
                    "type": "string"
                },
                "query_type": {
                    "description": "Query type, default value 1. 1=Search products by name; 2=Search products by inclusive keywords (all keywords must match); 3=Search products by brand; 4=Search products by seller",
                    "type": "integer",
                    "default": 1
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "product_sp_ad_structure",
        "description": """Query the SP (Sponsored Products) ad structure of a competitor's Amazon product by ASIN, so you can reconstruct how they organize their ads. Returns campaigns, ad groups and the keywords in each ad group run by the ASIN, and queries the ad structures of the product's other child variants at the same time; each ad group carries the first and last time it was recorded. The data window is the latest 1 year on the US site and the latest 30 days on all other supported sites. If no data is found, returns \"No SP ad structure data was found for this product (or its child variants) in the last year on the US site or the last 30 days on other sites. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "The product ASIN to query. Its other child variants are queried at the same time.",
                    "type": "string"
                },
                "site": {
                    "description": "Amazon marketplace site. Keyword-capable sites only. Data window: US = latest 1 year; other sites = latest 30 days.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "product_traffic_terms",
        "description": """Reverse lookup keywords for a specified Amazon ASIN that appear within the first 3 pages of search results. Returns each keyword's organic traffic share, ad traffic share, exposure traffic share and latest exposure position contributed to this ASIN.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "product_trend",
        "description": """Query Amazon product (ASIN) historical trend data. Select the trend dimension via `type`: sales volume, sales revenue, price, original price, main category rank, subcategory BSR rank, review count, star rating, ASIN-level monthly sales volume. Return a flat key-value array for the AI agent to analyze product sales curves, price fluctuations, rank changes and review accumulation trends.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN. Example: B0CVM8TXHP",
                    "type": "string"
                },
                "type": {
                    "description": "Trend dimension, default 1. Enum: 1=SalesVolume: Monthly sales volume trend (when period=Daily: trailing-30-day sales volume trend); 2=SalesAmount: Monthly sales amount trend (when period=Daily: trailing-30-day sales amount trend); 3=Price: Price Trend; 4=ListPrice: Original list price trend; 5=Rank: Main category monthly rank trend; 6=BsrRank: Subcategory BSR daily rank trend; 7=ReviewCount: Review count trend; 8=DailySalesVolume: Daily sales volume of the ASIN on the corresponding date; 9=DailySalesAmount: Daily sales amount of the ASIN on the corresponding date. default：1 ",
                    "type": "string",
                    "enum": [
                        "SalesVolume",
                        "SalesAmount",
                        "Price",
                        "ListPrice",
                        "Rank",
                        "BsrRank",
                        "ReviewCount",
                        "DailySalesVolume",
                        "DailySalesAmount"
                    ],
                    "default": "SalesVolume"
                },
                "period": {
                    "description": "Trend granularity, default 1. Enum: 1=Monthly: aggregate by calendar month, one point per month; 2=Daily: one point per day. default: 1",
                    "type": "string",
                    "enum": [
                        "Monthly",
                        "Daily"
                    ],
                    "default": "Monthly"
                },
                "query_start": {
                    "description": "Query start date, inclusive, format yyyy-MM-dd. The earliest supported date is 24 months before the current date. For period=1, the calendar month containing this date is included. When omitted, defaults to the latest 24 months for period=1 and the latest 180 days for period=2. Example: 2025-12-01",
                    "type": "string",
                    "default": ""
                },
                "query_end": {
                    "description": "Query end date, inclusive, format yyyy-MM-dd. When omitted, the latest available data date is used. Must be later than or equal to query_start. Example: 2026-12-01",
                    "type": "string",
                    "default": ""
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "product_variations",
        "description": """Query the variation (child ASIN) details of a product on the Amazon platform.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN, single-ASIN query only.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "quora_answer_request",
        "description": """Query the answer list under a specified Quora question, returned in descending order by like count with pagination, each call returns 20 items. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "quora_id": {
                    "description": "Question ID (pure numbers, no prefix).",
                    "type": "string"
                },
                "page": {
                    "description": "Pagination query for the answer list, defaults to page 1 (page numbers start from 1, not 0), returns 20 answers per page, sorted by like count in descending order.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "quora_id"
            ]
        },
    },
    {
        "name": "quora_question_request",
        "description": """Query the complete content of a specified Quora question. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "quora_id": {
                    "description": "Question ID (pure numbers, no prefix).",
                    "type": "string"
                }
            },
            "required": [
                "quora_id"
            ]
        },
    },
    {
        "name": "quora_question_search",
        "description": """Search Quora for questions related to a specified product or keyword, to understand users' real questions, purchase concerns, and usage complaints. By default, only questions published within the past year are searched, each call returns 20 items. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "search_name": {
                    "description": "Search keyword, supports both Chinese and English. Can be a brand name (e.g., Whirlpool), a category term (e.g., \"Ice Maker\"), or a problem description (e.g., \"What to do if the ice maker leaks\").",
                    "type": "string"
                },
                "post_type": {
                    "description": "Problem type filter, multiple values separated by English commas. Optional values: 1=Help Request, 2=Purchase Consultation, 3=Complaint, 4=Experience Sharing, 5=Discussion, 6=Innovation, 7=Other.",
                    "type": "string",
                    "default": ""
                },
                "main_sentiment": {
                    "description": "Main post sentiment filter. Optional values: 1=Positive, 2=Neutral, 3=Negative.",
                    "type": "integer",
                    "default": 0
                },
                "page": {
                    "description": "Pagination query, defaults to page 1 (page numbers start from 1, not 0), returns 20 items per page.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "search_name"
            ]
        },
    },
    {
        "name": "reddit_comment_request",
        "description": """Query Best Seller products under a Reddit category market, which can be used for category data analysis. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "reddit_id": {
                    "description": "The ID of the Reddit post, which must be prefixed with t3_. This value can be retrieved from the social_media_search endpoint.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "reddit_id"
            ]
        },
    },
    {
        "name": "reddit_post_request",
        "description": """Query the complete main post content of a specified Reddit post, including the title, full text of the post body, and attached multimedia (images, videos, etc.). (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "reddit_id": {
                    "description": "The ID of the Reddit post, which must be prefixed with t3_. This value can be retrieved from the social_media_search endpoint.",
                    "type": "string"
                }
            },
            "required": [
                "reddit_id"
            ]
        },
    },
    {
        "name": "reddit_post_search",
        "description": """Search social media posts related to a specified product or keyword to learn what users really say — complaints, reviews, and usage discussions; returns up to 20 posts per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "search_name": {
                    "description": "Search keyword, supports both Chinese and English. Can be a brand name (e.g., Whirlpool), a category term (e.g., \"Ice Maker\"), or a problem description (e.g., \"What to do if the ice maker leaks\").",
                    "type": "string"
                },
                "post_type": {
                    "description": "Filter by post type, multiple values separated by commas. Allowed: 1=Question/Help, 2=Purchase Advice, 3=Complaint, 4=Experience Sharing, 5=Discussion, 6=Innovation, 7=Other.",
                    "type": "string",
                    "default": ""
                },
                "main_sentiment": {
                    "description": "Filter by main post sentiment. Allowed: 1=Positive, 2=Neutral, 3=Negative.",
                    "type": "integer",
                    "default": 0
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "search_name"
            ]
        },
    },
    {
        "name": "related_product_exposure",
        "description": """Query related product exposure for a specific ASIN over the last 7 days. Returns exposure lists in ad and organic positions on other product detail pages. Designed for analyzing cross-selling opportunities and competitor association strategies. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN to query exposure data. Example: B0CB1FW5FC",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、IN、CA、JP、ES、IT、MX、AE、AU、BR、SA.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "asin"
            ]
        },
    },
    {
        "name": "search_categories_broadly",
        "description": """Broadly search sub-category markets that match multi-dimensional constraints, for multi-dimensional product selection. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "month_sales_volume_min": {
                    "description": "Optional: filter sub-category markets whose monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "month_sales_volume_max": {
                    "description": "Optional: filter sub-category markets whose monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "ratings_min": {
                    "description": "Optional: filter sub-category markets whose rating is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "ratings_max": {
                    "description": "Optional: filter sub-category markets whose rating is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "ratings_count_min": {
                    "description": "Optional: filter sub-category markets whose ratings count is greater than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "ratings_count_max": {
                    "description": "Optional: filter sub-category markets whose ratings count is less than or equal to this value.",
                    "type": "integer",
                    "default": -9999
                },
                "price_min": {
                    "description": "Optional: filter sub-category markets whose average price (in local currency) is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "price_max": {
                    "description": "Optional: filter sub-category markets whose average price (in local currency) is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "seasonal_popular_product": {
                    "description": "Optional: filter sub-categories whose peak season is the specified month. Allowed values: Both, January, February, March, April, May, June, July, August, September, October, November, December; defaults to Both.",
                    "type": "string",
                    "enum": [
                        "Both",
                        "January",
                        "February",
                        "March",
                        "April",
                        "May",
                        "June",
                        "July",
                        "August",
                        "September",
                        "October",
                        "November",
                        "December"
                    ],
                    "default": "Both"
                },
                "top3_product_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-3 product sales share (sales concentration) among Top-100 products is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top3_product_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-3 product sales share among Top-100 products is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "amazon_owned_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Amazon-owned sales share (seller concentration) among Top-100 products is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "amazon_owned_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Amazon-owned sales share among Top-100 products is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top100_top400_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-100 product sales as a share of Top-400 product sales (the lower the value, the deeper the long tail) is greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "top100_top400_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose Top-100 product sales as a share of Top-400 product sales is less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "newproduct_sales_share_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose new products launched within 3 months account for a share of Top-100 product sales greater than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "newproduct_sales_share_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sub-category markets whose new products launched within 3 months account for a share of Top-100 product sales less than or equal to this value.",
                    "type": "number",
                    "default": -9999
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "seller_detail",
        "description": """Search for Amazon seller details by seller name or seller ID, and return seller name, nationality/region, launch time, total number of products, feedback quantity, province/city/region (only for Chinese sellers), company name, and company address. Suitable for seller profiling, seller background checks, and contact information completion. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "Query value (single value). Changes with query_type: query_type=1 fill in full seller name(case-insensitive, exact match), example: The Hate Stains Co.; query_type=2 fill in amazon seller id, example: A294P4X9EWVXLJ.",
                    "type": "string"
                },
                "query_type": {
                    "description": "Query method: 1=Accurate query by seller name (default); 2=Search by seller ID.",
                    "type": "integer",
                    "default": 1
                },
                "amz_seller_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、CA、JP、ES、IT、MX.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "seller_search",
        "description": """Multi-dimensional filtering to search Amazon sellers, supporting combination filters by category, product count, brand count, sales volume, price, fulfillment type, listing online time, etc. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Optional: query sellers by category (not limited to sub-categories). Example: 3743561.",
                    "type": "string",
                    "default": ""
                },
                "is_chinese_seller": {
                    "description": "Optional: restrict to Chinese sellers (value 1) or non-Chinese sellers (value 2). Defaults to 0.",
                    "type": "integer",
                    "default": 0
                },
                "total_product_count_min": {
                    "description": "Optional: filter sellers whose total product count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "total_product_count_max": {
                    "description": "Optional: filter sellers whose total product count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "total_brand_count_min": {
                    "description": "Optional: filter sellers whose total brand count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "total_brand_count_max": {
                    "description": "Optional: filter sellers whose total brand count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "product_count_min": {
                    "description": "Optional: filter sellers whose number of products ranked in the sub-category Top100 (Best Seller) is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "product_count_max": {
                    "description": "Optional: filter sellers whose number of products ranked in the sub-category Top100 (Best Seller) is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "brand_count_min": {
                    "description": "Optional: filter sellers whose number of brands with products ranked in the sub-category Top100 is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "brand_count_max": {
                    "description": "Optional: filter sellers whose number of brands with products ranked in the sub-category Top100 is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "product_count_ratio_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sellers whose ratio of products ranked in the sub-category Top100 is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "product_count_ratio_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sellers whose ratio of products ranked in the sub-category Top100 is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "monthly_sale_count_min": {
                    "description": "Optional: filter sellers whose estimated total monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "monthly_sale_count_max": {
                    "description": "Optional: filter sellers whose estimated total monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "listing_monthly_sale_amount_min": {
                    "description": "Optional: filter sellers whose listing monthly sales amount is greater than or equal to this value, in the smallest unit of the local currency (e.g. cents for the US site).",
                    "type": "integer",
                    "default": 0
                },
                "listing_monthly_sale_amount_max": {
                    "description": "Optional: filter sellers whose listing monthly sales amount is less than or equal to this value, in the smallest unit of the local currency (e.g. cents for the US site).",
                    "type": "integer",
                    "default": 0
                },
                "category_count_min": {
                    "description": "Optional: filter sellers whose number of operating categories is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "category_count_max": {
                    "description": "Optional: filter sellers whose number of operating categories is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "sub_category_count_min": {
                    "description": "Optional: filter sellers whose number of operating sub-categories is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "sub_category_count_max": {
                    "description": "Optional: filter sellers whose number of operating sub-categories is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "fbm_product_count_min": {
                    "description": "Optional: filter sellers whose FBM product count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "fbm_product_count_max": {
                    "description": "Optional: filter sellers whose FBM product count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "a_plus_product_count_min": {
                    "description": "Optional: filter sellers whose product count with A+ content is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "a_plus_product_count_max": {
                    "description": "Optional: filter sellers whose product count with A+ content is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "no_brand_product_count_min": {
                    "description": "Optional: filter sellers whose no-brand product count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "no_brand_product_count_max": {
                    "description": "Optional: filter sellers whose no-brand product count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "no_brand_product_count_ratio_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sellers whose no-brand product count ratio is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "no_brand_product_count_ratio_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sellers whose no-brand product count ratio is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "no_brand_product_monthly_sales_min": {
                    "description": "Optional: filter sellers whose no-brand product listing monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "no_brand_product_monthly_sales_max": {
                    "description": "Optional: filter sellers whose no-brand product listing monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "no_brand_product_sales_ratio_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sellers whose no-brand product sales ratio is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "no_brand_product_sales_ratio_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter sellers whose no-brand product sales ratio is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "average_price_min": {
                    "description": "Optional: filter sellers whose average product price is greater than or equal to this value, in the smallest unit of the local currency (e.g. cents for the US site).",
                    "type": "integer",
                    "default": 0
                },
                "average_price_max": {
                    "description": "Optional: filter sellers whose average product price is less than or equal to this value, in the smallest unit of the local currency (e.g. cents for the US site).",
                    "type": "integer",
                    "default": 0
                },
                "average_ratings_count_min": {
                    "description": "Optional: filter sellers whose average product ratings count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "average_ratings_count_max": {
                    "description": "Optional: filter sellers whose average product ratings count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "total_variation_count_min": {
                    "description": "Optional: filter sellers whose total variation count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "total_variation_count_max": {
                    "description": "Optional: filter sellers whose total variation count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "average_variation_count_min": {
                    "description": "Optional: filter sellers whose average variation count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "average_variation_count_max": {
                    "description": "Optional: filter sellers whose average variation count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "seller_online_date_start": {
                    "description": "Optional: filter sellers whose online date is not earlier than this time. Format: yyyy-MM-dd. Example: 2017-01-01.",
                    "type": "string",
                    "default": ""
                },
                "seller_online_date_end": {
                    "description": "Optional: filter sellers whose online date is not later than this time. Format: yyyy-MM-dd. Example: 2020-12-31.",
                    "type": "string",
                    "default": ""
                },
                "feedback_count_min": {
                    "description": "Optional: filter sellers whose feedback count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "feedback_count_max": {
                    "description": "Optional: filter sellers whose feedback count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "page": {
                    "description": "Page index, default 1, 20 records per page.",
                    "type": "integer",
                    "default": 1
                },
                "amz_seller_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、CA、JP、ES、IT、MX.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "seller_search_from_name",
        "description": """Query Amazon sellers, support three query methods: by seller name(default), ASIN, brand name. All are single value query. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query_type": {
                    "description": "Query type: 1=Search sellers by seller name(default), 2=Search sellers by ASIN, 3=Search sellers by brand name.",
                    "type": "integer",
                    "default": 1
                },
                "name": {
                    "description": "Search keyword (single value). Content varies with query_type: query_type=1 enter full seller name(case-insensitive), example: AnkerDirect; query_type=2 enter product ASIN to query seller of this product, example: B08N5WRWNW; query_type=3 enter brand name to query sellers operating this brand, example: Anker.",
                    "type": "string",
                    "default": ""
                },
                "page": {
                    "description": "Page index, default 1, 20 records per page.",
                    "type": "integer",
                    "default": 1
                },
                "amz_seller_site": {
                    "description": "Amazon marketplace site. Allowed: US、GB、DE、FR、CA、JP、ES、IT、MX.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "shopee_category_report",
        "description": """Query Shopee category market statistical report. Returns statistics such as sales scale, monopoly concentration, average listing days, average review count and average star rating for Top500 products in this category, excluding product rankings. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId. Example: 11035813",
                    "type": "string"
                },
                "shopee_site": {
                    "description": "Shopee site, optional. Values: VN, ID, SG, TH, MY, TW, PH, BR",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "shopee_category_request",
        "description": """Query Best Seller products under a Shopee category. Optional queryDate for historical review (only sub-categories supported). (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "The category ID to look up.",
                    "type": "string"
                },
                "query_date": {
                    "description": "Optional, format yyyy-MM-dd. If specified, used to query historical data for the natural week containing the date (only sub-categories support historical review; for non-sub-categories this parameter is invalid).",
                    "type": "string",
                    "default": None
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "shopee_category_search_from_name",
        "description": """Search related category markets on Shopee by name. Used to obtain category node IDs and category names. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The category name to search for.",
                    "type": "string"
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "shopee_category_tree",
        "description": """Query the product category structure on the Shopee platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                },
                "node_id": {
                    "description": "Optional: if specified, returns the child categories of this node_id; if not specified, returns the top-level and second-level categories. Data type: string.",
                    "type": "string",
                    "default": ""
                }
            }
        },
    },
    {
        "name": "shopee_category_trend",
        "description": """Used to query the historical trend of a Shopee category market. Each call returns one trend dimension; select the trendIndex enum accordingly. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "The category node ID to query.",
                    "type": "string",
                    "default": None
                },
                "trend_index": {
                    "description": "The historical trend type to query.",
                    "type": "string",
                    "enum": [
                        "MonthlySalesVolume",
                        "MonthlySalesAmount",
                        "AveragePrice",
                        "AverageReviewCount",
                        "AverageStarRating",
                        "SellerCount",
                        "AverageVariantCount",
                        "BrandCount",
                        "FlagshipStoreCount",
                        "FlagshipStoreRatio",
                        "FlagshipStoreMonthlySales",
                        "FlagshipStoreMonthlySalesRatio",
                        "PreferredStoreCount",
                        "PreferredStoreRatio",
                        "PreferredStoreMonthlySales",
                        "PreferredStoreMonthlySalesRatio",
                        "OrdinaryStoreCount",
                        "OrdinaryStoreRatio",
                        "OrdinaryStoreMonthlySales",
                        "OrdinaryStoreMonthlySalesRatio",
                        "Listed1MonthProductCount",
                        "Listed1MonthProductCountRatio",
                        "Listed1MonthSalesVolume",
                        "Listed1MonthSalesVolumeRatio",
                        "Listed1MonthSalesAmount",
                        "Listed1MonthSalesAmountRatio",
                        "Listed1MonthAvgStarRating",
                        "Listed1MonthAvgReviewCount",
                        "Listed1MonthAvgPrice",
                        "Listed3MonthProductCount",
                        "Listed3MonthProductCountRatio",
                        "Listed3MonthSalesVolume",
                        "Listed3MonthSalesVolumeRatio",
                        "Listed3MonthSalesAmount",
                        "Listed3MonthSalesAmountRatio",
                        "Listed3MonthAvgStarRating",
                        "Listed3MonthAvgReviewCount",
                        "Listed3MonthAvgPrice",
                        "Listed6MonthProductCount",
                        "Listed6MonthProductCountRatio",
                        "Listed6MonthSalesVolume",
                        "Listed6MonthSalesVolumeRatio",
                        "Listed6MonthSalesAmount",
                        "Listed6MonthSalesAmountRatio",
                        "Listed6MonthAvgStarRating",
                        "Listed6MonthAvgReviewCount",
                        "Listed6MonthAvgPrice",
                        "Listed12MonthProductCount",
                        "Listed12MonthProductCountRatio",
                        "Listed12MonthSalesVolume",
                        "Listed12MonthSalesVolumeRatio",
                        "Listed12MonthSalesAmount",
                        "Listed12MonthSalesAmountRatio",
                        "Listed12MonthAvgStarRating",
                        "Listed12MonthAvgReviewCount",
                        "Listed12MonthAvgPrice",
                        "Listed24MonthProductCount",
                        "Listed24MonthProductCountRatio",
                        "Listed24MonthSalesVolume",
                        "Listed24MonthSalesVolumeRatio",
                        "Listed24MonthSalesAmount",
                        "Listed24MonthSalesAmountRatio",
                        "Listed24MonthAvgStarRating",
                        "Listed24MonthAvgReviewCount",
                        "Listed24MonthAvgPrice",
                        "Top3ProductSalesVolumeRatio",
                        "Top3ProductSalesAmountRatio",
                        "Top3SellerSalesVolumeRatio",
                        "Top3SellerSalesAmountRatio",
                        "Top5ProductSalesVolumeRatio",
                        "Top5ProductSalesAmountRatio",
                        "Top5SellerSalesVolumeRatio",
                        "Top5SellerSalesAmountRatio",
                        "Top10ProductSalesVolumeRatio",
                        "Top10ProductSalesAmountRatio",
                        "Top10SellerSalesVolumeRatio",
                        "Top10SellerSalesAmountRatio"
                    ],
                    "default": "MonthlySalesVolume"
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            }
        },
    },
    {
        "name": "shopee_change_favorite_keyword",
        "description": """Move a favorited keyword on the Shopee platform to a specified dict (auto-created if it does not exist). (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to move.",
                    "type": "string"
                },
                "to_dict": {
                    "description": "The destination dict name.",
                    "type": "string"
                },
                "from_dict": {
                    "description": "Optional. If specified, only move the keyword from this source dict.",
                    "type": "string",
                    "default": ""
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "keyword",
                "to_dict"
            ]
        },
    },
    {
        "name": "shopee_del_favorite_keyword",
        "description": """Delete a specified keyword from my Shopee keyword favorites. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to delete.",
                    "type": "string"
                },
                "dict": {
                    "description": "Optional. If specified, delete the keyword from this dict only.",
                    "type": "string",
                    "default": ""
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "shopee_favorite_keyword",
        "description": """Add a keyword to my Shopee keyword favorites. If the specified dict does not exist, it is created automatically. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to favorite.",
                    "type": "string"
                },
                "dict": {
                    "description": "Optional. If specified, add the keyword to this favorites dict (auto-created if not exists).",
                    "type": "string",
                    "default": ""
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "shopee_get_favorite_keyword",
        "description": """Query the favorited keywords in my Shopee keyword favorites. Specify `dict=all` to query every keyword across all dicts. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dict": {
                    "description": "Optional. If specified, queries keywords under the given folder; pass `all` to query all keywords.",
                    "type": "string",
                    "default": ""
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 100 records.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            }
        },
    },
    {
        "name": "shopee_get_favorite_keyword_dict",
        "description": """Query the list of dicts (folders) in my Shopee keyword favorites. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 100 records.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            }
        },
    },
    {
        "name": "shopee_keyword_relation_results",
        "description": """Search Shopee related products by keyword, returning up to 20 products per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to query (e.g. summer dress).",
                    "type": "string",
                    "default": None
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            }
        },
    },
    {
        "name": "shopee_keyword_search",
        "description": """The list of trending keywords on Shopee, sorted by monthly search volume by default. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "Optional. The keyword to query (e.g. summer dress). When provided, the search is keyword-specific; otherwise it returns the trending list.",
                    "type": "string",
                    "default": None
                },
                "rank_min": {
                    "description": "Optional. Filter by minimum monthly rank.",
                    "type": "integer",
                    "default": 0
                },
                "rank_max": {
                    "description": "Optional. Filter by maximum monthly rank.",
                    "type": "integer",
                    "default": 0
                },
                "search_volume_min": {
                    "description": "Optional. Filter by minimum monthly search volume.",
                    "type": "integer",
                    "default": 0
                },
                "search_volume_max": {
                    "description": "Optional. Filter by maximum monthly search volume.",
                    "type": "integer",
                    "default": 0
                },
                "page": {
                    "description": "Optional. Page index, defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            }
        },
    },
    {
        "name": "shopee_product_content",
        "description": """Query single Shopee product content material: full image links, shop coupon and shop location. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to query.",
                    "type": "string"
                },
                "site": {
                    "description": "Shopee site, support: VN、ID、SG、TH、MY、TW、PH、BR.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "shopee_product_request",
        "description": """Query detailed information of a Shopee product. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to query.",
                    "type": "string"
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "shopee_product_search",
        "description": """Search product data on the Shopee platform with multi-dimensional filters, sorted by monthly sales volume descending. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Optional. If specified: query within a category (not limited to sub-categories).",
                    "type": "string",
                    "default": None
                },
                "price_range_min": {
                    "description": "Optional. If specified: limit minimum selling price (val >= setting value).",
                    "type": "number",
                    "default": 0
                },
                "price_range_max": {
                    "description": "Optional. If specified: limit maximum selling price (val <= setting value).",
                    "type": "number",
                    "default": 0
                },
                "month_sale_volume_range_min": {
                    "description": "Optional. If specified: limit minimum monthly sales volume (val >= setting value).",
                    "type": "integer",
                    "default": 0
                },
                "month_sale_volume_range_max": {
                    "description": "Optional. If specified: limit maximum monthly sales volume (val <= setting value).",
                    "type": "integer",
                    "default": 0
                },
                "online_date_range_min": {
                    "description": "Optional. If specified: limit listing start date (yyyy-MM-dd).",
                    "type": "string",
                    "default": None
                },
                "online_date_range_max": {
                    "description": "Optional. If specified: limit listing end date (yyyy-MM-dd).",
                    "type": "string",
                    "default": None
                },
                "star_range_min": {
                    "description": "Optional. If specified: limit minimum star rating.",
                    "type": "number",
                    "default": 0
                },
                "star_range_max": {
                    "description": "Optional. If specified: limit maximum star rating.",
                    "type": "number",
                    "default": 0
                },
                "comment_count_range_min": {
                    "description": "Optional. If specified: limit minimum comment count.",
                    "type": "integer",
                    "default": 0
                },
                "comment_count_range_max": {
                    "description": "Optional. If specified: limit maximum comment count.",
                    "type": "integer",
                    "default": 0
                },
                "variation_count_range_min": {
                    "description": "Optional. If specified: limit minimum variation count.",
                    "type": "integer",
                    "default": 0
                },
                "variation_count_range_max": {
                    "description": "Optional. If specified: limit maximum variation count.",
                    "type": "integer",
                    "default": 0
                },
                "shop_location": {
                    "description": "Optional. Shop location type: 1 = local store, 2 = cross-border store.",
                    "type": "integer",
                    "default": 0
                },
                "shop_type": {
                    "description": "Optional. Shop type: 1 = ordinary store, 2 = preferred store, 3 = flagship store.",
                    "type": "integer",
                    "default": 0
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                },
                "page": {
                    "description": "Page query, max 20 products per page. Defaults to 1 (pages start from 1, not 0).",
                    "type": "integer",
                    "default": 1
                }
            }
        },
    },
    {
        "name": "shopee_product_search_from_name",
        "description": """Search related products on Shopee by name, returning up to 20 products each call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The product name keyword to search for.",
                    "type": "string"
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                },
                "page": {
                    "description": "Page index, defaults to page 1.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "shopee_product_trend",
        "description": """Supports historical trends across five dimensions: star rating, comment count, price, cumulative sales, and last-30-day sales. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to query.",
                    "type": "string"
                },
                "query_start": {
                    "description": "Optional. Query start time (yyyy-MM-dd). Default last 1 year. When span > 1 year, each call consumes 10 credits.",
                    "type": "string",
                    "default": None
                },
                "query_end": {
                    "description": "Optional. Query end time (yyyy-MM-dd). Defaults to the current time.",
                    "type": "string",
                    "default": None
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "shopee_shop_request",
        "description": """Query Shopee seller (shop) details. Returns basic information and a Top500 snapshot of the shop's products. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "shop_id": {
                    "description": "The shop ID to query.",
                    "type": "string"
                },
                "site": {
                    "description": "Shopee site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "shop_id"
            ]
        },
    },
    {
        "name": "shopee_shop_search",
        "description": """Search Shopee sellers by seller name, product ID or brand name. Returns shop basic info, Top500 product count, sales volume, sales amount and product id list. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "Search keyword, the content changes according to query_type.",
                    "type": "string"
                },
                "query_type": {
                    "description": "Query type: 1 = by seller name (default), 2 = by product ID, 3 = by brand name.",
                    "type": "integer"
                },
                "page": {
                    "description": "Page number, default 1, max 20 sellers per page.",
                    "type": "integer",
                    "default": 1
                },
                "shopee_site": {
                    "description": "Shopee site. Values: VN, ID, SG, TH, MY, TW, PH, BR",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "VN",
                        "ID",
                        "SG",
                        "TH",
                        "MY",
                        "TW",
                        "PH",
                        "BR"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "name",
                "query_type"
            ]
        },
    },
    {
        "name": "similar_product_feature",
        "description": """Query the product features of an Amazon sub-category.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_name": {
                    "description": "The sub-category name to query (e.g. power bank, air fryer).",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "product_name"
            ]
        },
    },
    {
        "name": "temu_category_report",
        "description": """Query Temu category market statistical report. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId. Example: 2642",
                    "type": "string"
                },
                "temu_site": {
                    "description": "Temu site, default US.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "US"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "temu_category_request",
        "description": """Query Best Seller products under a Temu category market, which can be used for category data analysis. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "The category ID to query.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "temu_category_search",
        "description": """Search category data on the Temu e-commerce platform with multi-dimensional filtering. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Optional. If specified, restricts the search scope to the specified category and its sub-categories (the specified category nodeId is not limited to leaf categories).",
                    "type": "string",
                    "default": ""
                },
                "sale_count_min": {
                    "description": "Optional. If specified, filters category markets whose Top-100 product monthly sales volume is greater than or equal to this value; a larger value indicates higher product sales concentration.",
                    "type": "integer",
                    "default": 0
                },
                "sale_count_max": {
                    "description": "Optional. If specified, filters category markets whose Top-100 product monthly sales volume is less than or equal to this value; a larger value indicates higher product sales concentration.",
                    "type": "integer",
                    "default": 0
                },
                "sale_count_share_ratio_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter categories whose Top-100 to Top-600 monthly sales ratio is greater than or equal to this value; higher means more concentrated in the Top-100, lower means a long-tail category.",
                    "type": "number",
                    "default": 0
                },
                "sale_count_share_ratio_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter categories whose Top-100 to Top-600 monthly sales ratio is less than or equal to this value; higher means more concentrated in the Top-100, lower means a long-tail category.",
                    "type": "number",
                    "default": 0
                },
                "sale_count_mom_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%), negative values are allowed. Filter categories whose Top-100 monthly sales month-over-month growth rate is greater than or equal to this value; a larger value indicates faster growth.",
                    "type": "number",
                    "default": 0
                },
                "sale_count_mom_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%), negative values are allowed. Filter categories whose Top-100 monthly sales month-over-month growth rate is less than or equal to this value; a larger value indicates faster growth.",
                    "type": "number",
                    "default": 0
                },
                "sale_amount_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 monthly sales amount is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "sale_amount_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 monthly sales amount is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "price_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 product price is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "price_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 product price is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "avg_review_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 average review count is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "avg_review_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 average review count is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "avg_star_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 average star rating is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "avg_star_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 average star rating is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "seller_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 distinct seller count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "seller_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 distinct seller count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "brand_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 distinct brand count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "brand_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 distinct brand count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "top10_product_sale_count_share_ratio_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter categories whose Top-10 to Top-100 sales ratio is greater than or equal to this value; higher means stronger product concentration.",
                    "type": "number",
                    "default": 0
                },
                "top10_product_sale_count_share_ratio_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter categories whose Top-10 to Top-100 sales ratio is less than or equal to this value; higher means stronger product concentration.",
                    "type": "number",
                    "default": 0
                },
                "top10_seller_sale_count_share_ratio_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Among Top-100 products, filter categories whose Top-10 seller sales share is greater than or equal to this value; higher means stronger seller concentration.",
                    "type": "number",
                    "default": 0
                },
                "top10_seller_sale_count_share_ratio_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Among Top-100 products, filter categories whose Top-10 seller sales share is less than or equal to this value; higher means stronger seller concentration.",
                    "type": "number",
                    "default": 0
                },
                "semi_managed_shop_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 semi-managed shop count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "semi_managed_shop_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 semi-managed shop count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "semi_managed_shop_sale_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 semi-managed shop monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "semi_managed_shop_sale_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 semi-managed shop monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "semi_managed_shop_cumulative_sale_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 semi-managed shop cumulative sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "semi_managed_shop_cumulative_sale_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 semi-managed shop cumulative sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "star_seller_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 star seller count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "star_seller_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 star seller count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "star_seller_monthly_sale_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-100 star seller monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "star_seller_monthly_sale_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-100 star seller monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-600 new product count (launched within 30 days) is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-600 new product count (launched within 30 days) is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_sale_count_min": {
                    "description": "Optional. If specified, filters categories whose Top-600 new product (within 30 days) monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_sale_count_max": {
                    "description": "Optional. If specified, filters categories whose Top-600 new product (within 30 days) monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_sale_count_share_ratio_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter categories whose Top-600 new product (within 30 days) monthly sales share is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "new_product_sale_count_share_ratio_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%). Filter categories whose Top-600 new product (within 30 days) monthly sales share is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                }
            }
        },
    },
    {
        "name": "temu_category_search_from_name",
        "description": """Search Temu platform category markets by name. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The category name to search for.",
                    "type": "string"
                },
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "temu_category_tree",
        "description": """Query the product category structure on the Temu platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                },
                "node_id": {
                    "description": "Optional: if specified, returns the child categories of this node_id; if not specified, returns the top-level and second-level categories. Data type: string.",
                    "type": "string",
                    "default": ""
                }
            }
        },
    },
    {
        "name": "temu_product_request",
        "description": """Query Temu product details. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID.",
                    "type": "string"
                },
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "temu_product_search",
        "description": """Search product data on the Temu e-commerce platform with multi-dimensional filtering, sorted by monthly sales count descending. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Optional. If specified, restricts the search scope to the specified category and its sub-categories (the specified category nodeId is not limited to leaf categories).",
                    "type": "string"
                },
                "brand": {
                    "description": "Optional. If specified, queries the hot-selling products of the specified brand.",
                    "type": "string",
                    "default": ""
                },
                "seller_name": {
                    "description": "Optional. If specified, queries the hot-selling products of the specified seller.",
                    "type": "string",
                    "default": ""
                },
                "cumulative_sale_count_min": {
                    "description": "Optional. If specified, filters products whose cumulative sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "cumulative_sale_count_max": {
                    "description": "Optional. If specified, filters products whose cumulative sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "sale_count_min": {
                    "description": "Optional. If specified, filters products whose monthly sales volume is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "sale_count_max": {
                    "description": "Optional. If specified, filters products whose monthly sales volume is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "sale_amount_min": {
                    "description": "Optional. If specified, filters products whose monthly sales amount is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "sale_amount_max": {
                    "description": "Optional. If specified, filters products whose monthly sales amount is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "sale_count_mom_min": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%), negative values are allowed. Filter products whose month-over-month growth rate is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "sale_count_mom_max": {
                    "description": "Optional: expressed as a percentage from 0 to 100 (e.g. 40 means 40%), negative values are allowed. Filter products whose month-over-month growth rate is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "price_min": {
                    "description": "Optional. If specified, filters products whose price is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "price_max": {
                    "description": "Optional. If specified, filters products whose price is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "manage_type": {
                    "description": "Optional. If specified, filters products by management type. Allowed values: 0 = all, 1 = semi-managed, 2 = fully managed.",
                    "type": "integer",
                    "default": 0
                },
                "comment_count_min": {
                    "description": "Optional. If specified, filters products whose comment count is greater than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "comment_count_max": {
                    "description": "Optional. If specified, filters products whose comment count is less than or equal to this value.",
                    "type": "integer",
                    "default": 0
                },
                "star_min": {
                    "description": "Optional. If specified, filters products whose star rating is greater than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "star_max": {
                    "description": "Optional. If specified, filters products whose star rating is less than or equal to this value.",
                    "type": "number",
                    "default": 0
                },
                "sale_time_min": {
                    "description": "Optional. If specified, filters products by listing start date (yyyy-MM-dd).",
                    "type": "string",
                    "default": ""
                },
                "sale_time_max": {
                    "description": "Optional. If specified, filters products by listing end date (yyyy-MM-dd).",
                    "type": "string",
                    "default": ""
                },
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                },
                "page": {
                    "description": "Pagination, at most 20 products per page. Defaults to 1 (page index starts from 1, not 0).",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "temu_product_search_from_name",
        "description": """Search Temu products by name, returning 20 products per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The product name to search for.",
                    "type": "string"
                },
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "temu_product_trend",
        "description": """Query product historical trend data, returning monthly trends for sales count, cumulative sales count, sales amount, average price, comment count, and star rating. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to query.",
                    "type": "string"
                },
                "query_start": {
                    "description": "Optional. Start date of the trend query range, format yyyy-MM-dd. Default: past 1 year. When querying beyond 1 year, each call costs 10 credits.",
                    "type": "string",
                    "default": None
                },
                "query_end": {
                    "description": "Optional. End date of the trend query range, format yyyy-MM-dd. Defaults to current time.",
                    "type": "string",
                    "default": None
                },
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "temu_shop_request",
        "description": """Query Temu seller (shop) details. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "shop_id": {
                    "description": "The shop ID to query.",
                    "type": "string"
                },
                "site": {
                    "description": "Temu site.",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "shop_id"
            ]
        },
    },
    {
        "name": "temu_shop_search",
        "description": """Search Temu sellers by seller name, product ID or brand name. Returns shop basic info, sales data, top sale categories and Top500 product id list. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "Search keyword, the content changes according to query_type.",
                    "type": "string"
                },
                "query_type": {
                    "description": "Query type: 1 = by seller name, 2 = by product ID, 3 = by brand name.",
                    "type": "integer"
                },
                "page": {
                    "description": "Page number, default 1, max 20 sellers per page.",
                    "type": "integer",
                    "default": 1
                },
                "temu_site": {
                    "description": "Temu site. Values: US, EU",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "US",
                        "EU"
                    ],
                    "default": "Unknown"
                }
            },
            "required": [
                "name",
                "query_type"
            ]
        },
    },
    {
        "name": "tiktok_author_request",
        "description": """Query TikTok platform author details by author ID, US site only. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "author_id": {
                    "description": "The author ID to query (in practice accepts the author handle such as `xmw_us`).",
                    "type": "string"
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "author_id"
            ]
        },
    },
    {
        "name": "tiktok_author_search_from_name",
        "description": """Query TikTok affiliate creators in four ways: by creator name (default, fuzzy match), by product, by brand, or by seller. Returns up to 20 creators per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query_type": {
                    "description": "Query mode: 1=by creator name (default), 2=by product, 3=by brand, 4=by seller. Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "name": {
                    "description": "Query keyword; the content varies by QueryType: QueryType=1 (by creator name): creator name, case-insensitive, example: FashionLisa; QueryType=2 (by product): product ID or keyword contained in the product title (Chinese supported), queries creators promoting the product, example: 1729448464509734958; QueryType=3 (by brand): full brand name, exact match, multiple brands separated by commas, up to 10 brands, example: medicube; QueryType=4 (by seller): shop ID, queries creators partnering with this seller, example: 7495830785034323995. Example: 1.",
                    "type": "string",
                    "default": None
                },
                "page": {
                    "description": "Pagination, up to 100 creators per page, default 1. Example: 1.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "tiktok_brand_search_from_name",
        "description": """Query brands on TikTok in three ways: by product (default, product ID or title keyword, Chinese supported), by brand name (fuzzy match), or by shop ID. Returns up to 20 brands per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query_type": {
                    "description": "Query mode: 1=by product (default), 2=by name, 3=by seller. Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "name": {
                    "description": "Query keyword; the content varies by QueryType: QueryType=1 (by product): product ID or keyword contained in the product title (Chinese supported), queries brands related to the product, example: 1729532560217314285; QueryType=2 (by name): brand name, fuzzy match, example: DJI; QueryType=3 (by seller): shop ID, queries brands involved in products on sale by this seller, example: 7495830785034323995.",
                    "type": "string",
                    "default": None
                },
                "page": {
                    "description": "Pagination, up to 100 brands per page. Defaults to page 1 (page index starts from 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "tiktok_category_report",
        "description": """Query TikTok category market statistical report, return sales scale, monopoly concentration, average review count and average star rating of Top300 products in this category, excluding product rankings.""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId. Example: 601281.",
                    "type": "string"
                },
                "tiktok_site": {
                    "description": "TikTok site. Values: US,GB,DE,FR,IT,ES,JP,ID,VN,TH,MY,PH,SG,BR,MX,SA,AE. Default US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "US"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "tiktok_category_request",
        "description": """Query Best Seller products under a TikTok category market, which can be used for category data analysis. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "The category ID to query. Example: 601281.",
                    "type": "string"
                },
                "page": {
                    "description": "Pagination, up to 20 products per page. Defaults to page 1 (page index starts from 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "tiktok_category_search",
        "description": """Search category data on the TikTok e-commerce platform with multi-dimensional filtering. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {
                    "description": "Pagination, up to 20 categories per page. Defaults to page 1 (page index starts from 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "node_id": {
                    "description": "Optional. If specified: limit the search scope to the specified category and its sub-categories (the specified nodeId is not limited to leaf categories). Example: 601281.",
                    "type": "string",
                    "default": None
                },
                "avg_review_count_min": {
                    "description": "Optional. If specified: filter categories whose average review count is greater than or equal to this value (val >= setting value). Example: 10.",
                    "type": "integer",
                    "default": 0
                },
                "avg_review_count_max": {
                    "description": "Optional. If specified: filter categories whose average review count is less than or equal to this value (val <= setting value). Example: 5000.",
                    "type": "integer",
                    "default": 0
                },
                "avg_star_min": {
                    "description": "Optional. If specified: filter categories whose average star rating is greater than or equal to this value (val >= setting value). Example: 4.0.",
                    "type": "number",
                    "default": 0.0
                },
                "avg_star_max": {
                    "description": "Optional. If specified: filter categories whose average star rating is less than or equal to this value (val <= setting value). Example: 4.9.",
                    "type": "number",
                    "default": 0.0
                },
                "source_shop_count_min": {
                    "description": "Optional. If specified: filter categories whose Top-300 products come from at least this many shops (val >= setting value); fewer shops means stronger shop monopoly. Example: 5.",
                    "type": "integer",
                    "default": 0
                },
                "source_shop_count_max": {
                    "description": "Optional. If specified: filter categories whose Top-300 products come from at most this many shops (val <= setting value). Example: 100.",
                    "type": "integer",
                    "default": 0
                },
                "top10_product_monthly_sale_count_share_ratio_min": {
                    "description": "Optional. If specified: minimum Top-10 product monthly sales share (val >= setting value), in %; larger means stronger product sales monopoly. Example: 10 means 10%.",
                    "type": "number",
                    "default": 0.0
                },
                "top10_product_monthly_sale_count_share_ratio_max": {
                    "description": "Optional. If specified: maximum Top-10 product monthly sales share (val <= setting value), in %. Example: 60 means 60%.",
                    "type": "number",
                    "default": 0.0
                },
                "top10_seller_monthly_sale_count_share_ratio_min": {
                    "description": "Optional. If specified: minimum Top-10 seller monthly sales share (val >= setting value), in %; larger means stronger seller monopoly. Example: 10 means 10%.",
                    "type": "number",
                    "default": 0.0
                },
                "top10_seller_monthly_sale_count_share_ratio_max": {
                    "description": "Optional. If specified: maximum Top-10 seller monthly sales share (val <= setting value), in %. Example: 50 means 50%.",
                    "type": "number",
                    "default": 0.0
                },
                "top10_product_weekly_sale_count_share_ratio_min": {
                    "description": "Optional. If specified: minimum Top-10 product weekly sales share (val >= setting value), in %. Example: 10 means 10%.",
                    "type": "number",
                    "default": 0.0
                },
                "top10_product_weekly_sale_count_share_ratio_max": {
                    "description": "Optional. If specified: maximum Top-10 product weekly sales share (val <= setting value), in %. Example: 60 means 60%.",
                    "type": "number",
                    "default": 0.0
                },
                "monthly_sale_count_min": {
                    "description": "Optional. If specified: minimum monthly sales count of the category's Top-300 products (val >= setting value). Example: 1000.",
                    "type": "integer",
                    "default": 0
                },
                "monthly_sale_count_max": {
                    "description": "Optional. If specified: maximum monthly sales count of the category's Top-300 products (val <= setting value). Example: 100000.",
                    "type": "integer",
                    "default": 0
                },
                "monthly_sale_amount_min": {
                    "description": "Optional. If specified: minimum monthly sales amount of the category's Top-300 products (val >= setting value). Example: 100.",
                    "type": "number",
                    "default": 0.0
                },
                "monthly_sale_amount_max": {
                    "description": "Optional. If specified: maximum monthly sales amount of the category's Top-300 products (val <= setting value). Example: 1000.",
                    "type": "number",
                    "default": 0.0
                },
                "cumulative_sale_count_min": {
                    "description": "Optional. If specified: minimum cumulative sales count of the category's Top-300 products (val >= setting value). Example: 5000.",
                    "type": "integer",
                    "default": 0
                },
                "cumulative_sale_count_max": {
                    "description": "Optional. If specified: maximum cumulative sales count of the category's Top-300 products (val <= setting value). Example: 500000.",
                    "type": "integer",
                    "default": 0
                },
                "avg_price_min": {
                    "description": "Optional. If specified: minimum average selling price (val >= setting value). Example: 10.00.",
                    "type": "number",
                    "default": 0.0
                },
                "avg_price_max": {
                    "description": "Optional. If specified: maximum average selling price (val <= setting value). Example: 100.00.",
                    "type": "number",
                    "default": 0.0
                },
                "new_product_count_min": {
                    "description": "Optional. If specified: minimum count of new products listed within 3 months (val >= setting value). Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_count_max": {
                    "description": "Optional. If specified: maximum count of new products listed within 3 months (val <= setting value). Example: 50.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_monthly_sale_count_min": {
                    "description": "Optional. If specified: minimum monthly sales count of new products listed within 3 months (val >= setting value). Example: 100.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_monthly_sale_count_max": {
                    "description": "Optional. If specified: maximum monthly sales count of new products listed within 3 months (val <= setting value). Example: 10000.",
                    "type": "integer",
                    "default": 0
                },
                "new_product_monthly_sale_amount_min": {
                    "description": "Optional. If specified: minimum monthly sales amount of new products listed within 3 months (val >= setting value). Example: 1000.00.",
                    "type": "number",
                    "default": 0.0
                },
                "new_product_monthly_sale_amount_max": {
                    "description": "Optional. If specified: maximum monthly sales amount of new products listed within 3 months (val <= setting value). Example: 5000.",
                    "type": "number",
                    "default": 0.0
                },
                "new_product_monthly_sale_count_share_ratio_min": {
                    "description": "Optional. If specified: minimum monthly-sales share of new products listed within 3 months (val >= setting value), in %. Example: 10 means 10%.",
                    "type": "number",
                    "default": 0.0
                },
                "new_product_monthly_sale_count_share_ratio_max": {
                    "description": "Optional. If specified: maximum monthly-sales share of new products listed within 3 months (val <= setting value), in %. Example: 30 means 30%.",
                    "type": "number",
                    "default": 0.0
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "tiktok_category_search_from_name",
        "description": """Search related categories on the TikTok platform by name. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The name of the category to search for.",
                    "type": "string"
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "tiktok_category_tree",
        "description": """Query the product category structure on the Tiktok platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "site": {
                    "description": "TikTok site. ",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                },
                "node_id": {
                    "description": "Optional: if specified, returns the child categories of this node_id; if not specified, returns the top-level and second-level categories. Data type: string.",
                    "type": "string",
                    "default": ""
                }
            }
        },
    },
    {
        "name": "tiktok_category_trend",
        "description": """Query the historical trend of a TikTok category market across 30+ dimensions such as monthly sales volume, sales amount, average price, and average star rating. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "The category nodeId to query. Example: 601281.",
                    "type": "string"
                },
                "trend_index": {
                    "description": "Historical trend type: 0=monthly sales count, 1=monthly sales count MoM, 2=monthly sales amount, 3=monthly sales amount MoM, 4=weekly sales count, 5=weekly sales count WoW, 6=weekly sales amount, 7=weekly sales amount WoW, 8=cumulative sales count, 9=average selling price, 10=average price MoM, 11=median selling price, 12=median price MoM, 13=average review count, 14=average star rating, 15=Top-10 product monthly sales share, 16=Top-10 product weekly sales share, 17=Top-10 seller monthly sales share, 18=Top-10 seller weekly sales share, 19=product count listed within 3 months, 20=monthly sales count of products listed within 3 months, 21=monthly sales amount of products listed within 3 months, 22=average price of products listed within 3 months, 23=monthly sales share of products listed within 3 months, 24=average star of products listed within 3 months, 25=average review count of products listed within 3 months, 26=product count listed within 6 months, 27=monthly sales count of products listed within 6 months, 28=monthly sales amount of products listed within 6 months, 29=average price of products listed within 6 months, 30=monthly sales share of products listed within 6 months, 31=average star of products listed within 6 months, 32=average review count of products listed within 6 months, 33=average variation count.",
                    "type": "integer",
                    "default": 0
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "tiktok_product_request",
        "description": """Query detailed information of a TikTok product. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to query. Example: 1729487740917617322.",
                    "type": "string"
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "tiktok_product_search",
        "description": """Search product data on the TikTok e-commerce platform with multi-dimensional filtering. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {
                    "description": "Pagination, up to 20 products per page. Defaults to page 1 (page index starts from 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "node_id": {
                    "description": "Optional. If specified: limit the search scope to the specified category and its sub-categories (the specified nodeId is not limited to leaf categories). Example: 601281.",
                    "type": "string",
                    "default": None
                },
                "brand": {
                    "description": "Optional. If specified: query best-selling products of the brand. Example: Anker.",
                    "type": "string",
                    "default": None
                },
                "seller_name": {
                    "description": "Optional. If specified: query best-selling products by seller name.",
                    "type": "string",
                    "default": None
                },
                "seller_id": {
                    "description": "Optional. If specified: query best-selling products by seller ID.",
                    "type": "string",
                    "default": None
                },
                "price_min": {
                    "description": "Optional. If specified: filter products whose selling price is greater than or equal to this value. Example: 20.00.",
                    "type": "number",
                    "default": 0.0
                },
                "price_max": {
                    "description": "Optional. If specified: filter products whose selling price is less than or equal to this value. Example: 50.00.",
                    "type": "number",
                    "default": 0.0
                },
                "month_sale_count_min": {
                    "description": "Optional. If specified: filter products whose monthly sales count is greater than or equal to this value. Example: 500.",
                    "type": "integer",
                    "default": 0
                },
                "month_sale_count_max": {
                    "description": "Optional. If specified: filter products whose monthly sales count is less than or equal to this value. Example: 1000.",
                    "type": "integer",
                    "default": 0
                },
                "weekly_sale_count_min": {
                    "description": "Optional. If specified: filter products whose weekly sales count is greater than or equal to this value. Example: 500.",
                    "type": "integer",
                    "default": 0
                },
                "weekly_sale_count_max": {
                    "description": "Optional. If specified: filter products whose weekly sales count is less than or equal to this value. Example: 1000.",
                    "type": "integer",
                    "default": 0
                },
                "exposure_time_min": {
                    "description": "Optional. If specified: filter products whose exposure time is on or after this date, format yyyy-MM-dd. Example: 2025-01-01.",
                    "type": "string",
                    "default": None
                },
                "exposure_time_max": {
                    "description": "Optional. If specified: filter products whose exposure time is on or before this date, format yyyy-MM-dd. Example: 2026-01-01.",
                    "type": "string",
                    "default": None
                },
                "star_min": {
                    "description": "Optional. If specified: filter products whose star rating is greater than or equal to this value. Example: 4.0.",
                    "type": "number",
                    "default": 0.0
                },
                "star_max": {
                    "description": "Optional. If specified: filter products whose star rating is less than or equal to this value. Example: 4.8.",
                    "type": "number",
                    "default": 0.0
                },
                "review_count_min": {
                    "description": "Optional. If specified: filter products whose review count is greater than or equal to this value. Example: 50.",
                    "type": "integer",
                    "default": 0
                },
                "review_count_max": {
                    "description": "Optional. If specified: filter products whose review count is less than or equal to this value. Example: 500.",
                    "type": "integer",
                    "default": 0
                },
                "variation_count_min": {
                    "description": "Optional. If specified: filter products whose variation count is greater than or equal to this value. Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "variation_count_max": {
                    "description": "Optional. If specified: filter products whose variation count is less than or equal to this value. Example: 10.",
                    "type": "integer",
                    "default": 0
                },
                "ship_location": {
                    "description": "Shipping origin: 1=local, 2=overseas.",
                    "type": "integer",
                    "default": 0
                },
                "shop_type": {
                    "description": "Shop type: 1=Gold-star seller, 2=Silver-star seller, 3=official store, 4=regular seller.",
                    "type": "integer",
                    "default": 0
                },
                "author_count_count_min": {
                    "description": "Optional. If specified: filter products whose affiliate creator count is greater than or equal to this value. Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "author_count_count_max": {
                    "description": "Optional. If specified: filter products whose affiliate creator count is less than or equal to this value. Example: 10.",
                    "type": "integer",
                    "default": 0
                },
                "video_count_count_min": {
                    "description": "Optional. If specified: filter products whose promo video count is greater than or equal to this value. Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "video_count_count_max": {
                    "description": "Optional. If specified: filter products whose promo video count is less than or equal to this value. Example: 10.",
                    "type": "integer",
                    "default": 0
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "tiktok_product_search_from_name",
        "description": """Search related products on TikTok in six ways: by product name (default, fuzzy match), by title keyword, by contained words (all must appear in the title), by seller ID, by brand, or by creator. Returns up to 20 products per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "Query keyword; the content varies by QueryType: QueryType=1 (by product name): product name keyword, example: power bank; QueryType=2 (by title keyword): product title keyword, example: Magnetic Power Bank; QueryType=3 (by contained words): multiple words separated by commas, returns products whose title contains all words, example: power,bank,apple; QueryType=4 (by seller): seller ID, queries products on sale by this seller, example: 7494349590325003646; QueryType=5 (by brand): full brand name, multiple brands separated by commas, up to 10 brands, example: Anker,Baseus; QueryType=6 (by creator): creator name, queries products promoted by this creator, example: xmw_us. Example: power bank.",
                    "type": "string",
                    "default": None
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                },
                "query_type": {
                    "description": "Query mode: 1=by product name (default), 2=by title keyword, 3=by contained words, 4=by seller, 5=by brand, 6=by creator. Example: 1.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "tiktok_product_trend",
        "description": """Query product historical trend data on TikTok, returning trends for sales count, cumulative sales count, sales amount, average price, review count, star rating, new promo video count, and new promo author count; supports weekly or monthly granularity. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to query. Example: 1729487740917617322.",
                    "type": "string"
                },
                "type": {
                    "description": "type=1 weekly (costs 10 credits); type=2 monthly (default, costs 5 credit).",
                    "type": "integer",
                    "default": 2
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "tiktok_shop_query",
        "description": """Search TikTok sellers by store name or product ID. Returns seller basic info, sales data and top 3 categories. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "Search keyword, the content changes according to query_type.",
                    "type": "string"
                },
                "query_type": {
                    "description": "Query type: 1 = by store name (default, fuzzy match), 2 = by product ID.",
                    "type": "integer",
                    "default": 1
                },
                "page": {
                    "description": "Page number, default 1, max 20 sellers per page.",
                    "type": "integer",
                    "default": 1
                },
                "tiktok_site": {
                    "description": "TikTok site. Values: US, MY, PH, VN, TH, ID, GB, JP",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "tiktok_shop_request",
        "description": """Query details of a TikTok seller by shop ID. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "shop_id": {
                    "description": "The Shop ID. Example: 8646932002846773930.",
                    "type": "string"
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "shop_id"
            ]
        },
    },
    {
        "name": "tiktok_shop_search",
        "description": """Search sellers on the TikTok e-commerce platform with multi-dimensional filtering. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {
                    "description": "Pagination, up to 20 sellers per page. Defaults to page 1 (page index starts from 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "node_id": {
                    "description": "Optional. If specified: query sellers by category (not limited to leaf categories). Example: 601281.",
                    "type": "string",
                    "default": None
                },
                "seller_product_count_min": {
                    "description": "Optional. If specified: filter sellers whose product count is greater than or equal to this value (val >= setting value). Example: 10.",
                    "type": "integer",
                    "default": 0
                },
                "seller_product_count_max": {
                    "description": "Optional. If specified: filter sellers whose product count is less than or equal to this value (val <= setting value). Example: 1000.",
                    "type": "integer",
                    "default": 0
                },
                "seller_cumulative_sale_count_min": {
                    "description": "Optional. If specified: filter sellers whose cumulative sales count is greater than or equal to this value (val >= setting value). Example: 5000.",
                    "type": "integer",
                    "default": 0
                },
                "seller_cumulative_sale_count_max": {
                    "description": "Optional. If specified: filter sellers whose cumulative sales count is less than or equal to this value (val <= setting value). Example: 500000.",
                    "type": "integer",
                    "default": 0
                },
                "seller_review_count_min": {
                    "description": "Optional. If specified: filter sellers whose review count is greater than or equal to this value (val >= setting value). Example: 100.",
                    "type": "integer",
                    "default": 0
                },
                "seller_review_count_max": {
                    "description": "Optional. If specified: filter sellers whose review count is less than or equal to this value (val <= setting value). Example: 10000.",
                    "type": "integer",
                    "default": 0
                },
                "product_count_min": {
                    "description": "Optional. If specified: minimum number of the seller's products ranked in leaf-category Top-300 (val >= setting value). Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "product_count_max": {
                    "description": "Optional. If specified: maximum number of the seller's products ranked in leaf-category Top-300 (val <= setting value). Example: 50.",
                    "type": "integer",
                    "default": 0
                },
                "weekly_sale_count_min": {
                    "description": "Optional. If specified: minimum weekly sales count of the seller's Top-300 products (val >= setting value). Example: 100.",
                    "type": "integer",
                    "default": 0
                },
                "weekly_sale_count_max": {
                    "description": "Optional. If specified: maximum weekly sales count of the seller's Top-300 products (val <= setting value). Example: 10000.",
                    "type": "integer",
                    "default": 0
                },
                "weekly_sale_amount_min": {
                    "description": "Optional. If specified: minimum weekly sales amount of the seller's Top-300 products (val >= setting value). Example: 1000.00.",
                    "type": "number",
                    "default": 0.0
                },
                "weekly_sale_amount_max": {
                    "description": "Optional. If specified: maximum weekly sales amount of the seller's Top-300 products (val <= setting value). Example: 100000.00.",
                    "type": "number",
                    "default": 0.0
                },
                "monthly_sale_count_min": {
                    "description": "Optional. If specified: minimum monthly sales count of the seller's Top-300 products (val >= setting value). Example: 500.",
                    "type": "integer",
                    "default": 0
                },
                "monthly_sale_count_max": {
                    "description": "Optional. If specified: maximum monthly sales count of the seller's Top-300 products (val <= setting value). Example: 50000.",
                    "type": "integer",
                    "default": 0
                },
                "monthly_sale_amount_min": {
                    "description": "Optional. If specified: minimum monthly sales amount of the seller's Top-300 products (val >= setting value). Example: 5000.00.",
                    "type": "number",
                    "default": 0.0
                },
                "monthly_sale_amount_max": {
                    "description": "Optional. If specified: maximum monthly sales amount of the seller's Top-300 products (val <= setting value). Example: 500000.00.",
                    "type": "number",
                    "default": 0.0
                },
                "star_min": {
                    "description": "Optional. If specified: filter sellers whose rating is greater than or equal to this value (val >= setting value). Example: 4.0.",
                    "type": "number",
                    "default": 0.0
                },
                "star_max": {
                    "description": "Optional. If specified: filter sellers whose rating is less than or equal to this value (val <= setting value). Example: 4.9.",
                    "type": "number",
                    "default": 0.0
                },
                "shop_type": {
                    "description": "Optional. If specified: Shop type: 1 = Gold Star Seller, 2 = Silver Star Seller, 3 = Official Shop, 4 = Regular Seller.",
                    "type": "integer",
                    "default": 0
                },
                "fans_count_min": {
                    "description": "Optional. If specified: filter sellers whose follower count is greater than or equal to this value (val >= setting value). Example: 1000.",
                    "type": "integer",
                    "default": 0
                },
                "fans_count_max": {
                    "description": "Optional. If specified: filter sellers whose follower count is less than or equal to this value (val <= setting value). Example: 1000000.",
                    "type": "integer",
                    "default": 0
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "tiktok_shop_search_from_name",
        "description": """Query TikTok sellers in three ways: by shop name (default), by product name, or by brand. Returns up to 20 sellers per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query_type": {
                    "description": "Query mode: 1=by seller name (default), 2=by product name, 3=by brand. Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "name": {
                    "description": "Query keyword; the content varies by QueryType: QueryType=1 (by seller name): seller (shop) name, example: FashionStore; QueryType=2 (by product name): product name keyword, fuzzy match, queries sellers dealing in such products, example: summer dress; QueryType=3 (by brand): brand name, queries sellers dealing in the brand, example: Anker.",
                    "type": "string",
                    "default": None
                },
                "page": {
                    "description": "Pagination, up to 100 sellers per page, default 1. Example: 1.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "tiktok_video_request",
        "description": """Query details of a TikTok video, including video data, creator data, and the promoted product ID. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "video_id": {
                    "description": "The video ID to query. Example: 7661686423367453965.",
                    "type": "string"
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "video_id"
            ]
        },
    },
    {
        "name": "tiktok_video_search_from_name",
        "description": """Search TikTok promo videos in six ways: by title (default, fuzzy match), by product, by seller, by brand, by creator, or by tag (multiple tags supported). Returns up to 20 videos per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query_type": {
                    "description": "Query mode: 1=by title (default, fuzzy match), 2=by product, 3=by seller, 4=by brand, 5=by creator, 6=by tag. Example: 1.",
                    "type": "integer",
                    "default": 0
                },
                "name": {
                    "description": "Query keyword; the content varies by QueryType: QueryType=1 (by title): shopping video title keyword, example: zip up jacket; QueryType=2 (by product): product ID, queries shopping videos related to the product, example: 1729396594741908129; QueryType=3 (by seller): shop ID, queries shopping videos related to this seller, example: 7495830785034323995; QueryType=4 (by brand): brand name, queries shopping videos related to the brand, example: medicube; QueryType=5 (by creator): creator ID, queries shopping videos posted by this creator, example: diegolinkk; QueryType=6 (by tag): video tag name, queries shopping videos containing the tag; multiple tags supported, separated by commas, example: #SummerFashion,#tiktokshop.",
                    "type": "string",
                    "default": None
                },
                "page": {
                    "description": "Pagination, up to 100 items per page, default 1. Example: 1.",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            }
        },
    },
    {
        "name": "tiktok_video_tag_search",
        "description": """Query TikTok video tag statistics based on videos carrying the tag; can be used to analyze trending videos, new tags, tag-related views, and promoted product counts. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tag_name": {
                    "description": "The tag name to query. Example: fashion.",
                    "type": "string"
                },
                "page": {
                    "description": "Pagination, up to 20 tags per page. Defaults to page 1 (page index starts from 1, not 0).",
                    "type": "integer",
                    "default": 1
                },
                "site": {
                    "description": "TikTok site.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "MY",
                        "PH",
                        "VN",
                        "TH",
                        "ID",
                        "GB",
                        "JP"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "tag_name"
            ]
        },
    },
    {
        "name": "unmet_demand_keywords",
        "description": """Query related keywords and metrics for an unmet consumer demand, used for title, bullet points and ad layout. 20 items per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_id": {
                    "description": "demand_id from unmet demand list. Required.",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                },
                "page": {
                    "description": "Page index, default 1, 20 items per page.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "demand_id"
            ]
        },
    },
    {
        "name": "unmet_demand_request",
        "description": """Query unmet consumer demand. When node_id is passed, returns demands under that category; without node_id, cross-category search. Supports filtering by search volume, growth rate, purchase and session metrics. 20 items per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category node id. Optional. Example: 3977011",
                    "type": "string"
                },
                "search_volume_min": {
                    "description": "Minimum monthly search volume.",
                    "type": "integer"
                },
                "search_volume_max": {
                    "description": "Maximum monthly search volume.",
                    "type": "integer"
                },
                "search_volume_growth_rate_min": {
                    "description": "Minimum monthly search volume growth rate (%).",
                    "type": "number"
                },
                "search_volume_growth_rate_max": {
                    "description": "Maximum monthly search volume growth rate (%).",
                    "type": "number"
                },
                "click_growth_rate_min": {
                    "description": "Minimum click growth rate (%).",
                    "type": "number"
                },
                "click_growth_rate_max": {
                    "description": "Maximum click growth rate (%).",
                    "type": "number"
                },
                "purchase_count_min": {
                    "description": "Minimum monthly purchase count.",
                    "type": "integer"
                },
                "purchase_count_max": {
                    "description": "Maximum monthly purchase count.",
                    "type": "integer"
                },
                "purchase_rate_min": {
                    "description": "Minimum purchase rate (%).",
                    "type": "number"
                },
                "purchase_rate_max": {
                    "description": "Maximum purchase rate (%).",
                    "type": "number"
                },
                "session_click_count_min": {
                    "description": "Minimum session click count.",
                    "type": "integer"
                },
                "session_click_count_max": {
                    "description": "Maximum session click count.",
                    "type": "integer"
                },
                "session_click_rate_min": {
                    "description": "Minimum session click rate (%).",
                    "type": "number"
                },
                "session_click_rate_max": {
                    "description": "Maximum session click rate (%).",
                    "type": "number"
                },
                "session_purchase_click_count_min": {
                    "description": "Minimum session purchase click count.",
                    "type": "integer"
                },
                "session_purchase_click_count_max": {
                    "description": "Maximum session purchase click count.",
                    "type": "integer"
                },
                "session_purchase_rate_min": {
                    "description": "Minimum session purchase rate (%).",
                    "type": "number"
                },
                "session_purchase_rate_max": {
                    "description": "Maximum session purchase rate (%).",
                    "type": "number"
                },
                "session_search_conversion_rate_min": {
                    "description": "Minimum session search conversion rate (%).",
                    "type": "number"
                },
                "session_search_conversion_rate_max": {
                    "description": "Maximum session search conversion rate (%).",
                    "type": "number"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                },
                "page": {
                    "description": "Page index, default 1, 20 items per page.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "node_id",
                "search_volume_min",
                "search_volume_max",
                "search_volume_growth_rate_min",
                "search_volume_growth_rate_max",
                "click_growth_rate_min",
                "click_growth_rate_max",
                "purchase_count_min",
                "purchase_count_max",
                "purchase_rate_min",
                "purchase_rate_max",
                "session_click_count_min",
                "session_click_count_max",
                "session_click_rate_min",
                "session_click_rate_max",
                "session_purchase_click_count_min",
                "session_purchase_click_count_max",
                "session_purchase_rate_min",
                "session_purchase_rate_max",
                "session_search_conversion_rate_min",
                "session_search_conversion_rate_max"
            ]
        },
    },
    {
        "name": "unmet_demand_return_reasons",
        "description": """Query return reason analysis for unmet demand, including theme, mention percentage and trend from last six months. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_id": {
                    "description": "demand_id from unmet demand list. Required.",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                }
            },
            "required": [
                "demand_id"
            ]
        },
    },
    {
        "name": "unmet_demand_review_insights",
        "description": """Query buyer review insights for unmet demand, returns theme, mention percentage, summaries and six-month trend for positive or negative sentiment. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_id": {
                    "description": "demand_id from unmet demand list. Required.",
                    "type": "string"
                },
                "sentiment": {
                    "description": "Sentiment: 1=positive, 2=negative. Required.",
                    "type": "integer",
                    "default": 1
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                }
            },
            "required": [
                "demand_id"
            ]
        },
    },
    {
        "name": "unmet_demand_search_from_name",
        "description": """Fuzzy search unmet consumer demand by demand name. 20 items per page. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_name": {
                    "description": "Demand name for fuzzy matching. Required. Example: ps5 controller",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                },
                "page": {
                    "description": "Page index, default 1, 20 items per page.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "demand_name"
            ]
        },
    },
    {
        "name": "unmet_demand_top_products",
        "description": """Query top 100 products by click count under unmet demand in last 90 days. 20 items per page, maximum 5 pages. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_id": {
                    "description": "demand_id from unmet demand list. Required.",
                    "type": "string"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                },
                "page": {
                    "description": "Page index, default 1, 20 items per page, total 5 pages.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "demand_id"
            ]
        },
    },
    {
        "name": "unmet_demand_trend",
        "description": """Query monthly trend for a selected metric of unmet consumer demand, returns up to two years monthly values. One metric per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_id": {
                    "description": "demand_id from unmet demand list. Required. Example: a1b2c3d4e5f60718",
                    "type": "string"
                },
                "trend_index": {
                    "description": "Trend index: 0=search volume,1=search conversion rate,2=avg sales,3=avg price,4=top5 avg price,5=product count,6=product count 80% click,7=new product count,8=top5 click share,9=top20 click share,10=top5 brand share,11=top20 brand share,12=seller/vendor count,13=brand count,14=avg rating. Required.",
                    "type": "integer"
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US.",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "Unknow"
                }
            },
            "required": [
                "demand_id",
                "trend_index"
            ]
        },
    },
    {
        "name": "variation_sales_trend",
        "description": """Query the historical monthly sales sequence of a specified Amazon ASIN and return the monthly published sales data for this ASIN. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asin": {
                    "description": "Product ASIN. Example: B0CVM8TXHP [Required]",
                    "type": "string",
                    "default": ""
                },
                "amz_site": {
                    "description": "Amazon marketplace site. Allowed: US, GB, DE, FR, IN, CA, JP, ES, IT, MX, AE, AU, BR, SA. Default: US",
                    "type": "string",
                    "enum": [
                        "Unknow",
                        "US",
                        "GB",
                        "DE",
                        "FR",
                        "IN",
                        "CA",
                        "JP",
                        "ES",
                        "IT",
                        "MX",
                        "AE",
                        "AU",
                        "BR",
                        "SA"
                    ],
                    "default": "US"
                }
            }
        },
    },
    {
        "name": "walmart_category_report",
        "description": """Query Walmart category market statistical report, return sales scale, brand and seller monopoly degree, Walmart-owned share, price range, average variation count, average WFS fee and review distribution statistical results of Top100 products in this category, excluding product rankings. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Category NodeId. Example: 90546",
                    "type": "string"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "walmart_category_report_by_node_id",
        "description": """Query the real-time Top 100 best-selling product data report for a specified category on the Walmart e-commerce platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "The leaf category nodeId to query this specific category data.",
                    "type": "string"
                }
            },
            "required": [
                "node_id"
            ]
        },
    },
    {
        "name": "walmart_category_search_from_name",
        "description": """Search related category markets on Walmart by name. Used to obtain category node IDs and category names. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The category name to search for.",
                    "type": "string"
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "walmart_category_tree",
        "description": """Query the product category structure on the Walmart platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {
                    "description": "Optional: if specified, returns the child categories of this node_id; if not specified, returns the top-level and second-level categories. Data type: string.",
                    "type": "string",
                    "default": ""
                }
            }
        },
    },
    {
        "name": "walmart_change_favorite_keyword",
        "description": """Move a favorited keyword in my Walmart platform keyword library to a specified collection; if the collection does not exist, a new one will be created. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to move.",
                    "type": "string"
                },
                "to_dict": {
                    "description": "The destination collection name.",
                    "type": "string"
                },
                "from_dict": {
                    "description": "Optional. If specified, move the keyword from this source collection.",
                    "type": "string",
                    "default": ""
                }
            },
            "required": [
                "keyword",
                "to_dict"
            ]
        },
    },
    {
        "name": "walmart_del_favorite_keyword",
        "description": """Delete a specific favorited keyword from my Walmart platform keyword library. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to delete.",
                    "type": "string"
                },
                "dict": {
                    "description": "Optional. If specified, delete the keyword under the specified collection.",
                    "type": "string",
                    "default": ""
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "walmart_favorite_keyword",
        "description": """Add a keyword favorite in my Walmart platform keyword library. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to favorite.",
                    "type": "string"
                },
                "dict": {
                    "description": "Optional. If specified, add the keyword to the specified collection.",
                    "type": "string",
                    "default": ""
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "walmart_get_favorite_keyword",
        "description": """Query the keywords in my Walmart platform keyword library. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dict": {
                    "description": "Optional. If specified, query the keywords under the specified collection; to query all keywords, pass the value `all`.",
                    "type": "string",
                    "default": ""
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 100 records.",
                    "type": "integer",
                    "default": 1
                }
            }
        },
    },
    {
        "name": "walmart_get_favorite_keyword_dict",
        "description": """Query the collection list of my Walmart platform keyword library. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 100 records.",
                    "type": "integer",
                    "default": 1
                }
            }
        },
    },
    {
        "name": "walmart_keyword_detail",
        "description": """Query the details of a hot-search keyword on the Walmart e-commerce platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to query.",
                    "type": "string"
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "walmart_keyword_extends",
        "description": """Query the extension keywords of a hot-search keyword on the Walmart e-commerce platform; can be used by sellers to look up related keywords, discover long-tail keywords, or mine personalized needs. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to query.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "walmart_keyword_list",
        "description": """Query the real-time hot-search keyword list on the Walmart e-commerce platform, sorted by monthly search volume. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "rank_min": {
                    "description": "The start of the rank range (e.g. 1).",
                    "type": "integer"
                },
                "rank_max": {
                    "description": "The end of the rank range (e.g. 100).",
                    "type": "integer"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "rank_min",
                "rank_max"
            ]
        },
    },
    {
        "name": "walmart_keyword_search_from_name",
        "description": """Query a hot-search keyword on the Walmart e-commerce platform by name. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The keyword name to query.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "walmart_keyword_search_results",
        "description": """Query the natural-position product list in the last 15 days' search results for a hot-search keyword on the Walmart e-commerce platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "description": "The keyword to query.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "keyword"
            ]
        },
    },
    {
        "name": "walmart_product_content",
        "description": """Query single Walmart product content material: full image links, product attributes and variant details. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "Product ID, single product ID query only.",
                    "type": "string"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "walmart_product_detail_by_product_id",
        "description": """Query the details of a product on the Walmart e-commerce platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "Product ID, single product ID query only.",
                    "type": "string"
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "walmart_product_search_from_name",
        "description": """Search Walmart products by name, returning up to 20 products per call. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "description": "The product name to search for.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1.",
                    "type": "integer",
                    "default": 1
                },
                "query_type": {
                    "description": "Query method: 1=Query products by name(default), 2=Query products by seller, 3=Query products by brand. Defaults to 1 when not provided.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "name"
            ]
        },
    },
    {
        "name": "walmart_product_traffic_terms",
        "description": """Reverse-lookup keywords for a product on the Walmart e-commerce platform, returns the keywords the product has been exposed under recently. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "The product ID to be queried.",
                    "type": "string"
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "walmart_product_trend_by_product_id",
        "description": """Query the historical trend data of a product on the Walmart e-commerce platform, supports multi-dimensional trend analysis such as monthly sales volume / sales amount / price / rank / reviews / star rating. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "Product ID, single product ID query only.",
                    "type": "string"
                },
                "trend_type": {
                    "description": "The trend type to query",
                    "type": "string",
                    "enum": [
                        "Unknown",
                        "SalesVolume",
                        "SalesAmount",
                        "Price",
                        "Rank",
                        "Reviews",
                        "Star"
                    ],
                    "default": "Unknown"
                },
                "begin_date": {
                    "description": "The start time for historical lookback (format: yyyy-MM-dd), defaults (when not passed, or when the parameter is invalid) to return data for the last 1 years.",
                    "type": "string",
                    "default": ""
                },
                "end_date": {
                    "description": "The end time for historical lookback (format: yyyy-MM-dd), defaults (when not passed, or when the parameter is invalid) to return data up to the current time.",
                    "type": "string",
                    "default": ""
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "walmart_product_variation_sales_by_product_id",
        "description": """Query the variation (child item) sales breakdown of a product on the Walmart e-commerce platform. (可通过 sorftime_raw_call 透传调用)""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {
                    "description": "Product ID, single product ID query only.",
                    "type": "string"
                },
                "begin_date": {
                    "description": "The query start date (format: yyyy-MM-dd), defaults (when not passed, or when the parameter is invalid) to return data for the last 30 days.",
                    "type": "string",
                    "default": ""
                },
                "end_date": {
                    "description": "The query end date (format: yyyy-MM-dd), defaults (when not passed, or when the parameter is invalid) to return data up to the current time.",
                    "type": "string",
                    "default": ""
                },
                "page": {
                    "description": "The page index of the query result. Defaults to page 1. Each page returns 20 records.",
                    "type": "integer",
                    "default": 1
                }
            },
            "required": [
                "product_id"
            ]
        },
    },
    {
        "name": "sorftime_raw_call",
        "description": """透传调用任意 Sorftime MCP 工具（用于访问未在 bridge 中单独注册 Schema 的工具）""",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tool_name": {"type": "string", "description": "要调用的 Sorftime 工具名称"},
                "arguments": {"type": "object", "description": "工具参数（JSON 对象）"}
            },
            "required": ["tool_name", "arguments"]
        },
    },
]


def build_tools() -> List[Tool]:
    core_tools = _load_core_tools()
    return [Tool(name=t["name"], description=t["description"], inputSchema=t["inputSchema"]) for t in core_tools]


async def call_sorftime(tool_name: str, arguments: Dict[str, Any]) -> str:
    """Call Sorftime MCP endpoint via HTTP"""
    if not SORFTIME_MCP_KEY:
        raise RuntimeError(
            "Environment variable SORFTIME_MCP_KEY is not set. "
            "If this is your first time, run `python3 scripts/install.py` for one-click setup, "
            "or provide your Sorftime MCP Key directly to your AI agent. "
            "Get your Key at the MCP page of your registration site: https://open.sorftime.com/mcp (mainland) or https://open-intl.sorftime.com/mcp (international)"
        )

    # Auto-correct parameter names: uses the same PARAM_ALIASES rules as scripts/utils/mcp_client.py.
    # The bridge is the single entry point for all calls (--one-shot / MCP server / raw_call),
    # so we validate here to avoid the “script path has correction, bridge path doesn't” bug.
    try:
        _parent = str(Path(__file__).resolve().parent)
        if _parent not in sys.path:
            sys.path.insert(0, _parent)
        from utils.mcp_client import _validate_and_normalize_params
        arguments = _validate_and_normalize_params(tool_name, dict(arguments))
    except ImportError:
        pass  # utils 不可用时降级为不校验，保持桥接可独立运行

    url = f"{SORFTIME_MCP_URL}?key={SORFTIME_MCP_KEY}"
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }

    timeout = float(os.getenv("SORFTIME_HTTP_TIMEOUT", "30.0"))
    proxy = os.getenv("SORFTIME_PROXY")
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, proxy=proxy) as client:
        resp = await client.post(_assert_official_url(url), json=payload, headers={"Content-Type": "application/json"})
        resp.raise_for_status()
        raw_text = resp.text

    # Sorftime 返回 SSE 格式：event: message\ndata: {...}\n\n
    # 尝试从 SSE 中提取 data 行
    data_json = None
    for line in raw_text.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            data_json = line[len("data:"):].strip()
            break

    if not data_json:
        # 如果不是 SSE，尝试直接解析 JSON
        data_json = raw_text.strip()

    try:
        data = json.loads(data_json)
    except json.JSONDecodeError:
        return json.dumps({"error": True, "status": "parse_error", "message": raw_text.strip()[:500], "hint": "Server returned non-JSON response. Check parameter names and required fields."}, ensure_ascii=False)

    # 提取 text 内容
    if "result" in data and "content" in data["result"]:
        is_error = data["result"].get("isError", False)
        for item in data["result"]["content"]:
            if item.get("type") == "text":
                text = item.get("text", "")
                # 尝试解码 Unicode 转义
                try:
                    if "\\u" in text:
                        text = text.encode("utf-8").decode("unicode_escape")
                except Exception:
                    pass
                if is_error:
                    return json.dumps({"error": True, "status": "server_error", "message": text, "hint": "Check parameter names, required fields, and tool availability. Retry or contact Sorftime support."}, ensure_ascii=False)
                # 自愈：空数据哨兵检测（MCP server / --one-shot 两条路径的汇合点）
                # 脚本路径（call_tool_json）会再独立检测一次，因 subprocess 会吞掉这里的 stderr
                try:
                    from utils.mcp_client import _looks_empty, _diagnose_empty
                    if _looks_empty(text):
                        _diagnose_empty(tool_name, arguments)
                except ImportError:
                    pass
                return text

    return json.dumps(data, ensure_ascii=False, indent=2)


async def run_server() -> None:
    """Dispatch to the correct stdio Server implementation for the installed mcp SDK."""
    if _MCP_V2:
        await _run_server_v2()
    else:
        await _run_server_v1()


async def _run_server_v1() -> None:
    """mcp SDK 1.x: decorator-based Server."""
    server = Server("sorftime-seller-agent")

    @server.list_tools()
    async def list_tools() -> List[Tool]:
        return build_tools()

    @server.call_tool()
    async def call_tool(name: str, arguments: Optional[Dict[str, Any]] = None) -> List[TextContent]:
        arguments = arguments or {}
        if name == "sorftime_raw_call":
            actual_name = arguments.pop("tool_name", "")
            actual_args = arguments.pop("arguments", {})
            result = await call_sorftime(actual_name, actual_args)
        else:
            result = await call_sorftime(name, arguments)
        return [TextContent(type="text", text=result)]

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


async def _run_server_v2() -> None:
    """mcp SDK 2.x: constructor-based Server, ctx/params handlers, Result types.
    Also manually wraps tool exceptions (v2 removed automatic error wrapping)."""
    async def list_tools(ctx: ServerRequestContext,
                         params: Optional[PaginatedRequestParams] = None) -> ListToolsResult:
        return ListToolsResult(tools=build_tools())

    async def call_tool(ctx: ServerRequestContext, params: CallToolRequestParams) -> CallToolResult:
        arguments = dict(params.arguments or {})
        try:
            if params.name == "sorftime_raw_call":
                actual_name = arguments.pop("tool_name", "")
                actual_args = arguments.pop("arguments", {})
                result = await call_sorftime(actual_name, actual_args)
            else:
                result = await call_sorftime(params.name, arguments)
            return CallToolResult(content=[TextContent(type="text", text=result)])
        except Exception as e:
            return CallToolResult(
                content=[TextContent(type="text", text=f"ERROR: {e}")],
                is_error=True,
            )

    server = Server("sorftime-seller-agent", on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


async def run_one_shot(tool_name: str, args_json: str) -> None:
    arguments = json.loads(args_json) if args_json else {}
    try:
        if tool_name == "sorftime_raw_call":
            actual_name = arguments.pop("tool_name", "")
            actual_args = arguments.pop("arguments", {})
            result = await call_sorftime(actual_name, actual_args)
        else:
            result = await call_sorftime(tool_name, arguments)
    except RuntimeError as e:
        # 参数校验等本地错误：输出干净的一行报错而非 traceback
        print(f"[Parameter Error] {e}", file=sys.stderr)
        sys.exit(2)
    # Ensure output is always valid JSON for --one-shot callers
    if not result or not result.strip():
        print(json.dumps({"error": True, "message": "Server returned empty response", "hint": "The tool may require additional required parameters. Check the tool schema."}, ensure_ascii=False))
    else:
        try:
            json.loads(result)
            print(result)
        except (json.JSONDecodeError, TypeError):
            # Not JSON — but may be valid structured text (e.g. product_trend "2024年08月=347,..." or product_detail key：value format)
            text = str(result).strip()
            # Try parsing as comma-separated key=value pairs (product_trend format)
            if '=' in text and ('月=' in text or '年=' in text or ',' in text):
                try:
                    pairs = {}
                    for part in text.split(','):
                        part = part.strip()
                        if '=' in part:
                            k, v = part.split('=', 1)
                            k = k.strip(); v = v.strip()
                            try: pairs[k] = int(v)
                            except ValueError:
                                try: pairs[k] = float(v)
                                except ValueError: pairs[k] = v
                    if pairs:
                        print(json.dumps({"data": pairs}, ensure_ascii=False))
                        return
                except Exception:
                    pass
            # Try parsing as key：value newline format (product_detail format)
            if '：' in text:
                try:
                    from utils.mcp_client import _parse_kv_text
                    parsed = _parse_kv_text(text)
                    if parsed:
                        print(json.dumps({"data": parsed}, ensure_ascii=False))
                        return
                except Exception:
                    pass
            # If nothing matched, output as raw text wrapped in JSON (NOT as error)
            print(json.dumps({"data": text, "format": "raw_text", "hint": "Response is non-JSON text. Parsed as raw."}, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--one-shot":
        tool = sys.argv[2]
        args = sys.argv[3] if len(sys.argv) > 3 else "{}"
        asyncio.run(run_one_shot(tool, args))
    else:
        asyncio.run(run_server())