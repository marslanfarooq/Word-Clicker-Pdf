"""Checks GitHub Releases for a newer version, downloads the installer and runs it.

GITHUB_REPO below is written as "username/repository", not as a web address.
The release must contain the file VerbaPage-Setup.exe (the GitHub workflow adds it for you).
"""
import hashlib, json, os, re, subprocess, sys, tempfile, urllib.error, urllib.request
from urllib.parse import urlparse

GITHUB_REPO = "marslanfarooq/Word-Clicker-Pdf"      # <- change to "your-username/VerbaPage" if you rename the repository
GITHUB_URL = "https://github.com/" + GITHUB_REPO
UA = {"User-Agent": "VerbaPage-Updater", "Accept": "application/vnd.github+json"}


def parse_version(v):
    parts = re.findall(r"\d+", str(v).lstrip("vV").split("-")[0])
    return tuple(int(x) for x in parts) or (0,)


def is_newer(latest, current):
    a, b = list(parse_version(latest)), list(parse_version(current))
    n = max(len(a), len(b)); a += [0] * (n - len(a)); b += [0] * (n - len(b))
    return a > b


def _allowed(url):
    host = (urlparse(url).hostname or "").lower()
    return urlparse(url).scheme == "https" and (host == "github.com" or host.endswith(".github.com")
                                                  or host.endswith(".githubusercontent.com"))


def can_self_update():
    """Only the installed (PyInstaller) Windows app can replace itself."""
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def check_latest(current, repo=None):
    """Returns {"newer": bool, "version", "notes", "page", "asset"} or {"error": "..."}."""
    repo = repo or GITHUB_REPO
    if "YOUR-GITHUB-USERNAME" in repo:
        return {"error": "NOREPO"}
    try:
        req = urllib.request.Request("https://api.github.com/repos/%s/releases/latest" % repo, headers=UA)
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"error": "No release has been published on GitHub yet."}
        if e.code in (403, 429):
            return {"error": "GitHub is limiting requests right now. Try again in a few minutes."}
        return {"error": "GitHub answered with error %d." % e.code}
    except Exception:
        return {"error": "Could not reach GitHub. Check your internet connection."}
    version = str(data.get("tag_name", "")).lstrip("vV")
    asset = None
    for a in data.get("assets", []):
        name = a.get("name", "")
        if name.lower().endswith(".exe") and "setup" in name.lower():
            asset = {"name": name, "url": a.get("browser_download_url", ""), "size": a.get("size", 0),
                     "sha256": str(a.get("digest") or "").replace("sha256:", "").lower()}
            break
    return {"newer": is_newer(version, current), "version": version, "notes": data.get("body") or "",
            "page": data.get("html_url", "https://github.com/" + repo + "/releases"), "asset": asset}


def download(asset, progress=None, cancelled=None):
    """Downloads the installer to a temp folder. Returns the file path. Raises RuntimeError on problems."""
    if not asset or not _allowed(asset["url"]):
        raise RuntimeError("The update file is missing or is not from GitHub.")
    folder = os.path.join(tempfile.gettempdir(), "VerbaPage-Update")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "VerbaPage-Setup.exe")
    h, got = hashlib.sha256(), 0
    try:
        req = urllib.request.Request(asset["url"], headers={"User-Agent": UA["User-Agent"]})
        with urllib.request.urlopen(req, timeout=30) as r, open(path, "wb") as f:
            total = int(r.headers.get("Content-Length") or asset.get("size") or 0)
            while True:
                if cancelled and cancelled():
                    raise RuntimeError("Download cancelled.")
                chunk = r.read(131072)
                if not chunk:
                    break
                f.write(chunk); h.update(chunk); got += len(chunk)
                if progress:
                    progress(got, total)
    except RuntimeError:
        try: os.remove(path)
        except OSError: pass
        raise
    except Exception:
        try: os.remove(path)
        except OSError: pass
        raise RuntimeError("The download failed. Check your internet connection and try again.")
    problem = None
    if asset.get("size") and got != asset["size"]:
        problem = "The downloaded file is incomplete. Please try again."
    elif asset.get("sha256") and h.hexdigest() != asset["sha256"]:
        problem = "The downloaded file did not match GitHub's checksum, so it was deleted."
    if problem:
        try: os.remove(path)
        except OSError: pass
        raise RuntimeError(problem)
    return path


def overall_percent(got, total):
    """Download covers the first 90 % of the update bar; checking, backing up and installing fill the rest."""
    return int(min(90, (got * 90 / total) if total else 0))


def run_installer(path):
    """Starts the Inno Setup installer silently; the app must quit right after this."""
    flags = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([path, "/SILENT", "/NORESTART", "/CLOSEAPPLICATIONS"], creationflags=flags, close_fds=True)