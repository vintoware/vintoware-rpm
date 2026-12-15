#!/usr/bin/env python3
"""Download a mirrored package's upstream RPMs and check them.

    mirror.py <packages/NAME/mirror.json> <out-dir>

A package directory with a mirror.json instead of a spec redistributes RPMs
built upstream; its update hook writes the file:

    {"name": "...", "version": "...", "release": "...", "upstream": "<url>",
     "rpms": [{"file": "<name>-<version>-<release>.<arch>.rpm", "arch": "...",
               "url": "...", "size": N, "sha256": "..."}, ...]}

Each RPM goes to <out-dir>/<arch>/<file> once its size and SHA-256 match
mirror.json, rpm finds its header and payload digests intact, and its header
names the package, version, release and architecture of its file name. The
build job then signs them with the repository's key like the RPMs it builds.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request

USER_AGENT = "vintoware-rpm-mirror"


def download(url, path, size):
    digest = hashlib.sha256()
    got = 0
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=300) as response, open(path + ".part", "wb") as out:
        while chunk := response.read(4 << 20):
            got += len(chunk)
            if got > size:
                raise SystemExit(f"{url}: larger than {size} bytes")
            digest.update(chunk)
            out.write(chunk)
    if got != size:
        raise SystemExit(f"{url}: {got} bytes, not {size}")
    os.rename(path + ".part", path)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mirror")
    parser.add_argument("out")
    args = parser.parse_args()
    with open(args.mirror) as f:
        mirror = json.load(f)
    version, release = mirror["version"], mirror["release"]

    for rpm in mirror["rpms"]:
        name, arch = rpm["file"], rpm["arch"]
        if "/" in name or not re.fullmatch(r"[^/]+-" + re.escape(f"{version}-{release}.{arch}.rpm"), name):
            raise SystemExit(f"{name}: not an RPM of {version}-{release} for {arch}")
        os.makedirs(os.path.join(args.out, arch), exist_ok=True)
        path = os.path.join(args.out, arch, name)
        print(f"downloading {rpm['url']} ({rpm['size']} bytes)", flush=True)
        sha256 = download(rpm["url"], path, rpm["size"])
        if sha256 != rpm["sha256"]:
            raise SystemExit(f"{name}: SHA-256 {sha256}, not {rpm['sha256']}")
        # Upstream's RPMs are unsigned: check the header and payload digests only.
        subprocess.run(["rpmkeys", "--checksig", "--nosignature", path], check=True)
        nvra = subprocess.run(["rpm", "-qp", "--nosignature", "--qf", "%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}", path],
                              check=True, capture_output=True, text=True).stdout
        if f"{nvra}.rpm" != name:
            raise SystemExit(f"{name}: its header names {nvra}")
        print(f"{name}: SHA-256 and digests match", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
