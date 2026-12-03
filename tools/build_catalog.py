"""Build the public WTOffline catalog from maintainer-reviewed snapshots (stdlib only)."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TAGS = set("""server-script data-assets ui-patch binary-patch tools dependency air ground naval helicopters combined-arms all-vehicles arcade realistic simulator single-player missions training research rewards vehicle-tuning ai maps objectives hangar cockpit-hud weather skins audio-visual localization""".split())
POSTERS = set(json.loads((ROOT / "poster-ids.json").read_text(encoding="utf-8")))
ID = r"[a-z0-9][a-z0-9._-]{0,63}"
OWNER = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?"
REPO = r"https://github\.com/(" + OWNER + r")/([A-Za-z0-9][A-Za-z0-9._-]{0,99})"
PART = r"(?:0|[1-9][0-9]{0,8})"
SEMVER = "(" + PART + r"\." + PART + r"\." + PART + ")"
PHOTO = r"https://github\.com/user-attachments/assets/[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|CLOCK\$|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³])", re.I)
MAX_ZIP = 128 * 1024**2
MAX_EXPANDED = 512 * 1024**2
MAX_INDEX = 2 * 1024**2
BLOCKED = {".exe", ".com", ".dll", ".msi", ".scr", ".cpl", ".bat", ".cmd", ".ps1", ".vbs", ".wsf", ".lnk", ".url", ".hta", ".reg", ".sys"}
STRING_OR_COMMENT = re.compile(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*[\s\S]*?\*/')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def load_json(data):
    return json.loads(data, object_pairs_hook=no_duplicates)


def checked_text(value, limit, multiline=False):
    return (isinstance(value, str) and 0 < len(value) <= limit and value.strip()
            and all((c in "\r\n\t" and multiline) or (unicodedata.category(c) not in {"Cc", "Cf", "Cs"}) for c in value))


def safe_component(p):
    return (p not in {"", ".", ".."} and len(p) <= 160 and p[-1] not in " ."
            and not any(ord(c) < 32 or ord(c) == 127 or c in '<>:"/\\|?*' for c in p)
            and not DEVICE.fullmatch(p.split(".")[0].rstrip()) and not re.search(r"~\d+$", p.split(".")[0]))


def validate_snapshot(d, stem):
    need(type(d) is dict and set(d) == set("id name description usage repo repositoryId assetPattern tags photos posterId issue".split()), "unexpected snapshot fields")
    need(type(d["id"]) is str and re.fullmatch(ID, d["id"]) and d["id"] == stem and safe_component(stem), "bad or mismatched MOD id")
    for key, size in (("name", 100), ("description", 3000), ("usage", 3000)):
        need(checked_text(d[key], size, key != "name"), "invalid " + key)
    need(type(d["repo"]) is str and re.fullmatch(REPO, d["repo"]) and not d["repo"].endswith(".git"), "expected canonical HTTPS GitHub repo")
    need(type(d["repositoryId"]) is int and d["repositoryId"] > 0 and type(d["issue"]) is int and d["issue"] > 0, "missing source repository or review issue")
    pattern = d["assetPattern"]
    need(type(pattern) is str and pattern.count("{version}") <= 1, "invalid asset pattern")
    sample = pattern.replace("{version}", "1.0.0")
    need(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,128}\.zip", sample) and safe_component(sample), "expected exact ASCII ZIP name")
    tags, photos, poster = d["tags"], d["photos"], d["posterId"]
    need(type(tags) is list and 1 <= len(tags) <= len(TAGS) and all(type(t) is str and t in TAGS for t in tags) and len(set(tags)) == len(tags), "invalid or repeated tags")
    need(type(photos) is list and len(photos) <= 3 and all(type(p) is str and re.fullmatch(PHOTO, p) for p in photos) and len(set(photos)) == len(photos), "invalid photos")
    need(type(poster) is str and (poster == "" or poster in POSTERS), "unknown poster id")
    return d


def snapshots(folder):
    approved, rules = [], set()
    for path in sorted(folder.glob("*.json")):
        d = validate_snapshot(load_json(path.read_text(encoding="utf-8")), path.stem)
        key = (d["repo"].lower(), d["assetPattern"].lower())
        need(d["id"] not in {e["id"] for e in approved} and key not in rules, "duplicate MOD id or package rule")
        approved.append(d)
        rules.add(key)
    return approved


class AssetRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlsplit(newurl)
        need(u.scheme == "https" and u.netloc.lower() in {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com", "github-releases.githubusercontent.com"}, "untrusted download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("repository/API redirects require new approval")


def api(repo, suffix=""):
    # Token only reaches the exact API hostname; never attach it to any asset request.
    match = re.fullmatch(REPO, repo)
    need(match and suffix in ("", "/releases/latest"), "invalid API origin")
    url = "https://api.github.com/repos/" + "/".join(match.groups()) + suffix
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "WTOffline-Workshop-Catalog/1"}
    token = os.environ.get("GH_CATALOG_READ_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=25) as response:
        payload = response.read(MAX_INDEX + 1)
    need(len(payload) <= MAX_INDEX, "API response too large")
    return load_json(payload)


def release_record(d, project, release):
    m = re.fullmatch(REPO, d["repo"])
    owner, name = m.groups()
    need(project.get("private") is False and project.get("id") == d["repositoryId"] and project.get("full_name") == owner + "/" + name, "repository no longer matches approved identity")
    need(release.get("draft") is False and release.get("prerelease") is False, "not a stable release")
    tag = release.get("tag_name")
    ver = re.fullmatch("v?" + SEMVER, tag or "")
    need(ver, "release tag must be vX.Y.Z or X.Y.Z")
    version = ver[1]
    filename = d["assetPattern"].replace("{version}", version)
    need(re.fullmatch(r"[a-zA-Z0-9._-]{1,150}\.zip", filename), "expanded asset name exceeds client limit")
    choices = [a for a in release.get("assets", []) if a.get("name") == filename]
    need(len(choices) == 1, "expected exactly one matching uploaded asset")
    a = choices[0]
    url = d["repo"] + "/releases/download/" + tag + "/" + filename
    need(a.get("state") == "uploaded" and a.get("browser_download_url") == url, "unexpected asset origin/state")
    digest = re.fullmatch(r"sha256:([a-f0-9]{64})", a.get("digest") or "")
    need(digest and type(a.get("size")) is int and 0 < a["size"] <= MAX_ZIP, "missing GitHub SHA-256 or excessive ZIP size")
    stamp = release.get("published_at")
    need(isinstance(stamp, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", stamp), "missing release timestamp")
    datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return {**{k: d[k] for k in ("id", "name", "description", "usage", "repo", "tags", "photos", "posterId")},
            "author": owner, "tag": tag, "version": version, "updatedAt": stamp,
            "asset": {"name": filename, "url": url, "size": a["size"], "sha256": digest[1]}}


def verify_zip(stream, wanted_id, version):
    with zipfile.ZipFile(stream) as z:
        entries = z.infolist()
        need(1 <= len(entries) <= 12_000, "ZIP entry limit")
        seen, parents, manifests, paths, expanded = {}, set(), [], [], 0
        for e in entries:
            raw = e.orig_filename
            path = raw[:-1] if raw.endswith("/") else raw
            parts = path.split("/")
            need(len(path) <= 1000 and len(parts) <= 45 and all(safe_component(p) for p in parts), "unsafe ZIP path")
            key = unicodedata.normalize("NFC", path).casefold()
            need(key not in seen and (e.is_dir() or key not in parents), "duplicate/conflicting ZIP path")
            ancestors = [key.rsplit("/", 1)[0]] if "/" in key else []
            while ancestors and "/" in ancestors[-1]:
                ancestors.append(ancestors[-1].rsplit("/", 1)[0])
            need(not any(seen.get(p) is False for p in ancestors), "file used as directory")
            parents.update(ancestors)
            seen[key] = e.is_dir()
            mode = (e.external_attr >> 16) & 0xFFFF
            need(stat.S_IFMT(mode) in {0, stat.S_IFREG, stat.S_IFDIR} and not e.external_attr & 0x400, "links or special files not allowed")
            need(e.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED} and not (e.flag_bits & 1), "unsupported/encrypted ZIP")
            expanded += e.file_size
            need(expanded <= MAX_EXPANDED and e.file_size <= MAX_ZIP and e.file_size <= max(1, e.compress_size) * 500, "unsafe expansion size or ratio")
            if not e.is_dir():
                need(Path(path).suffix.lower() not in BLOCKED, "native executable, launcher or OS script in package")
                paths.append(parts)
                if parts[-1].casefold() == "mod.jsonc":
                    manifests.append((parts, e))
        need(len(manifests) == 1, "expected exactly one MOD manifest")
        parts, item = manifests[0]
        need(len(parts) <= 2 and parts[-1] == "mod.jsonc" and item.file_size <= 256 * 1024, "invalid root or manifest size")
        if len(parts) == 2:
            need(all(p[0] == parts[0] for p in paths), "multiple package roots")
        raw = z.read(item).decode("utf-8-sig")
        cleaned = STRING_OR_COMMENT.sub(lambda m: m[0] if m[0].startswith('"') else " ", raw)
        manifest = load_json(cleaned)
        need(type(manifest) is dict and manifest.get("id") == wanted_id and manifest.get("version") == version, "ZIP manifest ID/version mismatch")
        allowed = {"format","id","name","version","author","description","api_version","game_versions","requires","conflicts","load_after","load_before","server"}
        need(set(manifest) <= allowed and type(manifest.get("format")) is int and manifest["format"] == 1, "unsupported manifest format")
        for field in ("author", "api_version"):
            need(checked_text(manifest.get(field), 1024), "missing required manifest field")
        for field in ("name", "description"):
            if field == "description" and field not in manifest:
                continue
            val = manifest.get(field)
            need(checked_text(val, 8192, True) or (type(val) is dict and val and all(checked_text(k, 64) and checked_text(v, 8192, True) for k,v in val.items())), "invalid localized manifest text")
        for field in ("game_versions", "requires", "conflicts", "load_after", "load_before"):
            if field in manifest:
                values = manifest[field]
                need(type(values) is list and all(checked_text(v, 128) for v in values), "invalid manifest list")
                if field != "game_versions":
                    need(len(set(values)) == len(values) and wanted_id not in values and all(re.fullmatch(ID, v) for v in values), "invalid dependency ID")
        if "server" in manifest:
            server = manifest["server"]
            need(type(server) is dict and set(server) <= {"entry","tuning"}, "invalid server module descriptor")
            for value in server.values():
                need(type(value) is str and len(value) <= 1000 and all(safe_component(p) for p in value.replace("\\", "/").split("/")), "unsafe server module reference")


def inspect_asset(record):
    a = record["asset"]
    req = urllib.request.Request(a["url"], headers={"User-Agent": "WTOffline-Workshop-Catalog/1", "Accept-Encoding": "identity"})
    with tempfile.TemporaryFile() as staging, urllib.request.build_opener(AssetRedirect()).open(req, timeout=35) as response:
        sha, n = hashlib.sha256(), 0
        while chunk := response.read(512 * 1024):
            n += len(chunk)
            need(n <= a["size"], "download larger than declared")
            staging.write(chunk)
            sha.update(chunk)
        need(n == a["size"] and sha.hexdigest() == a["sha256"], "downloaded bytes differ from GitHub digest")
        staging.seek(0)
        verify_zip(staging, record["id"], record["version"])


def resolve(d, old, lookup=api, inspect=inspect_asset):
    current = release_record(d, lookup(d["repo"]), lookup(d["repo"], "/releases/latest"))
    if old is not None and old["repo"] == d["repo"]:
        a, b = [tuple(map(int, e["version"].split("."))) for e in (old, current)]
        need(b >= a, "stable version rollback denied")
        if b == a:
            need(old["asset"] == current["asset"] and old["tag"] == current["tag"], "same version was replaced; publish a new version")
            return current
    inspect(current)
    return current


def build(approved, previous, resolver=resolve):
    old = {m["id"]: m for m in previous["mods"]}
    out = []
    for d in approved:
        prior = old.get(d["id"])
        try:
            record = resolver(d, prior)
        except (ValueError, KeyError, TypeError, RecursionError, RuntimeError, zipfile.BadZipFile, OSError, EOFError) as exc:
            # One author's failure must not block other updates or a maintainer delisting.
            # Keep the last digest-locked record ONLY for the same approved publisher.
            print("Not indexed: " + d["id"] + " (" + type(exc).__name__ + ")", file=sys.stderr)
            if prior and prior["repo"] == d["repo"]:
                out.append(prior)
        else:
            out.append(record)
    return {"schema": 1, "mods": out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate approved snapshots only; do not contact GitHub")
    opts = parser.parse_args()
    approved = snapshots(ROOT / "approved")
    if opts.check:
        print(f"{len(approved)} valid reviewed snapshots.")
        return
    path = ROOT / "catalog.json"
    previous = load_json(path.read_bytes())
    result = build(approved, previous)
    data = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    need(len(data) <= MAX_INDEX, "index exceeds client limit")
    if path.read_bytes() != data:
        with tempfile.NamedTemporaryFile(dir=ROOT, prefix=".index-", delete=False) as tmp:
            candidate = Path(tmp.name)
            try:
                tmp.write(data)
            except BaseException:
                tmp.close()
                candidate.unlink(missing_ok=True)
                raise
        try:
            candidate.replace(path)
        finally:
            candidate.unlink(missing_ok=True)
    print(f"{len(result['mods'])} catalog items; {len(approved)} reviewed snapshots.")


if __name__ == "__main__":
    main()
