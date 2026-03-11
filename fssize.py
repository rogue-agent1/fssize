#!/usr/bin/env python3
"""fssize - Disk usage analyzer with treemap visualization.

Single-file, zero-dependency CLI.
"""

import sys
import argparse
import os


def human_size(b):
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if b < 1024:
            return f"{b:.1f}{unit}"
        b /= 1024
    return f"{b:.1f}PB"


def dir_size(path):
    total = 0
    try:
        for entry in os.scandir(path):
            try:
                if entry.is_file(follow_symlinks=False):
                    total += entry.stat(follow_symlinks=False).st_size
                elif entry.is_dir(follow_symlinks=False):
                    total += dir_size(entry.path)
            except (PermissionError, OSError):
                pass
    except (PermissionError, OSError):
        pass
    return total


def cmd_top(args):
    """Show largest items in directory."""
    path = args.path
    items = []
    try:
        for entry in os.scandir(path):
            try:
                if entry.is_file(follow_symlinks=False):
                    items.append((entry.stat().st_size, entry.name, "file"))
                elif entry.is_dir(follow_symlinks=False):
                    if entry.name in {".git", "node_modules", "__pycache__"}:
                        continue
                    size = dir_size(entry.path)
                    items.append((size, entry.name, "dir"))
            except (PermissionError, OSError):
                pass
    except (PermissionError, OSError):
        print(f"  Cannot access: {path}")
        return 1

    items.sort(reverse=True)
    total = sum(s for s, _, _ in items)
    max_size = items[0][0] if items else 1

    for size, name, typ in items[:args.count]:
        bar_len = int(size / max_size * 25) if max_size else 0
        bar = "█" * bar_len
        icon = "📁" if typ == "dir" else "📄"
        pct = size / total * 100 if total else 0
        print(f"  {icon} {human_size(size):>9s} {pct:5.1f}%  {bar}  {name}")

    print(f"\n  Total: {human_size(total)}")


def cmd_tree(args):
    """Show directory tree with sizes."""
    def _tree(path, prefix="", depth=0):
        if depth >= args.depth:
            return
        try:
            entries = sorted(os.scandir(path), key=lambda e: e.name)
        except (PermissionError, OSError):
            return
        dirs = [(e, dir_size(e.path)) for e in entries if e.is_dir(follow_symlinks=False)
                and e.name not in {".git", "node_modules", "__pycache__", ".venv"}]
        dirs.sort(key=lambda x: -x[1])
        for i, (entry, size) in enumerate(dirs[:args.count]):
            is_last = i == len(dirs[:args.count]) - 1
            connector = "└── " if is_last else "├── "
            print(f"  {prefix}{connector}{human_size(size):>9s}  {entry.name}/")
            next_prefix = prefix + ("    " if is_last else "│   ")
            _tree(entry.path, next_prefix, depth + 1)

    total = dir_size(args.path)
    print(f"  {human_size(total)}  {args.path}/")
    _tree(args.path)


def cmd_dupes(args):
    """Find large duplicate-sized files (potential dupes)."""
    sizes = {}
    for root, dirs, files in os.walk(args.path):
        dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "__pycache__"}]
        for f in files:
            fp = os.path.join(root, f)
            try:
                sz = os.path.getsize(fp)
                if sz >= args.min_size:
                    sizes.setdefault(sz, []).append(fp)
            except OSError:
                pass
    groups = [(sz, paths) for sz, paths in sizes.items() if len(paths) > 1]
    groups.sort(key=lambda x: -x[0])
    if not groups:
        print("  No duplicate-sized files found")
        return
    for sz, paths in groups[:20]:
        print(f"\n  {human_size(sz)} ({len(paths)} files):")
        for p in paths[:5]:
            print(f"    {p}")


def main():
    p = argparse.ArgumentParser(prog="fssize", description="Disk usage analyzer")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("top", aliases=["t"], help="Largest items")
    s.add_argument("path", nargs="?", default="."); s.add_argument("-n", "--count", type=int, default=15)
    s = sub.add_parser("tree", help="Size tree")
    s.add_argument("path", nargs="?", default="."); s.add_argument("-d", "--depth", type=int, default=3)
    s.add_argument("-n", "--count", type=int, default=10)
    s = sub.add_parser("dupes", help="Duplicate-sized files")
    s.add_argument("path", nargs="?", default="."); s.add_argument("-m", "--min-size", type=int, default=1024)
    args = p.parse_args()
    if not args.cmd: p.print_help(); return 1
    cmds = {"top": cmd_top, "t": cmd_top, "tree": cmd_tree, "dupes": cmd_dupes}
    return cmds[args.cmd](args) or 0


if __name__ == "__main__":
    sys.exit(main())
