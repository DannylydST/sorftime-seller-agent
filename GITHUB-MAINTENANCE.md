# GitHub Maintenance & Shift-Left Release Checklist

> Run through this checklist before every release or public doc edit.
> Automated enforcement runs in CI via `python scripts/lint_public_surfaces.py` and `python tests/full_gate.py --skip-live --skip-e2e`.

---

## Distribution Packages (SkillHub / OSS / platform zips)

| Artifact | Command | Rule |
|----------|---------|------|
| Root package (SkillHub / OSS `sorftime-mcp.zip`) | `python build/build_root_package.py` | Flat zip, `SKILL.md` at root, **zero binaries** |
| Platform packages + manifest | `python build/build_packages.py` | Same zero-binary rule, enforced fail-closed by `assert_no_binaries()` |
| Platform zips `sorftime-<platform>-<ver>.zip` | zip each `build/dist/sorftime-<platform>/` dir | Flat structure, same rule |

Never hand-pack the skill directory: the whitelist and zero-binary assertion live in the builders.

---

## 0. Four-Target Branch Sync (every release — run `scripts/sync_github.sh`)

| Target | Rule |
|--------|------|
| `origin/channel` | Release branch — every release commit lands here first |
| `origin/main` | Default public mirror of `channel` (keep identical SHA) |
| `cn/channel` | China mirror repo (`sorftime-seller-agent-cn`) — same commits |
| `cn/main` | Default branch of the China mirror — same commits |

Verify after push that all four remote tips point to the exact same commit SHA via `bash scripts/sync_github.sh` (or `git ls-remote`).

---

## 1. Shift-Left Positioning & Public Surface Gate

Run `python scripts/lint_public_surfaces.py` before pushing `README.md`, `llms.txt`, `GITHUB-MAINTENANCE.md`, or `gh-pages/index.html`.

| Rule | Requirement |
|------|-------------|
| **Outcome-First (No Tool-Count Vanity)** | Never put tool counts in titles, H1/H2, About descriptions, badges, or above-the-fold Hero blocks. Lead with seller pain points, real-store proof (**10 years** of top-seller playbooks), multi-platform coverage, 160+ data dimensions, and 22 proprietary methodologies. Keep tool counts strictly inside collapsed `<details>` or technical reference tables. |
| **Seller Identity** | Our customers are **sellers** (and seller engineers). Never call our customer a "buyer"; use **shoppers** for end-consumers in review/return examples. |
| **Honest PPC Nuance** | Never claim blanket "Zero-PPC". State clearly that most launches still run **low, controlled PPC** on organic-heavy niches, while true near-zero/zero-PPC occurs only in select long-tail pockets. |
| **Neutral Context-Window Footnote** | Note calmly that mounting per-platform endpoints keeps AI context windows clean. Avoid overly self-deprecating wording. |
| **10-Year Experience** | Keep active operator experience at **10 years** (never leave stale `9 years` references). |
| **Confidentiality Red-Line** | Zero internal store names, private seller IDs, internal IPs, database table IDs, private ASINs, internal SOP paths, or fabricated revenue figures in any public file. |
| **Periodic Multi-Platform Probe** | Before each release, run `scripts/probe_endpoints.py` to verify live supported marketplaces (do not assume a static list). |
| **Pure English Public Surfaces** | `README.md`, `llms.txt`, and Wiki pages remain pure English (except functional 1688 certification labels where needed). |

---

## 2. Repo Metadata, Funnel & Attribution (`gh-pages`)

| Check | Rule |
|-------|------|
| Description | Max **350 chars**. Lead with 10-year active seller playbooks, rival SP ads, price gaps, and patent/return risk screening. Never lead with tool counts. |
| Topics / Tags | Max **20**. Keep seller/AI-agent discovery keywords crisp and non-overlapping. |
| Homepage URL | Point to `https://dannylydst.github.io/sorftime-seller-agent/?utm_source=github_mcp_about` (with X Pixel `ronno`, `Lead` event, and UTM passthrough). Do **not** point Homepage directly to `open-intl.sorftime.com`. |
| Referral Attribution Tag | Always preserve the exact literal trailing tilde: `tag=REFOTllWSVA~` (never URL-encode to `%7E` and never strip `~`). |
| `llms.txt` Parity | Keep root `llms.txt` and `gh-pages/llms.txt` aligned with `README.md` positioning (no tool-count vanity in the opening summary). |

---

## 3. Visual QA Gate (Light VI + Dual-Stage Live-Host Audit)

| Stage | Requirement |
|-------|-------------|
| **Brand Polarity (Light VI)** | All banners, OG cards (`og-card.png`), posters, and `gh-pages/index.html` use Sorftime's light-background VI (`#F5F7FA` / `#FFFFFF` base, `#2E5A8C` / `#3E97D4` brand blue, original color logo). Dark canvases require explicit written approval (`BRAND-VI-DARK-APPROVED(...)`). |
| **Stage 1 — Local Render Check** | Verify rendered PNG polarity (`border_luma >= 195`, `bright_ratio >= 0.40`) and text alignment before uploading. |
| **Stage 2 — Live-Host Check** | After publishing to X, GitHub Pages, or directories, reload the live `https://` page and inspect desktop + mobile viewports plus a 1:1 crop checking all four edges (`top`, `bottom`, `left`, `right`) for zero clipping or avatar overlap. |

---

## 4. README.md Structure & Pre-Push Verification

- Keep the **above-the-fold hero** focused on winning-seller curiosity hooks, active store proof, and clear outcomes — place dated changelog / What's New **below** the core value proposition (fold older releases in `<details>`).
- Cross-link new methodologies across Wiki (`_Sidebar.md`, `Home.md`, `Glossary.md`, `Exclusive-Methodology.md`, `Methodology-Overview.md`).
- Run before every push:

```bash
python scripts/lint_public_surfaces.py
python tests/full_gate.py --skip-live --skip-e2e
git status
```
