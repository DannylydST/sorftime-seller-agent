#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shift-Left linter for public overseas docs, README, llms.txt, maintenance guides, and gh-pages.

Stdlib-only (Python 3.10+). Optional Pillow check verifies Light-Background VI polarity
on rendered PNG cards (such as og-card.png) when Pillow is installed.

Checks:
  - OG-01: No tool-count vanity in prominent positions (titles/H1/H2/above-fold/About rules)
  - OG-02: Strict seller identity (do not call our seller customer "buyer")
  - OG-03: No blanket "Zero-PPC" absolutization without low/controlled-PPC long-tail nuance
  - OG-04: No self-deprecating context-window wording ("bloats", "hurts accuracy")
  - OG-05: 10-year top-seller playbooks (flag stale "9 years / 9yr")
  - OG-06: Generic internal-leak guard (private RFC1918 IPs, internal workspace paths/files)
  - OG-07: Funnel integrity (`twq('config','ronno')`, `Lead`, exact trailing `~` in `REFOTllWSVA~`,
           no stale direct `open-intl.sorftime.com` Homepage instruction in GITHUB-MAINTENANCE.md)
  - OG-09: Official ecosystem platform logos required on `index.html` when mentioning supported platforms
  - VI-01: Sorftime Light-Background VI check on `index.html` (and optional `og-card.png` luminance)
  - LANG-01: Pure-English check on `README.md` and `llms.txt` (zero unexpected CJK chars)

Exit 0 = PASS, Exit 2 = FAIL.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DETAILS_RE = re.compile(r"<details\b[\s\S]*?</details>", re.IGNORECASE)
HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")

OG01_BAD_RE = re.compile(
    r"(?:\b(?:147|167)\s*(?:MCP\s+tools?|CLI\s+APIs?|unique\s+API|tools?\s*·|multi-marketplace\s+e-commerce\s+endpoints)"
    r"|MCP\s+tools?\s*·\s*\d+\s*platform\s*endpoints"
    r"|<\s*th\s*>\s*Tools\s*<\s*/th\s*>)",
    re.IGNORECASE,
)
OG01_MAINT_VANITY_RE = re.compile(
    r"(?:Counts\s+in\s+description|\b(?:147|167)\s*(?:MCP\s+tools?|CLI\s+APIs?)|MCP\s+tools?\s*·\s*\d+\s*platform\s*endpoints)",
    re.IGNORECASE,
)
OG01_HTML_PROMINENT_RE = re.compile(
    r"(?:<title\b[^>]*>[\s\S]*?</title>"
    r"|<meta\b[^>]*(?:name\s*=\s*[\"']description[\"']|property\s*=\s*[\"']og:(?:title|description)[\"']|name\s*=\s*[\"']twitter:(?:title|description)[\"'])[^>]*>"
    r"|<h1\b[^>]*>[\s\S]*?</h1>"
    r"|<h2\b[^>]*>[\s\S]*?</h2>"
    r"|<th\b[^>]*>\s*Tools\s*</th>)",
    re.IGNORECASE,
)
OG01_BADGE_RE = re.compile(r"img\.shields\.io|badgen\.net", re.IGNORECASE)

OG02_PROSE_BUYER_RE = re.compile(
    r"\b(?:for|help|helps|helping|empower|empowers|give|gives|to|cross-border|amazon|ecommerce|e-commerce|marketplace|fba)\s+buyers?\b",
    re.IGNORECASE,
)
OG02_ANY_BUYER_RE = re.compile(r"\bbuyers?\b", re.IGNORECASE)
OG02_RULE_EXEMPT_RE = re.compile(
    r"(?:never\s+call|do\s+not\s+call|avoid\s+calling|instead\s+of\s+[\"']?buyer|buyer\s*[/／])",
    re.IGNORECASE,
)
OG02_API_ID_RE = re.compile(r"\bbuyer_(?:id|review|voice|info|name|account|profile|message|email)\b", re.IGNORECASE)

OG03_ZERO_PPC_RE = re.compile(r"\b(?:zero[- ]ppc|0[- ]ppc|without\s+(?:any\s+)?(?:ads|ppc))\b", re.IGNORECASE)
OG03_NUANCE_RE = re.compile(
    r"\b(?:low[- ]ppc|low,\s*controlled\s+ppc|controlled|long[- ]tail|niche|edge\s+case|most\s+sellers|most\s+launches|near-zero)\b",
    re.IGNORECASE,
)
OG03_EXEMPT_RE = re.compile(r"(?:never\s+(?:claim|say)\s+blanket|do\s+not\s+claim\s+blanket|no\s+blanket|card-01-zero-ppc)", re.IGNORECASE)

OG04_SELF_DEP_RE = re.compile(
    r"(?:\bbloats?\b.{0,40}\bcontext\b|\bhurts?\s+(?:tool\s+)?(?:selection|accuracy)\b)",
    re.IGNORECASE,
)
OG05_NINE_YR_RE = re.compile(r"\b9[\s-]*(?:yr|yrs|year|years)\b", re.IGNORECASE)

# Generic internal-leak markers ONLY (never commit real internal names or public server IPs here)
OG06_GENERIC_LEAK_RE = re.compile(
    r"(?:wb_release_main|STORE-PROFILES\.md|skills-master"
    r"|\b(?:10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.\d{1,3}\.\d{1,3}\b"
    r"|C:[\\/]Users[\\/][A-Za-z0-9._-]+|D:[\\/]Sorftime\s+FDE)",
    re.IGNORECASE,
)

OG07_ENCODED_TILDE_RE = re.compile(r"REFOTllWSVA%7E", re.IGNORECASE)
OG07_MISSING_TILDE_RE = re.compile(r"REFOTllWSVA(?!~|%7E)")
OG07_TILDE_EXEMPT_RE = re.compile(r"(?:missing|without|drop|strip|omit|trailing|never|forbidden|preserve|exact)", re.IGNORECASE)
OG07_MAINT_DIRECT_HOME_RE = re.compile(r"(?:Website/Homepage|Homepage\s*\|).*https://open-intl\.sorftime\.com", re.IGNORECASE)
OG07_MAINT_DIRECT_EXEMPT_RE = re.compile(
    r"(?:never|do\s+not|forbidden|deprecated|instead\s+of|bypass|do\s+not\s+point|gh-pages|dannylydst\.github\.io)",
    re.IGNORECASE,
)
OG07_TWQ_CONFIG_RE = re.compile(r"twq\s*\(\s*[\"']config[\"']\s*,\s*[\"']ronno[\"']", re.IGNORECASE)
OG07_TWQ_LEAD_RE = re.compile(r"twq\s*\(\s*[\"']track[\"']\s*,\s*[\"']Lead[\"']", re.IGNORECASE)
OVERSEAS_HINT_RE = re.compile(r"(?:dannylydst\.github\.io|open-intl\.sorftime\.com|REFOTllWSVA)", re.IGNORECASE)

VI_DARK_OPT_IN_RE = re.compile(r"BRAND-VI-DARK-APPROVED\s*\([^)]+\)")
VI_DARK_CANVAS_RE = re.compile(r"(?:#080f1d|#070d1a|#0b1426|#060b16|#0c172c|#10203d)", re.IGNORECASE)

OG09_PLATFORM_MENTION_RE = re.compile(
    r"\b(?:Amazon|Walmart|TikTok|TEMU|Shopee|1688|Mercado|Reddit|Quora|Claude|Cursor|Codex|MCP)\b",
    re.IGNORECASE,
)
OG09_LOGO_EVIDENCE_RE = re.compile(
    r"(?:platform-logos?|plat-logo|assets/logos/|data:image/svg\+xml|logo-strip)",
    re.IGNORECASE,
)
OG09_NA_EXEMPT_RE = re.compile(r"PLATFORM-LOGO-NA\s*\([^)]+\)")
SCRIPT_TAG_RE = re.compile(r"<script\b[\s\S]*?</script>", re.IGNORECASE)
STYLE_TAG_RE = re.compile(r"<style\b[\s\S]*?</style>", re.IGNORECASE)

TARGET_FILES = ("README.md", "llms.txt", "GITHUB-MAINTENANCE.md", "index.html")


def _mask_block(pattern: re.Pattern[str], text: str) -> str:
    return pattern.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def _line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, max(0, idx)) + 1


def lint_text(text: str, rel: str, name_lower: str) -> list[str]:
    errs: list[str] = []
    lines = text.splitlines()

    def add(code: str, ln: int, msg: str) -> None:
        errs.append(f"[{code}] {rel}:{max(1, ln)} {msg}")

    # OG-06: Generic internal leak guard (zero exemptions)
    for m in OG06_GENERIC_LEAK_RE.finditer(text):
        add("OG-06", _line_of(text, m.start()), f"internal path/IP marker leaked: {m.group(0)!r}")

    # OG-07: Funnel & attribution integrity
    for m in OG07_ENCODED_TILDE_RE.finditer(text):
        ln = _line_of(text, m.start())
        if not OG07_TILDE_EXEMPT_RE.search(lines[ln - 1]):
            add("OG-07", ln, "encoded REFOTllWSVA%7E breaks attribution (keep literal trailing ~)")
    for m in OG07_MISSING_TILDE_RE.finditer(text):
        ln = _line_of(text, m.start())
        if not OG07_TILDE_EXEMPT_RE.search(lines[ln - 1]):
            add("OG-07", ln, "REFOTllWSVA missing trailing ~ (must be tag=REFOTllWSVA~)")

    if name_lower == "index.html" and OVERSEAS_HINT_RE.search(text):
        if not OG07_TWQ_CONFIG_RE.search(text):
            add("OG-07", 1, "gh-pages index.html missing X Pixel twq('config','ronno')")
        if not OG07_TWQ_LEAD_RE.search(text):
            add("OG-07", 1, "gh-pages index.html missing conversion event twq('track','Lead',...)")
        if not VI_DARK_OPT_IN_RE.search(text) and VI_DARK_CANVAS_RE.search(text):
            m = VI_DARK_CANVAS_RE.search(text)
            add("VI-01", _line_of(text, m.start()), f"dark canvas color {m.group(0)!r} violates Sorftime Light VI")
        if not OG09_NA_EXEMPT_RE.search(text):
            visible = STYLE_TAG_RE.sub("", SCRIPT_TAG_RE.sub("", _mask_block(HTML_COMMENT_RE, text)))
            if OG09_PLATFORM_MENTION_RE.search(visible) and not OG09_LOGO_EVIDENCE_RE.search(text):
                add("OG-09", 1, "index.html mentions supported platforms without official platform logos (add assets/logos/* or PLATFORM-LOGO-NA(<reason>))")

    if name_lower == "github-maintenance.md":
        for i, lt in enumerate(lines, 1):
            if OG07_MAINT_DIRECT_HOME_RE.search(lt) and not OG07_MAINT_DIRECT_EXEMPT_RE.search(lt):
                add("OG-07", i, "GITHUB-MAINTENANCE.md directs Homepage straight to open-intl.sorftime.com (use gh-pages)")
            if OG01_MAINT_VANITY_RE.search(lt) and not re.search(r"(?:never|do\s+not|forbidden|avoid|remove|no\s+longer|don't)", lt, re.IGNORECASE):
                add("OG-01", i, f"GITHUB-MAINTENANCE.md promotes tool counts: {lt.strip()[:90]}")

    no_details = _mask_block(DETAILS_RE, text)
    nd_lines = no_details.splitlines()
    no_comments = _mask_block(HTML_COMMENT_RE, text)

    # OG-01: Prominent tool-count vanity
    if name_lower == "index.html":
        nd_nc = _mask_block(HTML_COMMENT_RE, no_details)
        for m in OG01_HTML_PROMINENT_RE.finditer(nd_nc):
            if OG01_BAD_RE.search(m.group(0)):
                add("OG-01", _line_of(nd_nc, m.start()), "prominent HTML title/meta/heading/header highlights tool counts")
    elif name_lower in ("readme.md", "llms.txt"):
        for i, lt in enumerate(nd_lines, 1):
            prominent = i <= 35 or lt.lstrip().startswith(("#", ">")) or bool(OG01_BADGE_RE.search(lt))
            if prominent and OG01_BAD_RE.search(lt):
                if not re.search(r"(?:neutral|footnote|parameter|context\s+window)", lt, re.IGNORECASE):
                    add("OG-01", i, f"prominent README/llms.txt line highlights tool counts: {lt.strip()[:90]}")

    # OG-02: Strict seller identity
    cleaned = OG02_API_ID_RE.sub("", no_comments)
    buyer_re = OG02_ANY_BUYER_RE if name_lower == "index.html" else OG02_PROSE_BUYER_RE
    for m in buyer_re.finditer(cleaned):
        ln = _line_of(cleaned, m.start())
        if not OG02_RULE_EXEMPT_RE.search(lines[ln - 1]):
            add("OG-02", ln, f"customer called {m.group(0)!r} (use seller; shoppers for end-consumers)")

    # OG-03: Zero-PPC requires nuance
    for m in OG03_ZERO_PPC_RE.finditer(no_comments):
        ln = _line_of(no_comments, m.start())
        if OG03_EXEMPT_RE.search(lines[ln - 1]):
            continue
        win = "\n".join(lines[max(0, ln - 16) : min(len(lines), ln + 15)])
        if not OG03_NUANCE_RE.search(win):
            add("OG-03", ln, f"blanket zero-PPC claim {m.group(0)!r} lacks low/controlled-PPC long-tail nuance")

    # OG-04: No self-deprecating context-window tone
    for m in OG04_SELF_DEP_RE.finditer(no_comments):
        ln = _line_of(no_comments, m.start())
        if not re.search(r"(?:avoid|never\s+say|don't\s+say)", lines[ln - 1], re.IGNORECASE):
            add("OG-04", ln, f"self-deprecating context-window phrase: {m.group(0)!r}")

    # OG-05: Stale 9 years
    for m in OG05_NINE_YR_RE.finditer(no_comments):
        ln = _line_of(no_comments, m.start())
        if not re.search(r"(?:stale|instead\s+of|replace|old|upgraded\s+from)", lines[ln - 1], re.IGNORECASE):
            add("OG-05", ln, f"stale experience figure {m.group(0)!r} (use 10 years)")

    # LANG-01: Pure English on README.md and llms.txt
    if name_lower in ("readme.md", "llms.txt"):
        for i, lt in enumerate(lines, 1):
            if CJK_RE.search(lt):
                add("LANG-01", i, f"unexpected CJK text in English public file: {lt.strip()[:80]}")

    return errs


def check_og_card_image(path: Path) -> list[str]:
    try:
        from PIL import Image
    except ImportError:
        return []
    if not path.is_file():
        return []
    img = Image.open(path).convert("RGB")
    w, h = img.size
    sw, sh = max(1, min(w, 200)), max(1, min(h, 200))
    small = img.resize((sw, sh))
    px = list(small.getdata())
    bw_y, bw_x = max(1, int(sh * 0.04)), max(1, int(sw * 0.04))
    border = []
    bright = 0
    for idx, (r, g, b) in enumerate(px):
        y, x = divmod(idx, sw)
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        if luma >= 200.0:
            bright += 1
        if y < bw_y or y >= sh - bw_y or x < bw_x or x >= sw - bw_x:
            border.append(luma)
    bmean = sum(border) / max(1, len(border))
    bratio = bright / max(1, len(px))
    if bmean < 195.0 or bratio < 0.40:
        return [f"[VI-01] {path.name}:1 dark image polarity (border_luma={bmean:.1f}, bright_ratio={bratio:.2f}) violates Light VI"]
    return []


def run_lint(root: Path, files: list[Path] | None = None) -> list[str]:
    targets = files if files is not None else [root / name for name in TARGET_FILES if (root / name).is_file()]
    errs: list[str] = []
    for p in targets:
        if not p.is_file():
            continue
        try:
            rel = p.resolve().relative_to(root.resolve()).as_posix()
        except Exception:
            rel = p.name
        if p.suffix.lower() == ".png":
            errs.extend(check_og_card_image(p))
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        errs.extend(lint_text(text, rel, p.name.lower()))
    if files is None and (root / "og-card.png").is_file():
        errs.extend(check_og_card_image(root / "og-card.png"))
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Shift-Left public surface linter")
    ap.add_argument("--root", default=".", help="Repository root directory")
    ap.add_argument("--files", nargs="*", default=None, help="Explicit files to lint")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    files = [Path(f) for f in args.files] if args.files is not None else None
    errs = run_lint(root, files)
    if errs:
        for e in errs:
            print(e)
        print(f"lint_public_surfaces: FAIL ({len(errs)} violation(s))")
        return 2
    print("lint_public_surfaces: PASS (0 violations)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
