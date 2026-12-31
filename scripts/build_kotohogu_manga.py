#!/usr/bin/env python3
"""Generate Kotohogu's static manga listing before website deployment.

Root-level image: one manga story per image.
Subdirectory: one manga story, images ordered by natural filename order.
titles.json: optional {"file:filename.png": "Title", "folder:directory": "Title"}.
Story subdirectory captions.json: optional {"01.png": "Narration"}.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
MANGA = ROOT / "public" / "kotohogu" / "manga"
PAGE = ROOT / "public" / "kotohogu" / "manga.html"
TITLES = MANGA / "titles.json"
START = "<!-- MANGA_INDEX_START -->"
END = "<!-- MANGA_INDEX_END -->"
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}


def natural_sort(text: str):
    return [(1, int(part)) if part.isdigit() else (0, part.casefold())
            for part in re.split(r"(\d+)", text)]


def safe_name(name: str):
    if not name or name in {".", ".."} or any(c in name for c in ("?", "#", "%", "\\", "/")):
        raise ValueError("Unsupported manga filename: " + repr(name))


def filename_title(stem: str) -> str:
    title = re.sub(r"^\d+[\s._-]+", "", stem)
    return re.sub(r"[_-]+", " ", title).strip()


def image_files(folder: Path):
    return sorted(
        (p for p in folder.iterdir() if p.is_file()
         and not p.is_symlink() and not p.name.startswith(".")
         and p.suffix.lower() in EXTENSIONS),
        key=lambda item: natural_sort(item.name)
    )


def read_captions(folder: Path, pages: list[Path]) -> dict[str, str]:
    path = folder / "captions.json"
    if not path.exists():
        return {}
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid captions file: " + str(path))
    captions = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(captions, dict) or not all(
        isinstance(key, str) and isinstance(value, str) and value.strip()
        for key, value in captions.items()
    ):
        raise ValueError("captions.json must map image names to nonempty text: " + str(path))
    unused = set(captions) - {page.name for page in pages}
    if unused:
        raise ValueError("Captions refer to missing images in " + str(folder) + ": " + ", ".join(sorted(unused)))
    return captions


def find_stories():
    if not MANGA.is_dir():
        raise FileNotFoundError("Manga folder is missing: " + str(MANGA))
    custom = json.loads(TITLES.read_text(encoding="utf-8-sig")) if TITLES.is_file() else {}
    if not isinstance(custom, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in custom.items()):
        raise ValueError("titles.json must map image/folder IDs to title strings")

    found, stories = set(), []
    for entry in sorted(MANGA.iterdir(), key=lambda p: natural_sort(p.name)):
        if entry.name.startswith(".") or entry.name in {"README.txt", "titles.json"}:
            continue
        if entry.is_symlink():
            raise ValueError("Symlinks are not supported: " + str(entry))
        if entry.is_file():
            if entry.suffix.lower() not in EXTENSIONS:
                continue
            key, pages, fallback = "file:" + entry.name, [entry], entry.stem
            captions = {}
        elif entry.is_dir():
            safe_name(entry.name)
            if any(child.is_dir() for child in entry.iterdir()):
                raise ValueError("Nested story folders are not supported: " + str(entry))
            pages = image_files(entry)
            captions = read_captions(entry, pages)
            if not pages:
                continue
            key, fallback = "folder:" + entry.name, entry.name
        else:
            raise ValueError("Unexpected manga entry: " + str(entry))

        for p in pages:
            safe_name(p.name)
        if key in found:
            raise ValueError("Duplicate manga ID: " + key)
        found.add(key)
        title = custom.get(key, filename_title(fallback))
        if not title or len(title) > 100 or title != title.strip() or "\n" in title or "\r" in title:
            raise ValueError("Invalid title: " + key)
        stories.append((title, pages, captions))

    unused = set(custom) - found
    if unused:
        raise ValueError("Manga titles refer to files that are missing: " + ", ".join(sorted(unused)))
    return stories


def story_html(title: str, pages: list[Path], number: int, captions: dict[str, str]) -> str:
    """Render one image per reader page. The first page preserves each story's link."""
    title_html = html.escape(title, quote=True)
    blocks = []
    for index, page in enumerate(pages, 1):
        url = "./" + "/".join(
            quote(segment, safe="")
            for segment in page.relative_to(MANGA.parent).parts
        )
        page_id = f"manga-{number:03d}" + (f"-page-{index:03d}" if index > 1 else "")
        hidden = "" if number == 1 and index == 1 else " hidden"
        loading = "eager" if number == 1 and index == 1 else "lazy"
        subtitle = "読み切りまんが" if len(pages) == 1 and not captions else f"{index} / {len(pages)} ページ"
        narration = captions.get(page.name)
        caption_html = (f'<p class="story-caption">{html.escape(narration)}</p>' if narration else "")
        blocks.append(
            f'<article class="reader-slide" id="{page_id}" '
            f'data-story="{number}" data-page="{index}"{hidden}>'
            f'<h3 class="reader-title">{title_html}</h3>'
            f'<p class="reader-sub">{subtitle}</p>'
            f'{caption_html}'
            f'<figure class="story-page"><img loading="{loading}" '
            f'src="{url}" alt="{title_html}・{index}ページ目"></figure>'
            '</article>'
        )
    return "\n".join(blocks)


def main():
    stories = find_stories()
    document = PAGE.read_text(encoding="utf-8")
    if document.count(START) != 1 or document.count(END) != 1:
        raise ValueError("Manga HTML index markers missing or duplicated")
    prefix, tail = document.split(START, 1)
    _, suffix = tail.split(END, 1)
    if not stories:
        middle = '<p class="empty">まんがはただいま準備中。新しいお話を楽しみにしていてね。</p>'
    else:
        middle = "\n".join(story_html(title, pages, i, captions) for i, (title, pages, captions) in enumerate(stories, 1))
    updated = prefix + START + "\n" + middle + "\n" + END + suffix
    if document != updated:
        PAGE.write_text(updated, encoding="utf-8", newline="\n")
    print("Kotohogu manga index:", len(stories), "stories")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        print("Kotohogu manga index generation failed:", exc, file=sys.stderr)
        sys.exit(1)
