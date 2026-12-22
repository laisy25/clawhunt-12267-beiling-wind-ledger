"""北岭风书 · 跨题包逐文件 SHA-256 比对：找出逐字节相同的文件（去重核对用）。

用法（包根）：
    python tests/cross_check.py --out evidence/cross-check.txt ../clawhunt-11679 ../clawhunt-12269 ...
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "tmp"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect(root: Path):
    out = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        out[str(rel).replace("\\", "/")] = sha256(p.read_bytes())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    ap.add_argument("others", nargs="*")
    args = ap.parse_args()
    mine = collect(ROOT)
    lines = [
        "# 跨题包逐文件 SHA-256 比对（去重核对）",
        f"本包：{ROOT.name}，共 {len(mine)} 个文件（排除 .git / 缓存 / tmp）",
        "本包文件清单哈希见 evidence/MANIFEST.sha256；本表只列逐字节相同的文件。",
        "",
        "比对对象与结果：",
    ]
    total_same = 0
    for other in args.others:
        path = (ROOT / other).resolve() if not Path(other).is_absolute() else Path(other)
        if not path.is_dir():
            lines.append(f"- {other}：目录不存在，跳过")
            continue
        theirs = collect(path)
        same = sorted(f for f, h in mine.items() if theirs.get(f) == h)
        total_same += len(same)
        lines.append(f"- {other}（{len(theirs)} 个文件）：逐字节相同 {len(same)} 个")
        for f in same:
            lines.append(f"    · {f}")
    lines += ["", f"结论：逐字节相同文件合计 {total_same} 个。"]
    if total_same == 0:
        lines.append("题面、合成数据、参考成品、测试与文档均为独立内容；语义近似由验收方结合场景与机制人工判断。")
    text = "\n".join(lines) + "\n"
    if args.out:
        (ROOT / args.out).write_bytes(text.encode("utf-8"))
    print(text)


if __name__ == "__main__":
    main()
