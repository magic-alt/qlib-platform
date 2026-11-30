"""Publish repository Markdown from its canonical location alongside the MkDocs tree."""

from __future__ import annotations

import posixpath
import re
import subprocess
from pathlib import Path, PurePosixPath

from mkdocs.structure.files import File

ROOT = Path(__file__).resolve().parents[1]


def site_path(source: str) -> str:
    if source.startswith("docs/"):
        return source.removeprefix("docs/")
    # Hidden Git directories must have visible URLs on static hosting.
    return "repository/" + source.removeprefix(".")


def repository_pages() -> list[str]:
    paths = subprocess.check_output(["git", "ls-files", "-z", "--", "*.md"], cwd=ROOT)
    return sorted(
        path
        for path in paths.decode().split("\0")
        if path and not path.startswith("docs/") and (ROOT / path).is_file()
    )


def on_config(config):
    groups = {}
    for path in repository_pages():
        parts = PurePosixPath(path).parts
        group = "项目与社区" if len(parts) == 1 else parts[0].lstrip(".")
        groups.setdefault(group, []).append({path: site_path(path)})
    config.nav.append({"仓库原文": [{name: links} for name, links in groups.items()]})
    return config


def on_files(files, config):
    for source in repository_pages():
        uri = site_path(source)
        text = (ROOT / source).read_text(encoding="utf-8")

        def relative_link(match):
            prefix, target = match.groups()
            if target.startswith(("#", "/", "mailto:")) or "://" in target:
                return match.group()
            path, anchor, fragment = target.partition("#")
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
            if resolved == "LICENSE":
                return prefix + config.repo_url + "/blob/main/LICENSE"
            link = posixpath.relpath(site_path(resolved), posixpath.dirname(uri))
            return prefix + link + anchor + fragment

        # Map repository-relative Markdown links and inline HTML logo/image URLs.
        text = re.sub(r'(\]\(|(?:href|src)=")([^)"\s]+)', relative_link, text)
        file = File.generated(config, uri, content=text)
        file.edit_uri = "../" + source
        files.append(file)
    return files


def on_page_markdown(markdown, page, config, files):
    """Use local site pages for links that also work in GitHub's Markdown viewer."""

    def in_site(match):
        path, fragment = match.groups()
        uri = site_path(path)
        if files.get_file_from_path(uri) is None:
            return match.group()
        return posixpath.relpath(uri, posixpath.dirname(page.file.src_uri)) + (fragment or "")

    return re.sub(
        re.escape(config.repo_url) + r"/blob/main/([^\s)#]+\.md)(#[^\s)]*)?(?=\))",
        in_site,
        markdown,
    )
