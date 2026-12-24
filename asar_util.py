"""
Pure-Python Electron ASAR reader, patcher, and writer (zero external dependencies).
Supports preserving unpacked entries, symlinks, executable flags, and recomputing
SHA-256 block integrity hashes used by modern Electron builds.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import struct
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

BLOCK_SIZE = 4 * 1024 * 1024  # 4 MiB, Electron's default ASAR integrity block size


class AsarError(Exception):
    """Raised when an ASAR archive is invalid or cannot be processed."""


def _align4(n: int) -> int:
    return (n + 3) & ~3


def _compute_integrity(data: bytes, block_size: int = BLOCK_SIZE) -> Dict[str, Any]:
    full_hash = hashlib.sha256(data).hexdigest()
    blocks: List[str] = []
    if len(data) == 0:
        blocks.append(hashlib.sha256(b"").hexdigest())
    else:
        for i in range(0, len(data), block_size):
            blocks.append(hashlib.sha256(data[i : i + block_size]).hexdigest())
    return {
        "algorithm": "SHA256",
        "hash": full_hash,
        "blockSize": block_size,
        "blocks": blocks,
    }


def read_asar_header(asar_path: Path) -> Tuple[Dict[str, Any], int]:
    """
    Read the ASAR JSON header and return (header_dict, data_base_offset).
    """
    with open(asar_path, "rb") as f:
        prefix = f.read(16)
        if len(prefix) < 16:
            raise AsarError("文件过小，不是有效的 ASAR 归档。")

        size_field_len, header_size, header_payload_len, str_len = struct.unpack(
            "<IIII", prefix
        )
        if size_field_len != 4:
            raise AsarError(f"不支持的 ASAR 头部格式 (size_field_len={size_field_len})。")
        if str_len > header_payload_len or header_size < header_payload_len:
            raise AsarError("ASAR 头部长度校验失败，文件可能已损坏。")

        header_bytes = f.read(str_len)
        if len(header_bytes) != str_len:
            raise AsarError("无法完整读取 ASAR 头部 JSON。")

        try:
            header = json.loads(header_bytes.decode("utf-8"))
        except Exception as exc:
            raise AsarError(f"解析 ASAR 头部 JSON 失败: {exc}") from exc

        data_offset = 8 + header_size
        return header, data_offset


def _iter_files(
    node: Dict[str, Any], prefix: str = ""
) -> Iterable[Tuple[str, Dict[str, Any]]]:
    files = node.get("files")
    if not isinstance(files, dict):
        return
    for name, entry in files.items():
        rel = f"{prefix}/{name}" if prefix else name
        if "files" in entry:
            yield from _iter_files(entry, rel)
        else:
            yield rel, entry


def list_asar_files(asar_path: Path) -> List[Tuple[str, Dict[str, Any]]]:
    header, _ = read_asar_header(asar_path)
    return list(_iter_files(header))


def read_file_from_asar(asar_path: Path, rel_path: str) -> bytes:
    """Read a single packed file from an ASAR archive by POSIX-style relative path."""
    header, data_offset = read_asar_header(asar_path)
    parts = [p for p in rel_path.replace("\\", "/").split("/") if p]
    node = header
    for part in parts:
        files = node.get("files")
        if not isinstance(files, dict) or part not in files:
            raise FileNotFoundError(f"ASAR 中未找到文件: {rel_path}")
        node = files[part]

    if "files" in node:
        raise IsADirectoryError(f"目标是目录而非文件: {rel_path}")
    if node.get("unpacked"):
        unpacked_path = Path(str(asar_path) + ".unpacked") / Path(*parts)
        return unpacked_path.read_bytes()

    offset = int(node["offset"])
    size = int(node["size"])
    with open(asar_path, "rb") as f:
        f.seek(data_offset + offset)
        return f.read(size)


def _set_nested_entry(
    header: Dict[str, Any], rel_path: str, entry: Dict[str, Any]
) -> None:
    parts = [p for p in rel_path.replace("\\", "/").split("/") if p]
    if not parts:
        raise ValueError("rel_path 不能为空")
    node = header
    for part in parts[:-1]:
        files = node.setdefault("files", {})
        if part not in files or "files" not in files[part]:
            files[part] = {"files": {}}
        node = files[part]
    node.setdefault("files", {})[parts[-1]] = entry


def _detect_uses_integrity(header: Dict[str, Any]) -> bool:
    for _, entry in _iter_files(header):
        if "integrity" in entry:
            return True
    return False


def repack_asar_with_replacements(
    src_asar: Path,
    dst_asar: Path,
    replacements: Dict[str, bytes],
) -> None:
    """
    Create a new ASAR file at `dst_asar` based on `src_asar`, replacing or adding
    any files specified in `replacements` (keys are POSIX relative paths).
    All untouched packed files are streamed directly from `src_asar`.
    """
    norm_replacements = {
        k.replace("\\", "/").lstrip("/"): v for k, v in replacements.items()
    }

    old_header, old_data_offset = read_asar_header(src_asar)
    uses_integrity = _detect_uses_integrity(old_header)
    new_header = copy.deepcopy(old_header)

    # Ensure newly added files exist in the header tree before walking
    existing_paths = {p for p, _ in _iter_files(new_header)}
    for rel_path in norm_replacements:
        if rel_path not in existing_paths:
            _set_nested_entry(new_header, rel_path, {"size": 0, "offset": "0"})

    # Collect ordered write plan and update offsets/sizes/integrity in new_header
    write_plan: List[Tuple[str, Any]] = []  # ("bytes", data) or ("slice", (offset, size))
    current_offset = 0

    for rel_path, entry in _iter_files(new_header):
        if entry.get("unpacked") or "link" in entry:
            continue

        if rel_path in norm_replacements:
            data = norm_replacements[rel_path]
            entry["size"] = len(data)
            entry["offset"] = str(current_offset)
            if uses_integrity or "integrity" in entry:
                block_size = entry.get("integrity", {}).get("blockSize", BLOCK_SIZE)
                entry["integrity"] = _compute_integrity(data, block_size=block_size)
            write_plan.append(("bytes", data))
            current_offset += len(data)
        else:
            old_offset = int(entry["offset"])
            old_size = int(entry["size"])
            entry["offset"] = str(current_offset)
            write_plan.append(("slice", (old_offset, old_size)))
            current_offset += old_size

    # Encode ASAR Pickle header
    header_json = json.dumps(
        new_header, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    str_len = len(header_json)
    padded_str_len = _align4(str_len)
    padding = b"\x00" * (padded_str_len - str_len)

    header_payload_len = 4 + padded_str_len
    header_size = 4 + header_payload_len

    prefix = struct.pack("<IIII", 4, header_size, header_payload_len, str_len)

    tmp_dst = dst_asar.with_suffix(dst_asar.suffix + ".tmp")
    chunk_size = 1024 * 1024  # 1 MiB streaming buffer

    try:
        with open(src_asar, "rb") as fin, open(tmp_dst, "wb") as fout:
            fout.write(prefix)
            fout.write(header_json)
            fout.write(padding)

            for kind, payload in write_plan:
                if kind == "bytes":
                    fout.write(payload)
                else:
                    old_off, size = payload
                    fin.seek(old_data_offset + old_off)
                    remaining = size
                    while remaining > 0:
                        buf = fin.read(min(chunk_size, remaining))
                        if not buf:
                            raise AsarError("读取原 ASAR 数据时意外到达文件末尾。")
                        fout.write(buf)
                        remaining -= len(buf)

        os.replace(tmp_dst, dst_asar)
    except Exception:
        if tmp_dst.exists():
            try:
                tmp_dst.unlink()
            except OSError:
                pass
        raise


def build_asar_from_dict(
    dst_asar: Path, files: Dict[str, bytes], with_integrity: bool = True
) -> None:
    """Helper to build a fresh ASAR archive from a dict of {rel_path: bytes} (used for tests)."""
    header: Dict[str, Any] = {"files": {}}
    ordered_data: List[bytes] = []
    offset = 0

    for rel_path, data in files.items():
        entry: Dict[str, Any] = {"size": len(data), "offset": str(offset)}
        if with_integrity:
            entry["integrity"] = _compute_integrity(data)
        _set_nested_entry(header, rel_path, entry)
        ordered_data.append(data)
        offset += len(data)

    header_json = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    str_len = len(header_json)
    padded_str_len = _align4(str_len)
    padding = b"\x00" * (padded_str_len - str_len)
    header_payload_len = 4 + padded_str_len
    header_size = 4 + header_payload_len
    prefix = struct.pack("<IIII", 4, header_size, header_payload_len, str_len)

    with open(dst_asar, "wb") as fout:
        fout.write(prefix)
        fout.write(header_json)
        fout.write(padding)
        for data in ordered_data:
            fout.write(data)
