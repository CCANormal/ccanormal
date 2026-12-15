#!/usr/bin/env python3
"""Serve the site's photos through Cloudinary.

    python3 tools/cloudinary.py upload    send new or changed originals to Cloudinary
    python3 tools/cloudinary.py pages     point the pages at the uploaded photos

"upload" sends the originals in wp-content/uploads (not WordPress's resized copies)
and records each one in tools/cloudinary-map.json. Files already in that list are
skipped, so it is safe to stop and run again. "pages" reads that list and rewrites
every <img> and <source>: Cloudinary resizes the photo for each srcset width and
picks the best format and quality for the visitor's browser.

"upload" asks for the API key and secret, or takes them from CLOUDINARY_URL or
CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET. Never save them in this repo: it is public.
"""
import getpass
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from urllib.parse import quote, unquote, urlsplit

CLOUD = "ccanormal"
API = f"https://api.cloudinary.com/v1_1/{CLOUD}/image/upload"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP = os.path.join(ROOT, "tools", "cloudinary-map.json")
UP = "/wp-content/uploads/"

# Photos with hand-made sizes in /assets/img, and the original of each
ORIGINALS = {
    "home-crafts": "2024/01/homepage-image-3.jpg",
    "home-hand-raised": "2024/01/homepage-image-2.jpg",
    "home-reading": "2024/01/homepage-image.jpg",
    "home-classroom": "2023/09/great-start.jpg",
    "home-crafts-tall": "2024/01/homepage-image-3jpg-950x1440-1.jpg",
    "home-hand-raised-tall": "2024/01/homepage-image-2jpg-950x1440-1.jpg",
    "home-reading-tall": "2024/01/homepage-imagejpg-950x1440-1.jpg",
    "home-classroom-tall": "2023/09/great-startjpg-712x1080-1-1.jpg",
    "hero-about-us": "2024/01/about-us-tab-image.jpg",
    "hero-students": "2024/01/students-tab-image.jpg",
    "hero-parents": "2024/01/parents-tab-image.jpg",
    "hero-admissions": "2024/01/admissions-tab-image.jpg",
    "hero-parents-banner": "2022/08/parents-01-scaled.jpg",
    "annie-logo": "2023/04/annie-logo.png",
}


def load_map():
    if not os.path.exists(MAP):
        return {}
    with open(MAP, encoding="utf-8") as f:
        return json.load(f)


def save_map(done):
    with open(MAP + ".tmp", "w", encoding="utf-8") as f:
        json.dump(done, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(MAP + ".tmp", MAP)


def originals():
    """{resized or original path: path to upload}, for every image in wp-content/uploads."""
    groups = {}
    for folder, _, files in os.walk(ROOT + UP):
        for name in files:
            stem, ext = os.path.splitext(name)
            if ext.lower() not in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
                continue
            path = "/" + os.path.relpath(os.path.join(folder, name), ROOT)
            m = re.fullmatch(r"(.+)-(\d+)x\d+", stem)
            key = path if not m else f"{os.path.dirname(path)}/{m[1]}{ext}"
            groups.setdefault(key, []).append((int(m[2]) if m else 10**9, path))
    result = {}
    for key, found in groups.items():
        best = max(found)[1]
        scaled = "-scaled".join(os.path.splitext(key))
        if best != key and scaled in groups:  # WordPress kept a 2560px "-scaled" version as the original
            best = scaled
        for _, path in found:
            result[path] = best
    return result


# --- upload ---------------------------------------------------------------

def credentials():
    url = urlsplit(os.environ.get("CLOUDINARY_URL", ""))
    if url.scheme == "cloudinary":
        if url.hostname != CLOUD:
            sys.exit(f"CLOUDINARY_URL is for a different account, not {CLOUD}.")
        return unquote(url.username or ""), unquote(url.password or "")
    key = os.environ.get("CLOUDINARY_API_KEY") or input("Cloudinary API key: ")
    secret = os.environ.get("CLOUDINARY_API_SECRET") or getpass.getpass("Cloudinary API secret (stays hidden): ")
    return key.strip(), secret.strip()


def sign(params, secret):
    text = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    return hashlib.sha1((text + secret).encode()).hexdigest()


def send(path, data, key, secret):
    params = {
        "invalidate": "true",
        "overwrite": "true",
        "public_id": os.path.splitext(path[len(UP):])[0],
        "timestamp": str(int(time.time())),
    }
    fields = dict(params, api_key=key, signature=sign(params, secret))
    mark = uuid.uuid4().hex
    body = b"".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
    body += f'--{mark}\r\nContent-Disposition: form-data; name="file"; filename="photo"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
    body += data + f"\r\n--{mark}--\r\n".encode()
    request = urllib.request.Request(API, body, {"Content-Type": f"multipart/form-data; boundary={mark}"})
    with urllib.request.urlopen(request, timeout=120) as reply:
        return json.load(reply)


def upload():
    done = load_map()
    todo = []
    for path in sorted(set(originals().values())):
        with open(ROOT + path, "rb") as f:
            data = f.read()
        md5 = hashlib.md5(data).hexdigest()
        if done.get(path, {}).get("md5") != md5:
            todo.append((path, data, md5))
    if not todo:
        print(f"Nothing to do: all {len(done)} images are already uploaded.")
        return
    print(f"{len(todo)} images to upload to the {CLOUD} account ({sum(len(d) for _, d, _ in todo) / 1e6:.0f} MB).")
    key, secret = credentials()
    failed = 0
    for n, (path, data, md5) in enumerate(todo, 1):
        try:
            reply = send(path, data, key, secret)
        except urllib.error.HTTPError as e:
            reason = e.headers.get("X-Cld-Error") or e.reason
            if e.code == 401:
                sys.exit(f"Cloudinary did not accept that key and secret: {reason}")
            print(f"FAILED {path}: {e.code} {reason}")
            failed += 1
            continue
        except (urllib.error.URLError, OSError) as e:
            print(f"FAILED {path}: {e}")
            failed += 1
            continue
        done[path] = {"md5": md5, "url": reply["secure_url"]}
        save_map(done)
        print(f"{n}/{len(todo)} {path}")
    if failed:
        sys.exit(f"{failed} failed. Run the same command again to retry just those.")
    print("All uploaded.")


# --- pages ----------------------------------------------------------------

def pages():
    done = load_map()
    if not done:
        sys.exit("Nothing is uploaded yet. Run: python3 tools/cloudinary.py upload")
    source = originals()
    current = {re.sub(r"^.*/v\d+/", "", v["url"]): v["url"] for v in done.values()}
    missing = set()

    def remote(url, width=None):
        m = re.fullmatch(r"/assets/img/(.+)-(\d+)\.webp", url)
        if m and m[1] in ORIGINALS:
            path, own = UP + ORIGINALS[m[1]], m[2]
        else:
            path = source.get(unquote(url))
            m = re.search(r"-(\d+)x\d+\.\w+$", url)
            own = m[1] if m else None
        if path not in done:
            if not re.match(r"/assets/img/(logo|acsi)\.webp$", url):  # tiny, and better kept with the page
                missing.add(url)
            return url
        size = f",c_limit,w_{width or own}" if width or own else ""
        return done[path]["url"].replace("/image/upload/", f"/image/upload/f_auto,q_auto:eco{size}/", 1)

    def srcset(m):
        parts = [p.split() for p in m[2].split(", ")]
        if any(u.startswith("http") for u, _ in parts):
            return m[0]
        new = [(remote(u, d[:-1]), d) for u, d in parts]
        return m[1] + ", ".join(f"{u} {d}" for u, d in new) + '"'

    def tag(m):
        t = re.sub(r'(\s(?:data-)?srcset=")([^"]+)"', srcset, m[0])
        shown = re.search(r'\swidth="(\d+)"', t)
        twice = 2 * int(shown[1]) if shown and "srcset=" not in t else None  # one size only: make it sharp on phones
        t = re.sub(r'(\s(?:data-)?src=")(/(?:assets/img|wp-content/uploads)/[^"]+)"', lambda a: a[1] + remote(a[2], twice) + '"', t)
        # photos replaced since last time: move to the new version
        return re.sub(r"/v\d+/([^\s\"]+)", lambda a: re.search(r"/v\d+/.*", current[a[1]])[0] if a[1] in current else a[0], t)

    changed = 0
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("wp-content", "wp-includes", "external", "assets", "tools")]
        for name in files:
            if not name.endswith(".html"):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8") as f:
                old = f.read()
            if "/assets/site.css" not in old:  # old template pages
                continue
            new = re.sub(r"<(?:img|source)\s[^>]*>", tag, old)
            hint = '<link rel="preconnect" href="https://res.cloudinary.com">\n'
            if "//res.cloudinary.com" in new and hint not in new:
                new = new.replace('<link rel="preload"', hint + '<link rel="preload"', 1)
            if new != old:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new)
                changed += 1
    print(f"{changed} pages updated")
    for url in sorted(missing):
        print("not uploaded, so left as is:", url)


if __name__ == "__main__":
    command = {"upload": upload, "pages": pages}.get(sys.argv[1] if len(sys.argv) == 2 else "")
    if not command:
        sys.exit(__doc__)
    command()
