"""Repository scanner — reads a target repo and builds structured context."""

from __future__ import annotations

import os
from pathlib import Path

from config import ANALYZABLE_EXTENSIONS, SKIP_DIRS


def scan_repo(repo_path: str, max_file_size: int = 500_000) -> dict:
    """Scan a repository and return file tree, contents, and stats."""
    root = Path(repo_path).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Repository path not found: {repo_path}")

    tree: list[str] = []
    files: dict[str, dict] = {}
    total_lines = 0
    languages: dict[str, int] = {}

    for dirpath, dirnames, filenames in os.walk(root):
        # Prune skipped directories in-place
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]

        for fname in sorted(filenames):
            full = Path(dirpath) / fname
            rel = str(full.relative_to(root))
            ext = full.suffix.lower()

            tree.append(rel)

            if ext not in ANALYZABLE_EXTENSIONS and fname not in ANALYZABLE_EXTENSIONS:
                continue

            try:
                size = full.stat().st_size
                if size > max_file_size:
                    files[rel] = {
                        "content": f"[FILE TOO LARGE: {size:,} bytes]",
                        "size": size,
                        "lines": 0,
                        "language": ext,
                    }
                    continue

                content = full.read_text(errors="replace")
                line_count = content.count("\n") + 1
                total_lines += line_count

                lang = ext.lstrip(".")
                languages[lang] = languages.get(lang, 0) + line_count

                files[rel] = {
                    "content": content,
                    "size": size,
                    "lines": line_count,
                    "language": lang,
                }
            except (OSError, UnicodeDecodeError):
                continue

    return {
        "root": str(root),
        "tree": tree,
        "files": files,
        "total_files": len(tree),
        "analyzable_files": len(files),
        "total_lines": total_lines,
        "languages": languages,
    }


def build_tree_string(tree: list[str]) -> str:
    """Build an indented tree representation."""
    lines: list[str] = []
    for path in sorted(tree):
        depth = path.count(os.sep)
        indent = "  " * depth
        lines.append(f"{indent}{os.path.basename(path)}")
    return "\n".join(lines)


def build_file_summary(
    files: dict[str, dict],
    max_chars: int = 120_000,
) -> str:
    """Build a concatenated file summary within a context budget."""
    sorted_files = sorted(files.items(), key=lambda x: x[0])
    parts: list[str] = []
    total = 0

    for rel_path, info in sorted_files:
        lang = info.get("language", "")
        entry = (
            f"--- {rel_path} ({info['lines']} lines, {lang}) ---\n"
            f"{info['content']}\n"
        )
        if total + len(entry) > max_chars:
            remaining = len(sorted_files) - len(parts)
            parts.append(
                f"\n... [{remaining} more files omitted due to context budget]\n"
            )
            break
        total += len(entry)
        parts.append(entry)

    return "\n".join(parts)
