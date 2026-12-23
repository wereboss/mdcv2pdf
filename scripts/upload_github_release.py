#!/usr/bin/env python3
"""Publish or update a GitHub Release and upload release assets via GitHub REST API.

Uses Python standard library only (`urllib.request`) and reads `GITHUB_TOKEN` from
the environment without ever writing or printing credentials.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Optional

API_BASE = "https://api.github.com"

# Prefer IPv4 resolution when IPv6 routes are unavailable inside rootless containers.
_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_first_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if family == 0:
        try:
            res = _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
            if res:
                return res
        except socket.gaierror:
            pass
    return _orig_getaddrinfo(host, port, family, type, proto, flags)


socket.getaddrinfo = _ipv4_first_getaddrinfo


def _api_request(
    url: str,
    *,
    token: str,
    method: str = "GET",
    payload: Optional[dict[str, Any]] = None,
    raw_bytes: Optional[bytes] = None,
    content_type: Optional[str] = None,
) -> tuple[int, Any]:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "mdcv2pdf-release-uploader",
    }
    data: Optional[bytes] = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif raw_bytes is not None:
        data = raw_bytes
        headers["Content-Type"] = content_type or "application/octet-stream"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            body = resp.read().decode("utf-8") if resp.length != 0 else ""
            return resp.status, (json.loads(body) if body.strip() else None)
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        if exc.code == 404:
            return 404, err_body
        raise RuntimeError(f"GitHub API {method} {url} failed ({exc.code}): {err_body}") from exc


def publish_release(
    *,
    repo: str,
    tag: str,
    name: str,
    notes: str,
    assets: list[Path],
    draft: bool = False,
    prerelease: bool = False,
) -> dict[str, Any]:
    """Create or update a GitHub Release by tag and upload all specified assets."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN environment variable is required.")

    status, existing = _api_request(
        f"{API_BASE}/repos/{repo}/releases/tags/{urllib.parse.quote(tag, safe='')}",
        token=token,
        method="GET",
    )

    release_payload = {
        "tag_name": tag,
        "name": name,
        "body": notes,
        "draft": draft,
        "prerelease": prerelease,
    }

    if status == 200 and isinstance(existing, dict):
        release_id = existing["id"]
        _, release = _api_request(
            f"{API_BASE}/repos/{repo}/releases/{release_id}",
            token=token,
            method="PATCH",
            payload=release_payload,
        )
    else:
        _, release = _api_request(
            f"{API_BASE}/repos/{repo}/releases",
            token=token,
            method="POST",
            payload=release_payload,
        )

    existing_assets = {a["name"]: a["id"] for a in release.get("assets", [])}
    upload_base = release["upload_url"].split("{", 1)[0]

    for asset_path in assets:
        if not asset_path.is_file():
            raise FileNotFoundError(f"Release asset not found: {asset_path}")

        asset_name = asset_path.name
        if asset_name in existing_assets:
            _api_request(
                f"{API_BASE}/repos/{repo}/releases/assets/{existing_assets[asset_name]}",
                token=token,
                method="DELETE",
            )

        mime_type, _ = mimetypes.guess_type(str(asset_path))
        upload_url = f"{upload_base}?name={urllib.parse.quote(asset_name)}"
        _, uploaded = _api_request(
            upload_url,
            token=token,
            method="POST",
            raw_bytes=asset_path.read_bytes(),
            content_type=mime_type or "application/octet-stream",
        )
        print(f"Uploaded asset: {uploaded['name']} ({uploaded['size']} bytes)")

    return release


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Publish GitHub Release via REST API.")
    parser.add_argument("--repo", default="wereboss/mdcv2pdf", help="owner/repo slug")
    parser.add_argument("--tag", required=True, help="Git tag name (e.g. v0.1.0)")
    parser.add_argument("--name", required=True, help="Release title")
    parser.add_argument("--notes-file", default="RELEASE_NOTES.md", help="Release notes Markdown file")
    parser.add_argument("--assets", nargs="*", default=[], help="Asset file paths to upload")
    parser.add_argument("--draft", action="store_true", help="Create as draft release")
    parser.add_argument("--prerelease", action="store_true", help="Mark as prerelease")
    args = parser.parse_args(argv)

    notes_path = Path(args.notes_file)
    if not notes_path.is_file():
        print(f"Error: notes file not found: {notes_path}", file=sys.stderr)
        return 1

    notes = notes_path.read_text(encoding="utf-8")
    asset_paths = [Path(p) for p in args.assets]

    release = publish_release(
        repo=args.repo,
        tag=args.tag,
        name=args.name,
        notes=notes,
        assets=asset_paths,
        draft=args.draft,
        prerelease=args.prerelease,
    )
    print(f"Published release: {release['html_url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
