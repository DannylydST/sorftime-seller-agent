# Support

## Free Trial

新账号免费体验：大陆站 [open.sorftime.com](https://open.sorftime.com)（手机号/微信注册，人民币）；国际站 [open-intl.sorftime.com（500 积分专属直链）](https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=skill_mcp)（email/Google 注册，Quick Start 选 Stripe 或 PayPal 激活即领 **500 积分 / 7 天**，为默认 200 积分的 2.5 倍）。已注册国际站用户可在 Buy Integral（Purchase Points）填码 **`DANNYVIP`**：`$29.9/mo` 包月送 `+5,000/月`（`+20%`），1 年期直购包（`$29.9+`）送 `+10%`（不含 `$9.9` 首单特惠包）。用量按积分计费、API / CLI / MCP 各通道通用（原 Request 计量端点 1 Request = 5 积分）。

## Documentation

- **[SKILL.md](SKILL.md)** — Full skill reference: tools, parameters, gotchas, workflows
- **[README.md](README.md)** — Quick start, use cases, platform coverage
- **[CHANGELOG.md](CHANGELOG.md)** — Version history
- **[references/](references/)** — Methodology cards, tool matrix, seed data

## Getting Help

- **GitHub Issues** — Bug reports and feature requests
- **X (Twitter)** — [@Sorftime](https://x.com)
- **Email** — service@sorftime.com

## FAQ

**Q: Why am I getting "SORFTIME_MCP_KEY not set"?**
Run `python3 scripts/install.py` to configure your key, or set the environment variable manually.

**Q: A tool returns "No relevant data"?**
Check parameter names first — the same concept uses different parameter names across tools (e.g., `amz_site` vs `keyword_support_site` vs `site`). See [SKILL.md § Parameter Traps](SKILL.md).

**Q: How do I sync to the latest tools?**
Run `python3 tests/auto_sync.py` to pull server schema updates.

**Q: Can I use this without an AI agent?**
Yes — all scripts work standalone: `python3 scripts/picker.py --keyword "yoga mat"`.
