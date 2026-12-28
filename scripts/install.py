#!/usr/bin/env python3
"""
Sorftime MCP Bridge — One-Click Installer
Auto-configures CC / OpenClaw environments
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
VENV_DIR = SKILL_DIR / ".venv"
BRIDGE_SCRIPT = SKILL_DIR / "scripts" / "sorftime_bridge.py"
HOME = Path.home()

ANTIGRAVITY_BASE_URL = "https://mcp.sorftime.com"
ANTIGRAVITY_PLATFORMS = ("root", "amazon", "walmart", "shopee", "tiktok",
                         "temu", "1688", "mercado", "social")

sys.path.insert(0, str(SKILL_DIR / "scripts"))
from utils.env_config import save_key
from utils.platform_utils import (
    get_venv_python,
    get_agent_config_dir,
    detect_all_agent_envs,
    get_antigravity_config_dir,
    detect_shell_rc,
)


def run(cmd: list, cwd=None) -> subprocess.CompletedProcess:
    # Security: argv-list invocation only (shell=False explicit, never a shell string);
    # callers build argv lists from package-internal constants.
    assert isinstance(cmd, list) and all(isinstance(a, str) for a in cmd)
    return subprocess.run(cmd, cwd=cwd, shell=False, capture_output=True, text=True)


def check_python():
    print("[1/8] Checking Python version...")
    result = run([sys.executable, "--version"])
    version_str = result.stdout.strip() or result.stderr.strip()
    print(f"    {version_str}")
    major, minor = sys.version_info.major, sys.version_info.minor
    if major < 3 or (major == 3 and minor < 10):
        print("    ❌ Python >= 3.10 required")
        print()
        print("    Installation guide:")
        if sys.platform == "darwin":
            print("    macOS: brew install python@3.12")
        elif sys.platform == "win32":
            print("    Windows: Visit https://python.org/downloads to install Python 3.12")
        else:
            print("    Linux: sudo apt install python3.12 or sudo dnf install python3.12")
        sys.exit(1)
    print("    ✅ Python version meets requirements")


def install_deps(upgrade: bool = False):
    print("[2/8] Installing dependencies...")
    if not VENV_DIR.exists():
        print("    Creating virtual environment...")
        run([sys.executable, "-m", "venv", str(VENV_DIR)])

    # 用 venv 解释器跑 -m pip，而非 Scripts/pip.exe：部分 Windows 环境里
    # pip.exe 启动器会静默退出（rc=1、无输出），python -m pip 稳定可用。
    python = get_venv_python()
    req_file = SKILL_DIR / "requirements.txt"
    install_cmd = [str(python), "-m", "pip", "install"]
    if upgrade:
        install_cmd.append("--force-reinstall")
    if req_file.exists():
        result = run(install_cmd + ["-r", str(req_file)])
    else:
        result = run(install_cmd + ["mcp", "httpx", "socksio", "pyyaml"])
    if result.returncode != 0:
        print(f"    ❌ Installation failed: {result.stderr}")
        sys.exit(1)
    print("    ✅ Dependencies installed from requirements.txt")


def detect_env() -> list[str]:
    print("[3/8] Detecting runtime environment...")
    envs = detect_all_agent_envs()
    print(f"    Detected environment(s): {', '.join(envs) if envs else 'unknown'}")
    return envs


def prompt_key(cli_key: str = "") -> str:
    print("[4/8] Checking API Key...")
    if cli_key:
        masked = cli_key[:4] + "****" + cli_key[-4:] if len(cli_key) > 8 else "****"
        print(f"    SORFTIME_MCP_KEY provided via --key={masked}")
        return cli_key

    key = os.getenv("SORFTIME_MCP_KEY", "")
    if key:
        masked = key[:4] + "****" + key[-4:] if len(key) > 8 else "****"
        print(f"    Detected SORFTIME_MCP_KEY env var={masked}")
        return key

    print("    ⚠️  SORFTIME_MCP_KEY environment variable not found")
    print("    注册入口（官方直营，两站任选）：")
    print("      大陆: https://open.sorftime.com  （手机号/微信扫码，人民币付费）")
    print("      国际: https://open-intl.sorftime.com/?tag=REFOTllWSVA~&utm_source=skill_mcp  （email/Google 注册，Quick Start 选 Stripe/PayPal 激活 500 积分 / 7 天）")
    print("    新客直链 500 积分 / 7 天（默认 200）；已注册用户在 Purchase Points 填 DANNYVIP 享包月 +20% / 年包 +10%；复制 Account-SK")
    key = input("    Enter your Sorftime MCP Key: ").strip()
    if not key:
        print("    ❌ Key cannot be empty")
        sys.exit(1)

    # Suggest writing to shell rc
    rc_file = detect_shell_rc()
    if rc_file:
        print(f"\n    Tip: Add the following to your {rc_file}:")
    else:
        print("\n    Tip: Add the following environment variable to your system config:")
    print(f'    export SORFTIME_MCP_KEY="{key}"')
    return key


def test_connection(key: str) -> dict:
    print("[5/8] Testing Sorftime connection...")
    python = get_venv_python()
    env = os.environ.copy()
    env["SORFTIME_MCP_KEY"] = key
    test_code = f"""
import asyncio, sys, os
sys.path.insert(0, {repr(str(SKILL_DIR / "scripts"))})
from sorftime_bridge import call_sorftime
async def main():
    try:
        r = await call_sorftime("get_time", {{}})
        print(r)
    except Exception as e:
        print(f"ERROR: {{e}}")
asyncio.run(main())
"""
    result = subprocess.run([str(python), "-c", test_code], capture_output=True, text=True, env=env, cwd=str(SKILL_DIR / "scripts"))
    if "ERROR" in result.stdout or result.returncode != 0:
        err = f"{result.stdout}{result.stderr}"
        print(f"    ❌ Connection test failed: {err}")
        return {"status": "error", "message": err.strip()}
    print(f"    ✅ Connection successful, response: {result.stdout.strip()}")
    return {"status": "ok", "response": result.stdout.strip()}


def gen_cc_config(key: str):
    print("\n[6/8] Claude Code config snippet (mcporter.json):")
    config = {
        "mcpServers": {
            "sorftime-seller-agent": {
                "command": str(get_venv_python()),
                "args": [str(BRIDGE_SCRIPT)],
                "env": {"SORFTIME_MCP_KEY": key},
            }
        }
    }
    print(json.dumps(config, indent=2, ensure_ascii=False))
    agent_cfg = get_agent_config_dir()
    if agent_cfg:
        mcporter_path = agent_cfg / "skills-installed" / "config" / "mcporter.json"
        mcp_path = agent_cfg / "mcp" / "mcp-config.json"
        print(f"\n    Merge into one of the following config files:")
        print(f"    - {mcporter_path}  (mcporter main config, recommended)")
        print(f"    - {mcp_path}  (Claude Code MCP config)")
    else:
        print("\n    No agent config directory detected. Manually add the above config to your MCP settings.")


def gen_openclaw_config(key: str):
    print("\n[7/8] OpenClaw config snippet (openclaw.json):")
    scripts_dir = SKILL_DIR / "scripts"
    config = {
        "skills": {"extraDirs": [str(SKILL_DIR)]},
        "agents": {
            "list": [
                {
                    "id": "default",
                    "exec": {
                        "safeBins": [
                            str(BRIDGE_SCRIPT),
                            str(scripts_dir / "router.py"),
                            str(scripts_dir / "picker.py"),
                            str(scripts_dir / "analyst.py"),
                            str(scripts_dir / "monitor.py"),
                            str(scripts_dir / "calculator.py"),
                            str(scripts_dir / "platform_router.py"),
                            str(scripts_dir / "persona.py"),
                            str(scripts_dir / "stage_formatter.py"),
                            str(scripts_dir / "explorer" / "content-capture.js"),
                        ],
                        "safeBinTrustedDirs": [
                            str(SKILL_DIR / "scripts"),
                            str(SKILL_DIR / "tests"),
                        ],
                        "safeBinProfiles": {},
                    },
                }
            ]
        },
    }
    print(json.dumps(config, indent=2, ensure_ascii=False))
    openclaw_cfg = get_agent_config_dir()
    if openclaw_cfg and (openclaw_cfg / "openclaw.json").exists():
        print(f"\n    Merge into: {openclaw_cfg / 'openclaw.json'}")
    else:
        print("\n    Merge into your OpenClaw config file (usually ~/.openclaw/openclaw.json)")


# ---------------------------------------------------------------------------
# Antigravity（Google）：~/.gemini/config/mcp_config.json
# 远程 Streamable HTTP 只认 "url"（"serverUrl" 亦可）；写 "httpUrl"/"baseUrl"/"/sse"
# 会被 agy mcp list 判成 stdio、运行时零工具加载。
# ---------------------------------------------------------------------------

def mask_key(key: str) -> str:
    """Key 回显掩码：只露前 4 后 4，短于 8 位全掩。"""
    if len(key) > 8:
        return f"{key[:4]}****{key[-4:]}"
    return "****"


def mask_url(url: str) -> str:
    return re.sub(r"(key=)([^&]+)", lambda m: m.group(1) + mask_key(m.group(2)), url)


def build_antigravity_url(key: str, platform: str = "root") -> str:
    suffix = "" if platform in ("", "root") else f"/{platform}"
    return f"{ANTIGRAVITY_BASE_URL}{suffix}?key={key}"


def antigravity_server_name(platform: str = "root", server_name: str = "") -> str:
    if server_name:
        return server_name
    return "sorftime" if platform in ("", "root") else f"sorftime-{platform}"


def gen_antigravity_config(key: str, platform: str = "root", server_name: str = "") -> dict:
    name = antigravity_server_name(platform, server_name)
    return {"mcpServers": {name: {"url": build_antigravity_url(key, platform)}}}


def write_antigravity_config(config: dict, config_dir: str | Path | None = None,
                             dry_run: bool = False) -> tuple[Path, Path | None]:
    """
    把 sorftime 服务安全合并进 Antigravity mcp_config.json：
    - 写入前备份原文件为 mcp_config.json.bak-<YYYYmmddHHMMSS>
    - 保留用户已有的其他 MCP server（hiveterm / nowledge-mem 等），不整文件覆盖
    - 只写 "url" 字段，绝不写 httpUrl / baseUrl / /sse
    - dry_run=True 只算路径不落盘（也不备份）
    返回 (配置文件路径, 备份路径或 None)。
    """
    cfg_dir = Path(config_dir) if config_dir else get_antigravity_config_dir()
    if cfg_dir is None:
        raise RuntimeError("未找到 Antigravity 配置目录（~/.gemini/config）")
    path = cfg_dir / "mcp_config.json"

    existing: dict = {}
    backup: Path | None = None
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise RuntimeError(f"现有 {path} 不是合法 JSON，已中止（未做任何修改）：{e}")
        if not isinstance(existing, dict):
            raise RuntimeError(f"现有 {path} 顶层不是 JSON 对象，已中止（未做任何修改）")
        if not dry_run:
            backup = path.with_name(f"mcp_config.json.bak-{datetime.now():%Y%m%d%H%M%S}")
            shutil.copy2(path, backup)

    servers = existing.get("mcpServers")
    if servers is None:
        servers = {}
    if not isinstance(servers, dict):
        raise RuntimeError(f"现有 {path} 的 mcpServers 不是 JSON 对象，已中止（未做任何修改）")
    for name, entry in config.get("mcpServers", {}).items():
        servers[name] = entry  # 只覆盖同名服务，其余原样保留
    existing["mcpServers"] = servers

    if not dry_run:
        cfg_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    return path, backup


def print_antigravity_config(key: str, platform: str = "root", server_name: str = "",
                             config_dir: str | Path | None = None,
                             write: bool = False, dry_run: bool = False) -> Path | None:
    """打印 Antigravity 配置片段（Key 掩码）与 agy mcp add 快捷命令；write=True 时安全写入。"""
    print("\n[8/8] Antigravity config (mcp_config.json):")
    name = antigravity_server_name(platform, server_name)
    url = build_antigravity_url(key, platform)

    masked = gen_antigravity_config(key, platform, server_name)
    for entry in masked["mcpServers"].values():
        entry["url"] = mask_url(entry["url"])
    print(json.dumps(masked, indent=2, ensure_ascii=False))
    print(f'\n    Quick add: agy mcp add {name} "{mask_url(url)}"')
    print("    Remote Streamable HTTP 只用 \"url\" 字段；不要写 httpUrl/baseUrl 或旧版 /sse。")
    print("    配置文件内的 Key 为明文（MCP 客户端需要），请勿分享；此处回显已掩码。")

    cfg_path = Path(config_dir) / "mcp_config.json" if config_dir else (
        get_antigravity_config_dir() / "mcp_config.json" if get_antigravity_config_dir() else None)
    if cfg_path:
        print(f"    Config file: {cfg_path}")

    if not write:
        print("    自动写入：python scripts/install.py --target antigravity --key <KEY>")
        return cfg_path
    config = gen_antigravity_config(key, platform, server_name)
    try:
        path, backup = write_antigravity_config(config, config_dir=config_dir, dry_run=dry_run)
    except RuntimeError as e:
        print(f"    ❌ {e}")
        return None
    if dry_run:
        print(f"    [dry-run] 未写入；目标：{path}")
    else:
        print(f"    ✅ 已合并写入 {path}")
        if backup:
            print(f"    原文件已备份：{backup}")
    return path


def resolve_targets(target: str, detected: list[str]) -> list[str]:
    """把 --target 解析成要输出/写入配置的环境列表；auto=按检测结果。"""
    if target == "auto":
        return detected
    if target == "all":
        return ["claude-code", "openclaw", "antigravity"]
    return [target]


def main():
    parser = argparse.ArgumentParser(description="Sorftime Seller Agent Installer")
    parser.add_argument("--key", type=str, default="", help="Provide Sorftime MCP Key directly, skip interactive input")
    parser.add_argument("--unattended", action="store_true", help="Unattended mode, output JSON results only")
    parser.add_argument("--skip-test", action="store_true", help="Skip connection test")
    parser.add_argument("--upgrade", action="store_true", help="Force reinstall dependencies (use after mcp 2.x upgrade, or when dependencies break)")
    parser.add_argument("--target", choices=["auto", "claude-code", "openclaw", "antigravity", "all"],
                        default="auto", help="Which agent env to configure (default: auto-detect)")
    parser.add_argument("--antigravity-platform", choices=list(ANTIGRAVITY_PLATFORMS), default="root",
                        help="Antigravity 端点：root=全平台兼容根端点，或指定平台端点")
    parser.add_argument("--antigravity-server-name", type=str, default="",
                        help="Antigravity 里的服务名（默认 sorftime 或 sorftime-<platform>）")
    parser.add_argument("--antigravity-config-dir", type=str, default="",
                        help="覆盖 Antigravity 配置目录（默认 ~/.gemini/config）")
    parser.add_argument("--dry-run", action="store_true", help="只生成/打印配置，不写入任何文件")
    args = parser.parse_args()

    if not args.unattended:
        print("=" * 60)
        print(" Sorftime MCP Bridge Installer")
        print("=" * 60)

    check_python()
    install_deps(args.upgrade)
    detected = detect_env()
    targets = resolve_targets(args.target, detected)
    key = prompt_key(args.key)

    # Auto-save to user-level config (NOT inside the skill directory)
    saved_path = save_key(key)
    if not args.unattended:
        print(f"    ✅ Key saved to user config ({saved_path})")

    test_result = {"status": "skipped"}
    if not args.skip_test:
        test_result = test_connection(key)
        if test_result["status"] == "error":
            if args.unattended:
                print(json.dumps({"status": "error", "key_saved": True, "test_passed": False, "message": test_result["message"]}, ensure_ascii=False))
            sys.exit(1)
    else:
        if not args.unattended:
            print("    ⏭️  Connection test skipped")

    antigravity_path = None
    ag_kwargs = dict(platform=args.antigravity_platform,
                     server_name=args.antigravity_server_name,
                     config_dir=args.antigravity_config_dir or None)

    if not args.unattended:
        if "claude-code" in targets:
            gen_cc_config(key)
        if "openclaw" in targets:
            gen_openclaw_config(key)

    # Antigravity：显式 --target antigravity/all 写盘；auto 检测到时交互确认（--unattended 下不写）
    if "antigravity" in targets:
        write = args.target in ("antigravity", "all") and (
            args.target == "antigravity" or "antigravity" in detected)
        if not write and not args.unattended:
            if "antigravity" in detected:
                hint = f"检测到 Antigravity（{get_antigravity_config_dir() or '~/.gemini/config'}）。"
            else:
                hint = "未检测到 Antigravity（配置将写入 ~/.gemini/config）。"
            try:
                ans = input(f"    {hint}现在把 sorftime 合并写入 mcp_config.json？（会先备份）[y/N] ").strip().lower()
            except EOFError:
                ans = ""
            write = ans in ("y", "yes")
        if args.unattended:
            if write and not args.dry_run:
                try:
                    config = gen_antigravity_config(key, args.antigravity_platform, args.antigravity_server_name)
                    antigravity_path, _ = write_antigravity_config(
                        config, config_dir=args.antigravity_config_dir or None)
                except RuntimeError as e:
                    print(json.dumps({"status": "error", "message": str(e), "key_saved": True,
                                      "test_passed": test_result.get("status") == "ok"}, ensure_ascii=False))
                    sys.exit(1)
            elif "antigravity" in detected:
                print(f"    ℹ️  Detected Antigravity; use --target antigravity to merge mcp_config.json.")
        else:
            antigravity_path = print_antigravity_config(
                key, write=write, dry_run=args.dry_run, **ag_kwargs)

    if not args.unattended:
        print("\n" + "=" * 60)
        print(" Sorftime Seller Agent Installation Complete!")
        print("=" * 60)
        print("\nNext steps:")
        print("1. Add SORFTIME_MCP_KEY to your shell profile and source it")
        print("2. Update mcporter.json / openclaw.json / Antigravity mcp_config.json with the config snippet above")
        print("3. Test in your agent: mcporter call sorftime-seller-agent get_time --json '{}'")
    else:
        print(json.dumps({
            "status": "ok",
            "key_saved": True,
            "test_passed": test_result.get("status") == "ok",
            "detected_envs": detected,
            "antigravity_config": str(antigravity_path) if antigravity_path else None,
        }, ensure_ascii=False))


if __name__ == "__main__":
    main()
