"""Installed versions (dpkg), latest GitHub releases and installing a release .deb.

Only release assets of github.com/<GITHUB_ORG>/<package> are used. A downloaded package is checked
before installing: the .deb must declare the expected package name, and when the release publishes
SHA256SUMS the file's checksum must match. Installation runs `pkexec apt-get install ./file.deb`,
so the user types the administrator password in the system dialog and apt pulls in dependencies.
"""

import hashlib
import json
import os
import re
import subprocess
import urllib.error
import urllib.request

from . import BIN_NAME, GITHUB_ORG, VERSION
from .config import CACHE_DIR, DOWNLOAD_DIR

API = "https://api.github.com/repos/%s/%s/releases/latest"
UA = "%s/%s" % (BIN_NAME, VERSION)
RELEASES_CACHE = os.path.join(CACHE_DIR, "releases.json")
ALLOWED_PREFIX = "https://github.com/%s/" % GITHUB_ORG


class UpdateError(Exception):
    pass


# ------------------------------------------------------------------ dpkg
# packages whose GitHub repository has another name than the package
REPOS = {"timevault": "linux-backup-timevault"}


def repo_of(package):
    return REPOS.get(package, package)


def installed_version(package):
    """Installed version or None."""
    try:
        out = subprocess.run(["dpkg-query", "-W", "-f=${Status}|${Version}", package],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0 or "|" not in out.stdout:
        return None
    status, ver = out.stdout.split("|", 1)
    return ver.strip() if status.strip().endswith(" installed") else None


def is_newer(candidate, current):
    """True when candidate > current according to dpkg's version rules."""
    if not candidate:
        return False
    if not current:
        return True
    try:
        return subprocess.run(["dpkg", "--compare-versions", candidate, "gt", current], timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return candidate != current


_ARCH = None


def dpkg_arch():
    global _ARCH
    if _ARCH is None:
        try:
            _ARCH = subprocess.run(["dpkg", "--print-architecture"], capture_output=True, text=True,
                                   timeout=10).stdout.strip() or "amd64"
        except (OSError, subprocess.SubprocessError):
            _ARCH = "amd64"
    return _ARCH


# ------------------------------------------------------------------ GitHub
def _load_cache():
    try:
        with open(RELEASES_CACHE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_cache(d):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        tmp = RELEASES_CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, RELEASES_CACHE)
    except OSError:
        pass


def cached_release(package):
    return _load_cache().get(package, {}).get("release")


def _pick_assets(package, assets):
    arch = dpkg_arch()
    deb = sums = None
    rx = re.compile(r"^%s_(.+)_(all|%s)\.deb$" % (re.escape(package), re.escape(arch)))
    for a in assets:
        name = a.get("name", "")
        url = a.get("browser_download_url", "")
        if not url.startswith(ALLOWED_PREFIX + repo_of(package) + "/releases/download/"):
            continue
        if rx.match(name):
            deb = {"name": name, "url": url, "size": a.get("size", 0)}
        elif name == "SHA256SUMS":
            sums = {"name": name, "url": url}
    return deb, sums


def fetch_latest(package, timeout=15):
    """Latest release info: {tag, version, date, notes, url, deb, sums}; None when the repo has no release
    yet (or does not exist yet): callers show "No release yet" instead of failing.
    Uses ETags, so repeated checks within GitHub's rate limit cost nothing."""
    cache = _load_cache()
    entry = cache.get(package, {})
    req = urllib.request.Request(API % (GITHUB_ORG, repo_of(package)),
                                 headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    if entry.get("etag"):
        req.add_header("If-None-Match", entry["etag"])
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
            etag = r.headers.get("ETag")
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return entry.get("release")
        if e.code == 404:          # no release published yet: forget an older cached one
            if package in cache:
                cache.pop(package)
                _save_cache(cache)
            return None
        if e.code in (403, 429):
            raise UpdateError("rate_limited")
        raise UpdateError("http_%d" % e.code)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise UpdateError("network: %s" % e)
    deb, sums = _pick_assets(package, data.get("assets") or [])
    tag = data.get("tag_name") or ""
    rel = {
        "tag": tag,
        "version": tag[1:] if tag[:1] in "vV" else tag,
        "date": (data.get("published_at") or "")[:10],
        "notes": (data.get("body") or "").strip(),
        "url": data.get("html_url") or "",
        "deb": deb,
        "sums": sums,
    }
    if deb:   # the version inside the file name is the Debian version
        m = re.match(r"^%s_(.+)_[^_]+\.deb$" % re.escape(package), deb["name"])
        if m:
            rel["version"] = m.group(1)
    cache[package] = {"etag": etag, "release": rel}
    _save_cache(cache)
    return rel


# ------------------------------------------------------------------ download + install
def _get(url, timeout=30):
    if not url.startswith(ALLOWED_PREFIX):
        raise UpdateError("bad_url")
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)


def download(package, rel, progress=None):
    """Download and verify the release .deb; returns its path."""
    deb = rel.get("deb")
    if not deb:
        raise UpdateError("no_deb")
    if "/" in deb["name"] or deb["name"].startswith("."):
        raise UpdateError("bad_name")
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    path = os.path.join(DOWNLOAD_DIR, deb["name"])
    part = path + ".part"
    h = hashlib.sha256()
    try:
        with _get(deb["url"]) as r, open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or deb.get("size") or 0)
            done = 0
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress and total:
                    progress(done / total)
    except (urllib.error.URLError, OSError) as e:
        _unlink(part)
        raise UpdateError("download: %s" % e)
    if rel.get("sums"):
        try:
            with _get(rel["sums"]["url"]) as r:
                sums = r.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError) as e:
            _unlink(part)
            raise UpdateError("download: %s" % e)
        want = None
        for line in sums.splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1].lstrip("*") == deb["name"]:
                want = parts[0].lower()
        if want and want != h.hexdigest():
            _unlink(part)
            raise UpdateError("checksum")
    try:
        name = subprocess.run(["dpkg-deb", "-f", part, "Package"], capture_output=True, text=True,
                              timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        name = ""
    if name != package:
        _unlink(part)
        raise UpdateError("not_package")
    os.replace(part, path)
    os.chmod(path, 0o644)   # apt's sandbox user must be able to read it
    return path


def install(path):
    """Install a local .deb through pkexec + apt. Returns (ok, message)."""
    try:
        r = subprocess.run(["pkexec", "/usr/bin/apt-get", "install", "-y",
                            os.path.abspath(path)], capture_output=True, text=True)
    except OSError as e:
        return False, str(e)
    if r.returncode == 0:
        return True, ""
    if r.returncode in (126, 127):
        return False, "cancelled"
    return False, (r.stderr or r.stdout).strip()[-600:]


def _unlink(p):
    try:
        os.unlink(p)
    except OSError:
        pass
