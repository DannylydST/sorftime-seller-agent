#!/usr/bin/env python3
"""构建器：产出总技能（全平台版）根包 zip —— SkillHub / 官网 OSS 下载位专用。

为什么单独一个构建器：SkillHub 上传闸禁一切二进制文件（2026-12-09 再次实证：
workflow-flowchart-CN/EN.png 被拒）。根包此前靠手工打包，v5.2.6 的去二进制变体
没有进入任何构建路径，5.2.11+ 每次重打都带回旧图。本构建器把根包收文白名单
固化 + 零二进制断言（fail-closed），产物可直接上传。

用法:
  python3 build/build_root_package.py
  → build/dist/sorftime-seller-agent-<version>.zip（平铺结构，SKILL.md 在根）

白名单：
  根文档      CHANGELOG/CONTRIBUTING/GITHUB-MAINTENANCE/LICENSE/README/SECURITY/SKILL/SUPPORT/
              requirements.txt/test-scenarios.md
  config/     platforms.json
  references/ *.md, *.json（含 platforms/workflows/methodology-cards）
  scripts/    *.py, *.js, *.sh（含 utils/explorer）
排除：assets/ tests/ build/ .github/ .venv/ .git*/ __pycache__/.env*
"""
import hashlib
import re
import sys
import zipfile
from pathlib import Path

from build_packages import BINARY_EXTS

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "build" / "dist"

ROOT_FILES = ["CHANGELOG.md", "CONTRIBUTING.md", "GITHUB-MAINTENANCE.md", "LICENSE",
              "README.md", "SECURITY.md", "SKILL.md", "SUPPORT.md",
              "requirements.txt", "test-scenarios.md"]
REF_EXTS = {".md", ".json"}
SCRIPT_EXTS = {".py", ".js", ".sh"}


def get_version() -> str:
    m = re.search(r"^version:\s*([0-9.]+)", (ROOT / "SKILL.md").read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit("❌ SKILL.md 缺 version 字段")
    return m.group(1)


def collect() -> list[Path]:
    files: list[Path] = []
    for name in ROOT_FILES:
        p = ROOT / name
        if p.exists():
            files.append(p)
        else:
            print(f"[warn] 缺文件: {name}")
    files.append(ROOT / "config" / "platforms.json")
    for sub, exts in (("references", REF_EXTS), ("scripts", SCRIPT_EXTS)):
        for p in sorted((ROOT / sub).rglob("*")):
            if p.is_file() and p.suffix.lower() in exts and "__pycache__" not in p.parts:
                files.append(p)
    return files


def main() -> int:
    version = get_version()
    head = re.search(r"^## \[[^\]]+\] — v([0-9.]+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    if not head or head.group(1) != version:
        raise SystemExit(f"❌ 版本不一致：SKILL.md={version} / CHANGELOG 最新={head.group(1) if head else '无'}")

    files = collect()
    bad = [str(p.relative_to(ROOT)) for p in files if p.suffix.lower() in BINARY_EXTS]
    if bad:
        raise SystemExit(f"❌ 白名单混入二进制文件: {', '.join(bad)}")

    DIST.mkdir(parents=True, exist_ok=True)
    out = DIST / f"sorftime-seller-agent-{version}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT).as_posix())

    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        if "SKILL.md" not in names:
            raise SystemExit("❌ SKILL.md 不在 zip 根（SkillHub 要求平铺）")
        bins = [n for n in names if Path(n).suffix.lower() in BINARY_EXTS]
        if bins:
            raise SystemExit(f"❌ 产物含二进制文件: {', '.join(bins)}")

    digest = hashlib.sha256(out.read_bytes()).hexdigest()[:16]
    print(f"✅ {out.name} · v{version} · {len(names)} files · "
          f"{out.stat().st_size // 1024} KB · sha256:{digest} · 二进制 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
