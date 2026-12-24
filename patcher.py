#!/usr/bin/env python3
"""
Antigravity App (Windows) 简体中文汉化补丁工具
零外部依赖（仅使用 Python 3 标准库），支持：
- 自动检测 Antigravity App 安装路径
- 自动备份原版 app.asar（智能识别官方更新，不覆盖有效原版备份）
- 注入非破坏性 DOM 汉化脚本（保留代码/终端/对话隔离，支持 Ctrl+Alt+L 实时切换）
- 一键还原原版
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from asar_util import (
    AsarError,
    _compute_integrity,
    list_asar_files,
    read_asar_header,
    read_file_from_asar,
    repack_asar_with_replacements,
)

SCRIPT_DIR = Path(__file__).resolve().parent
DICT_PATH = SCRIPT_DIR / "dict.json"
MARKET_PATH = SCRIPT_DIR / "marketplace.json"
INJECT_TEMPLATE_PATH = SCRIPT_DIR / "i18n_inject.js"

INJECT_FILENAME = "antigravity-i18n-zh.js"
PATCH_MARKER = "<!-- antigravity-zh-patch -->"
PRELOAD = "dist/preload.js"
UPDATER = "dist/updater.js"
PRELOAD_START = b"\n;/* antigravity-zh-patch:start */\n"
PRELOAD_END = b"\n/* antigravity-zh-patch:end */\n"
BACKUP_SUFFIX = ".bak"


def is_antigravity_running() -> bool:
    """Check whether Antigravity.exe is currently running on Windows."""
    if os.name != "nt":
        return False
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq Antigravity.exe", "/NH"],
            text=True,
            encoding="utf-8",
            errors="ignore",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return "antigravity.exe" in out.lower()
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("无法检查 Antigravity 进程，已停止写入。") from exc


def _exe_version(exe: Path) -> str:
    """Read Windows version resources without launching the selected executable."""
    import ctypes as ct
    version = ct.windll.version
    size = version.GetFileVersionInfoSizeW(str(exe), None)
    if not 0 < size <= 8*1024*1024:
        return ''
    data = ct.create_string_buffer(size)
    if not version.GetFileVersionInfoW(str(exe), 0, size, data):
        return ''
    value, length = ct.c_void_p(), ct.c_uint()
    def query(key):
        return version.VerQueryValueW(data, key, ct.byref(value), ct.byref(length)) and value.value
    if not query(r'\VarFileInfo\Translation') or length.value < 4:
        return ''
    lang, page = (ct.c_ushort*2).from_address(value.value)
    def field(name):
        key = f'\\StringFileInfo\\{lang:04x}{page:04x}\\{name}'
        return ct.wstring_at(value.value, length.value).rstrip('\0') if query(key) else ''
    if field('ProductName') != 'Antigravity' or field('CompanyName') not in ('Google','Google LLC'):
        return ''
    return field('ProductVersion')


def installation_version(path: Path) -> str:
    """Return the matching client version, or an empty string for an unsafe target."""
    try:
        exe = path.parent.parent / 'Antigravity.exe'
        if (path.name.lower() != 'app.asar' or path.parent.name.lower() != 'resources'
                or not path.is_file() or not exe.is_file() or path.is_symlink()
                or exe.is_symlink() or path.parent.is_symlink() or path.parent.is_junction()):
            return ''
        version = _exe_version(exe)
        if not version:
            return ''
        _,base = read_asar_header(path)
        available = path.stat().st_size-base
        entries = {name:entry for name,entry in list_asar_files(path)
                   if not entry.get('unpacked') and 'link' not in entry}
        if any(int(e['offset']) < 0 or e['size'] < 0 or int(e['offset'])+e['size'] > available
               for e in entries.values()):
            return ''
        if not 0 < entries['package.json']['size'] <= 1024*1024:
            return ''
        package = json.loads(read_file_from_asar(path,'package.json'))
        app_version = package['version']
        main = package['main'].removeprefix('./')
        if (package['name'] != 'antigravity' or package.get('productName','Antigravity') != 'Antigravity'
                or not re.fullmatch(r'\d+\.\d+\.\d+',app_version)
                or version not in (app_version,app_version+'.0') or not entries[main]['size']
                or not find_targets(path)):
            return ''
        return app_version
    except (OSError, ValueError, TypeError, KeyError, AttributeError, AsarError, RecursionError, OverflowError):
        return ''


def _install_roots():
    local = os.environ.get('LOCALAPPDATA')
    profile = os.environ.get('USERPROFILE')
    for base in (local, Path(profile)/'AppData/Local' if profile else None):
        if base:
            for prefix in ('Programs', 'Google', '', 'Programs/Google'):
                yield Path(base)/prefix/'Antigravity'
    for key in ('ProgramFiles','ProgramW6432','ProgramFiles(x86)'):
        if os.environ.get(key):
            for prefix in ('', 'Google'):
                yield Path(os.environ[key])/prefix/'Antigravity'
    if os.name == 'nt':
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
            for key,name in [(r'Software\Microsoft\Windows\CurrentVersion\App Paths\Antigravity.exe',''),
                             (r'Software\Microsoft\Windows\CurrentVersion\Uninstall\Antigravity','InstallLocation')]:
                try:
                    with winreg.OpenKey(hive,key) as handle:
                        value = winreg.QueryValueEx(handle,name)[0]
                    if isinstance(value,str) and value:
                        root = Path(os.path.expandvars(value.strip('"')))
                        if root.is_absolute() and not root.drive.startswith('\\\\'):
                            yield root.parent if not name else root
                except OSError:
                    continue


def _candidates(root: Path):
    if root.name.lower() == 'resources':
        yield root/'app.asar'
    yield root/'resources/app.asar'
    try:
        yield from root.glob('app-*/resources/app.asar')
    except OSError:
        return


def _valid_paths(roots):
    result = []
    seen = set()
    for root in dict.fromkeys(roots):
        for path in _candidates(root):
            if path not in seen and installation_version(path):
                seen.add(path)
                if not any(path.samefile(other) for other in result):
                    result.append(path)
    return result


def find_antigravity_asars() -> List[Path]:
    return _valid_paths(_install_roots())


def resolve_asar_path(user_input: str) -> Optional[Path]:
    cleaned = user_input.strip().strip('"').strip("'")
    if not cleaned:
        return None
    p = Path(os.path.expandvars(cleaned)).absolute()
    if p.is_dir():
        matches = _valid_paths([p])
        return matches[0] if len(matches)==1 else None
    if p.name.lower() == 'antigravity.exe' and p.is_file() and not p.is_symlink():
        p = p.parent/'resources/app.asar'
    return p if installation_version(p) else None


def build_runtime_js(dict_path: Path = DICT_PATH, template_path: Path = INJECT_TEMPLATE_PATH,
                     language: str = "zh-CN") -> bytes:
    """Embed dict.json into i18n_inject.js and return UTF-8 bytes."""
    dict_data = json.loads(dict_path.read_text(encoding="utf-8"))
    market = {}
    for card in json.loads(MARKET_PATH.read_text(encoding="utf-8")):
        key = " ".join(card["en"].split())
        if not key or not card["zh"].strip() or market.setdefault(key, card["zh"]) != card["zh"]:
            raise ValueError(f"插件市场简介为空或译文冲突：{card['id']}")
    dict_data["marketplace"] = market
    from languages import NAMES, read_pack, coverage
    if language not in NAMES:
        raise ValueError("Unsupported language")
    dict_data["defaultLanguage"] = language
    dict_data["languages"] = NAMES
    dict_data["packs"] = {code: read_pack(code) for code in NAMES if code not in ("en", "zh-CN")}
    dict_data["coverage"] = coverage(dict_data,dict_data["packs"])
    dict_data["coverageLabel"] = read_pack("zh-CN").get("Fixed UI strings","Fixed UI strings")
    dict_data["exact"] = {key:v for key,v in dict_data["exact"].items() if v.strip()}
    template = template_path.read_text(encoding="utf-8")
    placeholder = "/*__DICT_PLACEHOLDER__*/ { exact: {}, patterns: [] }"
    if placeholder not in template:
        raise RuntimeError("i18n_inject.js 模板缺少词典占位符。")
    embedded = json.dumps(dict_data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    js_code = template.replace(placeholder, embedded, 1)
    return js_code.encode("utf-8")


def find_target_html_files(asar_path: Path) -> List[str]:
    """Find renderer HTML entrypoints inside app.asar (excluding node_modules/tests)."""
    entries = list_asar_files(asar_path)
    html_files: List[str] = []
    for rel_path, entry in entries:
        if entry.get("unpacked") or "link" in entry:
            continue
        low = rel_path.lower()
        if not low.endswith(".html"):
            continue
        parts = low.split("/")
        if any(skip in parts for skip in ("node_modules", "test", "tests", "__tests__", "docs")):
            continue
        html_files.append(rel_path)
    return html_files


def find_targets(asar_path: Path) -> List[str]:
    html = find_target_html_files(asar_path)
    if html:
        return html
    packed = {path for path, entry in list_asar_files(asar_path)
              if not entry.get("unpacked") and "link" not in entry}
    # Only the Hub preload, never guest, capture or prompt scripts.
    if {PRELOAD, "dist/utils.js", "package.json"} <= packed:
        package = json.loads(read_file_from_asar(asar_path, "package.json"))
        utils = read_file_from_asar(asar_path, "dist/utils.js")
        if (package.get("name") == "antigravity"
                and package.get("main") == "dist/main.js"
                and re.search(rb"""preload:\s*[\w.]+\.join\(__dirname,\s*['"]preload\.js['"]\)""", utils)):
            return [PRELOAD]
    return []


def is_asar_patched(asar_path: Path) -> Tuple[bool, List[str]]:
    targets = find_targets(asar_path)
    for rel in targets:
        marker = PRELOAD_START if rel == PRELOAD else PATCH_MARKER.encode()
        if marker in read_file_from_asar(asar_path, rel):
            return True, targets
    return False, targets


def _inject_preload(source: bytes, runtime: bytes) -> bytes:
    if PRELOAD_START in source or PRELOAD_END in source:
        if (source.count(PRELOAD_START) != 1 or source.count(PRELOAD_END) != 1
                or not source.endswith(PRELOAD_END)):
            raise AsarError("预加载脚本的汉化标记异常，请先还原原版。")
        source = source.split(PRELOAD_START, 1)[0]
    return (source + PRELOAD_START + b"if (window === window.top) {\n"
            + runtime + b"\n}" + PRELOAD_END)


def _inject_script_tag(html_text: str) -> str:
    tag = f'{PATCH_MARKER}<script src="./{INJECT_FILENAME}" defer></script>'
    # Remove any previous injection first
    html_text = re.sub(
        re.escape(PATCH_MARKER) + r'<script[^>]*src="\./' + re.escape(INJECT_FILENAME) + r'"[^>]*></script>\s*',
        "",
        html_text,
    )
    if re.search(r"</head>", html_text, flags=re.IGNORECASE):
        return re.sub(r"</head>", f"  {tag}\n</head>", html_text, count=1, flags=re.IGNORECASE)
    if re.search(r"</body>", html_text, flags=re.IGNORECASE):
        return re.sub(r"</body>", f"  {tag}\n</body>", html_text, count=1, flags=re.IGNORECASE)
    return html_text + "\n" + tag + "\n"


def _translate_update_dialog(source: bytes) -> bytes:
    # Match only the native dialog strings, never the updater's menu state enum.
    dialog = re.compile(
        rb"(title: )'Check for Updates'(,\s*message: )'No updates available'"
    )
    return dialog.sub(
        lambda m: m[1] + "'检查更新'".encode() + m[2] + "'当前已是最新版本'".encode(),
        source, count=1,
    )


def _digest(path: Path) -> bytes:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.digest()


def _atomic_copy(source: Path, dest: Path, expected: bytes, previous: Optional[bytes]) -> None:
    """Never truncate the live archive or the last backup on a failed copy."""
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=dest.name + ".",
                                     suffix=".tmp", delete=False) as tmp:
        stage = Path(tmp.name)
    try:
        with source.open("rb") as src, stage.open("wb") as out:
            shutil.copyfileobj(src, out)
            out.flush()
            os.fsync(out.fileno())
        if _digest(stage) != expected or _digest(source) != expected:
            raise AsarError("复制校验失败，原文件未替换。")
        if dest.is_symlink() or (_digest(dest) if dest.exists() else None) != previous:
            raise AsarError("目标文件已改变，已停止替换。")
        os.replace(stage, dest)
    finally:
        if stage.exists():
            stage.unlink()


def _validate_original(original: Path, current: Path, targets: List[str]) -> None:
    """Verify packed files and allow only the changes produced by this patcher."""
    if original.is_symlink() or not targets or is_asar_patched(original) != (False, targets):
        raise AsarError("备份不是匹配的原版，已停止操作。")
    _, base = read_asar_header(original)
    _, live_base = read_asar_header(current)
    entries = dict(list_asar_files(original))
    live = dict(list_asar_files(current))
    added = {posixpath.join(posixpath.dirname(t), INJECT_FILENAME)
             for t in targets if t != PRELOAD}
    if set(entries) & added or set(live) != set(entries) | (added if original != current else set()):
        raise AsarError("文件列表不匹配，可能是不同版本的备份。")
    length = original.stat().st_size - base
    spans = []
    with original.open("rb") as src, current.open("rb") as dst:
        for name, entry in entries.items():
            other = live[name]
            if entry.get("unpacked") or "link" in entry:
                if entry != other:
                    raise AsarError(f"外部文件信息不匹配：{name}")
                continue
            offset, size = int(entry["offset"]), int(entry["size"])
            if offset < 0 or size < 0 or offset + size > length:
                raise AsarError(f"原版文件不完整：{name}")
            if size:
                spans.append((offset, offset + size))
            src.seek(base + offset)
            data = src.read(size)
            integrity = entry.get("integrity")
            if len(data) != size:
                raise AsarError(f"无法完整读取原版文件：{name}")
            if integrity is not None:
                block_size = integrity.get("blockSize")
                if (not isinstance(block_size, int) or block_size <= 0 or
                        integrity != _compute_integrity(data, block_size)):
                    raise AsarError(f"原版文件校验失败：{name}")
            elif other.get("integrity") is not None and name not in targets and name != UPDATER:
                raise AsarError(f"原版文件校验失败：{name}")
            if original == current:
                continue
            dst.seek(live_base + int(other["offset"]))
            actual = dst.read(int(other["size"]))
            if name == PRELOAD and name in targets:
                matches = actual.startswith(data + PRELOAD_START) and actual.endswith(PRELOAD_END)
            elif name in targets:
                matches = actual == _inject_script_tag(data.decode("utf-8", errors="replace")).encode()
            elif name == UPDATER and PRELOAD in targets:
                matches = actual in (data, _translate_update_dialog(data))
            else:
                matches = actual == data
            if not matches:
                raise AsarError(f"备份与当前版本不匹配：{name}，已停止操作。")
    end = 0
    for start, stop in sorted(spans):
        if start != end:
            raise AsarError("原版归档存在重叠或缺失的数据。")
        end = stop
    if end != length:
        raise AsarError("原版归档长度异常，已停止操作。")


def patch_asar(
    asar_path: Path,
    dict_path: Path = DICT_PATH,
    template_path: Path = INJECT_TEMPLATE_PATH,
    force_ignore_running: bool = False,
    language: str = "zh-CN",
) -> Dict[str, object]:
    """
    Safely back up and patch `asar_path` with Chinese localization.
    Returns a summary dictionary.
    """
    if not asar_path.is_file():
        raise FileNotFoundError(f"找不到文件: {asar_path}")

    if not force_ignore_running and is_antigravity_running():
        raise RuntimeError(
            "检测到 Antigravity.exe 正在运行！请先完全退出 Antigravity App（包括系统托盘图标），然后再执行汉化。"
        )

    backup_path = Path(str(asar_path) + BACKUP_SUFFIX)
    already_patched, targets = is_asar_patched(asar_path)

    if not targets:
        raise AsarError("未识别到 HTML 或受支持的 Antigravity 主窗口预加载脚本，请检查客户端版本和路径。")

    # 智能备份：
    # - 如果当前 app.asar 未汉化，说明是原版或刚刚官方更新过，刷新备份为当前原版
    # - 如果当前 app.asar 已汉化且存在备份，则以备份作为源文件重新打补丁（方便更新词典）
    runtime_js_bytes = build_runtime_js(dict_path=dict_path, template_path=template_path, language=language)
    if not already_patched:
        if PRELOAD in targets and PRELOAD_END in read_file_from_asar(asar_path, PRELOAD):
            raise AsarError("汉化标记不完整，已保留原版备份。")
        digest = _digest(asar_path)
        _validate_original(asar_path, asar_path, targets)
        _atomic_copy(asar_path, backup_path, digest,
                     _digest(backup_path) if backup_path.exists() else None)
        source_asar = backup_path
        backup_action = "已创建/更新原版备份"
    else:
        if backup_path.is_file():
            _validate_original(backup_path, asar_path, targets)
            source_asar = backup_path
            backup_action = "使用已有原版备份重新生成"
        else:
            raise FileNotFoundError("已汉化但缺少原版备份，请恢复同版本备份后再更新。")

    replacements: Dict[str, bytes] = {}
    if source_asar != asar_path and find_targets(source_asar) != targets:
        raise AsarError("备份与当前客户端的界面入口不匹配，已停止汉化。")
    for rel_html in targets:
        if rel_html == PRELOAD:
            replacements[PRELOAD] = _inject_preload(
                read_file_from_asar(source_asar, PRELOAD), runtime_js_bytes
            )
            entry = dict(list_asar_files(source_asar)).get(UPDATER)
            if entry and not entry.get("unpacked") and "link" not in entry:
                original = read_file_from_asar(source_asar, UPDATER)
                translated = _translate_update_dialog(original) if language == "zh-CN" else original
                if translated != original:
                    replacements[UPDATER] = translated
            continue
        raw_html = read_file_from_asar(source_asar, rel_html).decode("utf-8", errors="replace")
        new_html = _inject_script_tag(raw_html)
        replacements[rel_html] = new_html.encode("utf-8")

        html_dir = posixpath.dirname(rel_html)
        js_rel = posixpath.join(html_dir, INJECT_FILENAME) if html_dir else INJECT_FILENAME
        replacements[js_rel] = runtime_js_bytes

    repack_asar_with_replacements(source_asar, asar_path, replacements)

    return {
        "asar_path": str(asar_path),
        "backup_path": str(backup_path),
        "backup_action": backup_action,
        "patched_htmls": targets,
        "js_size": len(runtime_js_bytes),
    }


def restore_asar(asar_path: Path, force_ignore_running: bool = False) -> Path:
    """Restore original app.asar from app.asar.bak."""
    if not force_ignore_running and is_antigravity_running():
        raise RuntimeError(
            "检测到 Antigravity.exe 正在运行！请先完全退出 Antigravity App，然后再执行还原。"
        )
    backup_path = Path(str(asar_path) + BACKUP_SUFFIX)
    if not backup_path.is_file():
        raise FileNotFoundError(f"未找到备份文件: {backup_path}")
    previous = _digest(asar_path)
    expected = _digest(backup_path)
    patched, targets = is_asar_patched(asar_path)
    if not patched and previous != expected:
        raise AsarError("当前文件未检测到汉化标记，拒绝用不同的备份覆盖。")
    _validate_original(backup_path, asar_path if patched else backup_path, targets)
    if previous != expected:
        _atomic_copy(backup_path, asar_path, expected, previous)
    if _digest(asar_path) != expected:
        raise AsarError("还原后的文件与备份不一致，请检查磁盘或其他写入程序。")
    return backup_path


def prompt_select_asar() -> Path:
    found = find_antigravity_asars()
    if found:
        print("已检测到以下 Antigravity 安装路径：")
        for idx, p in enumerate(found, 1):
            print(f"  [{idx}] {p}")
        ans = input("输入序号或粘贴路径（仅一项时可回车）：").strip()
        if not ans and len(found)==1:
            return found[0]
        if ans.isdigit() and 1 <= int(ans) <= len(found):
            return found[int(ans) - 1]
        resolved = resolve_asar_path(ans)
        if resolved:
            return resolved
        raise FileNotFoundError(f"无效选择或路径: {ans}")

    print("未在默认目录自动检测到 Antigravity App。")
    print("提示：可右键桌面 Antigravity 快捷方式 -> 打开文件所在的位置，然后将该文件夹或 resources\\app.asar 拖入此窗口。")
    ans = input("请输入 Antigravity 安装目录或 app.asar 路径：").strip()
    resolved = resolve_asar_path(ans)
    if resolved:
        return resolved
    raise FileNotFoundError(f"无法在该路径下找到 app.asar: {ans}")


def print_terms_warning(language):
    content = json.loads((Path(__file__).parent / 'about.json').read_text(encoding='utf-8'))
    text=content[language]
    print(text['official'], 'https://antigravity.google/download/',text['warning'],
          'https://antigravity.google/terms/',text['risk'],sep='\n',file=sys.stderr)


def interactive_menu(asar_override: Optional[Path] = None, language: str = "zh-CN") -> int:
    print("=" * 56)
    print(f"   Antigravity Lang · Windows 多语言补丁 · {language}")
    print("=" * 56)
    print("说明：")
    print("  1. 执行汉化或还原前，请先【完全退出】Antigravity App。")
    print("  2. Ctrl + Alt + K 选择语言，Ctrl + Alt + L 在所选语言与英文间切换。")
    print("  3. 修改同目录 dict.json 后重新执行汉化即可更新词条。")
    print("-" * 56)

    try:
        asar_path = asar_override if asar_override else prompt_select_asar()
    except Exception as exc:
        print(f"\n[错误] {exc}")
        return 1

    while True:
        if not installation_version(asar_path):
            print("客户端位置或版本已变化，请重新选择。")
            return 1
        patched, htmls = is_asar_patched(asar_path)
        backup_exists = Path(str(asar_path) + BACKUP_SUFFIX).is_file()
        status_str = "已汉化" if patched else "原版英文"
        print(f"\n当前目标：{asar_path}")
        print(f"当前状态：{status_str} | 备份文件：{'存在' if backup_exists else '无'} | 检测到界面入口：{len(htmls)} 个")
        print("\n请选择操作：")
        print("  [1] 安装或更新语言补丁")
        print("  [2] 一键还原原版英文")
        print("  [3] 查看检测到的界面入口列表")
        print("  [0] 退出")

        choice = input("\n请输入选项 [0-3]：").strip()
        if choice == "0":
            return 0
        elif choice == "1":
            try:
                print_terms_warning(language)
                if input("确认已获授权并继续？[y/N] ").strip().lower() != "y":
                    continue
                res = patch_asar(asar_path,language=language)
                print("\n[成功] 汉化完成！")
                print(f"  - 备份状态：{res['backup_action']} ({res['backup_path']})")
                print(f"  - 已注入入口：{', '.join(res['patched_htmls'])}")
                print("  - 现在可以重新启动 Antigravity App，按 Ctrl+Alt+L 可随时切换中英文。")
            except Exception as exc:
                print(f"\n[失败] {exc}")
        elif choice == "2":
            try:
                bak = restore_asar(asar_path)
                print(f"\n[成功] 已从备份还原原版 app.asar：{bak}")
            except Exception as exc:
                print(f"\n[失败] {exc}")
        elif choice == "3":
            print("\n检测到的界面入口：")
            for h in htmls:
                print(f"  - {h}")
        else:
            print("无效选项，请重新输入。")


def main(argv: Optional[List[str]] = None) -> int:
    from languages import NAMES
    parser = argparse.ArgumentParser(description="Antigravity Lang · 多语言补丁工具")
    parser.add_argument("--language", choices=NAMES,default="zh-CN",help="初始语言（patch）")
    parser.add_argument(
        "action",
        nargs="?",
        choices=["patch", "restore", "status"],
        help="执行的操作（省略则进入交互式菜单）",
    )
    parser.add_argument("--asar", type=str, help="手动指定 app.asar 或安装目录路径")
    parser.add_argument("--force", action="store_true", help="忽略运行中进程检查")
    parser.add_argument("--authorized", action="store_true", help="仅已获运行时修改授权并知悉风险时用于 patch")
    args = parser.parse_args(argv)

    asar_override: Optional[Path] = None
    if args.asar:
        asar_override = resolve_asar_path(args.asar)
        if not asar_override:
            print(f"[错误] 无法在指定路径找到 app.asar: {args.asar}", file=sys.stderr)
            return 1

    if not args.action:
        return interactive_menu(asar_override=asar_override,language=args.language)

    if not asar_override:
        found = find_antigravity_asars()
        if not found:
            print("[错误] 未自动检测到 Antigravity 安装路径，请使用 --asar 指定路径。", file=sys.stderr)
            return 1
        if len(found)!=1:
            print("检测到多个客户端，请用 --asar 选择具体路径。", *found,sep="\n",file=sys.stderr)
            return 1
        asar_override = found[0]

    try:
        if args.action == "status":
            patched, htmls = is_asar_patched(asar_override)
            backup_exists = Path(str(asar_override) + BACKUP_SUFFIX).is_file()
            print(f"路径: {asar_override}")
            print(f"状态: {'已汉化' if patched else '原版'}")
            print(f"备份: {'存在' if backup_exists else '无'}")
            print(f"入口: {', '.join(htmls)}")
            return 0
        elif args.action == "patch":
            print_terms_warning(args.language)
            if not args.authorized:
                print("未确认运行时修改授权，已取消。仅获授权后可指定 --authorized。",file=sys.stderr)
                return 1
            res = patch_asar(asar_override, force_ignore_running=args.force,language=args.language)
            print(f"[成功] 汉化完成：{res['asar_path']} (注入 {len(res['patched_htmls'])} 个入口)")
            return 0
        elif args.action == "restore":
            bak = restore_asar(asar_override, force_ignore_running=args.force)
            print(f"[成功] 已从 {bak} 还原原版。")
            return 0
    except Exception as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
