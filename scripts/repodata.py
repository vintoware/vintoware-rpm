#!/usr/bin/env python3
"""Write the dnf repository's metadata for the RPMs in this repository's GitHub releases.

    repodata.py <site-dir> [--keep N]

Release tags are `<name>/<evr>`. For the newest N releases of each name (3 by
default; older ones are left out of the repository), every *.rpm asset is
indexed into <site-dir>/<arch>/repodata (noarch RPMs into both architectures).
The RPMs themselves stay in the releases: each package's location in the
metadata is its release's download URL (`xml:base`), so dnf fetches it from
GitHub and the site holds metadata only. This keeps the site far below GitHub
Pages' 1 GB limit, whatever the size of the RPMs.

Only each RPM's lead, signature and header are downloaded (HTTP range
requests): that is all the metadata describes. The package's checksum and size
come from GitHub's own SHA-256 digest of the asset. An asset without one is
downloaded whole and hashed instead.

Needs GH_REPO (owner/name) and, for the API's rate limit, GH_TOKEN or
GITHUB_TOKEN. Prints the site-relative path and download URL of each RPM, one
per line, to the file named by --list, for the site's index page.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request

import createrepo_c as cr

from rpmheader import header_only

USER_AGENT = "vintoware-rpm-repodata"
ARCHES = ("x86_64", "aarch64")


def request(url, api=False):
    headers = {"User-Agent": USER_AGENT}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120)


def releases(repo):
    page = 1
    while True:
        with request(f"https://api.github.com/repos/{repo}/releases?per_page=100&page={page}", api=True) as r:
            batch = json.loads(r.read())
        yield from batch
        if len(batch) < 100:
            return
        page += 1


def sha256_of_download(url):
    digest = hashlib.sha256()
    with request(url) as r:
        while chunk := r.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def package(asset, base, workdir):
    url = asset["browser_download_url"]
    path = os.path.join(workdir, asset["name"])
    with open(path, "wb") as f:
        f.write(header_only(url, asset["size"], USER_AGENT))
    pkg = cr.package_from_rpm(path, cr.SHA256, asset["name"], base, 10)
    os.unlink(path)

    digest = asset.get("digest") or ""
    if digest.startswith("sha256:") and re.fullmatch(r"[0-9a-f]{64}", digest[7:]):
        sha256 = digest[7:]
    else:
        print(f"  {asset['name']}: no SHA-256 from GitHub; hashing the download", flush=True)
        sha256 = sha256_of_download(url)
    pkg.pkgId = sha256
    pkg.checksum_type = "sha256"
    pkg.size_package = asset["size"]
    updated = datetime.datetime.fromisoformat(asset["updated_at"].replace("Z", "+00:00"))
    pkg.time_file = int(updated.timestamp())
    if asset["name"] != f"{pkg.nvra()}.rpm":
        raise SystemExit(f"{asset['name']}: holds {pkg.nvra()}")
    return pkg


def write_repodata(directory, packages):
    repodata = os.path.join(directory, "repodata")
    os.makedirs(repodata)
    packages.sort(key=lambda p: (p.name, p.arch, p.location_base, p.location_href))
    files = {
        "primary": cr.PrimaryXmlFile,
        "filelists": cr.FilelistsXmlFile,
        "other": cr.OtherXmlFile,
    }
    repomd = cr.Repomd()
    for kind, cls in files.items():
        path = os.path.join(repodata, f"{kind}.xml.zst")
        xml = cls(path, cr.ZSTD_COMPRESSION)
        xml.set_num_of_pkgs(len(packages))
        for pkg in packages:
            xml.add_pkg(pkg)
        xml.close()
        record = cr.RepomdRecord(kind, path)
        record.fill(cr.SHA256)
        record.rename_file()
        repomd.set_record(record)
    repomd.set_revision(str(int(datetime.datetime.now(datetime.timezone.utc).timestamp())))
    with open(os.path.join(repodata, "repomd.xml"), "w") as f:
        f.write(repomd.xml_dump())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("site")
    parser.add_argument("--keep", type=int, default=3)
    parser.add_argument("--list", help="write `<arch>/<file> <url>` lines here")
    args = parser.parse_args()
    repo = os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        raise SystemExit("GH_REPO must be set")

    selected, seen = [], {}
    published = [r for r in releases(repo) if not r["draft"] and "/" in r["tag_name"]]
    published.sort(key=lambda r: r["created_at"], reverse=True)
    for release in published:
        name = release["tag_name"].split("/", 1)[0]
        if seen.get(name, 0) < args.keep:
            seen[name] = seen.get(name, 0) + 1
            selected.append(release)

    by_arch = {arch: [] for arch in ARCHES}
    listing = []
    with tempfile.TemporaryDirectory() as workdir:
        for release in selected:
            tag = release["tag_name"]
            base = f"https://github.com/{repo}/releases/download/{urllib.parse.quote(tag, safe='/')}/"
            assets = [a for a in release["assets"] if a["name"].endswith(".rpm") and a["state"] == "uploaded"]
            print(f"{tag}: {len(assets)} RPMs", flush=True)
            for asset in assets:
                pkg = package(asset, base, workdir)
                arches = ARCHES if pkg.arch == "noarch" else (pkg.arch,)
                if pkg.arch != "noarch" and pkg.arch not in ARCHES:
                    print(f"  skipping {asset['name']} ({pkg.arch})", flush=True)
                    continue
                for arch in arches:
                    by_arch[arch].append(pkg)
                    listing.append(f"{arch}/{asset['name']} {asset['browser_download_url']}")

    if not any(by_arch.values()):
        raise SystemExit("no RPMs found in the releases")
    for arch, packages in by_arch.items():
        if packages:
            write_repodata(os.path.join(args.site, arch), packages)
            print(f"{arch}: {len(packages)} packages", flush=True)
    if args.list:
        with open(args.list, "w") as f:
            f.write("".join(line + "\n" for line in sorted(listing)))


if __name__ == "__main__":
    sys.exit(main())
