#!/usr/bin/env bash
# Assemble the dnf repository published on GitHub Pages.
#
#   build-site.sh <site-dir> <base-url>
#
# The site holds metadata only: scripts/repodata.py indexes the RPMs of the
# newest 3 releases of every package into <site-dir>/<arch>/repodata, with
# each package's location set to its GitHub release download URL, so dnf
# downloads the RPMs from the releases. repomd.xml is signed with the key
# whose fingerprint is in $GPG_FINGERPRINT (already imported). Needs GH_REPO.
set -euo pipefail

site=$1 base_url=${2%/}
: "${GPG_FINGERPRINT:?GPG_FINGERPRINT must be set}"
here=$(dirname "$(readlink -f "$0")")

rm -rf "$site"
mkdir -p "$site"
listing=$(mktemp)
trap 'rm -f "$listing"' EXIT
python3 "$here/repodata.py" "$site" --keep 3 --list "$listing"

for dir in "$site"/*/; do
  gpg --batch --yes --local-user "$GPG_FINGERPRINT" --detach-sign --armor "$dir/repodata/repomd.xml"
done

gpg --batch --armor --export "$GPG_FINGERPRINT" > "$site/RPM-GPG-KEY-vintoware-rpm"

cat > "$site/vintoware.repo" <<EOF
[vintoware]
name=vintoware RPM packages
baseurl=$base_url/\$basearch/
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=$base_url/RPM-GPG-KEY-vintoware-rpm
metadata_expire=6h
EOF

{
  echo '<!doctype html><meta charset="utf-8"><title>vintoware RPM repository</title>'
  echo '<h1>vintoware RPM repository</h1>'
  echo '<pre>sudo dnf config-manager addrepo --from-repofile='"$base_url"'/vintoware.repo'
  echo 'sudo dnf install &lt;package&gt;</pre>'
  echo '<ul>'
  while read -r rel url; do
    echo "<li><a href=\"$url\">$rel</a></li>"
  done < "$listing"
  echo '</ul>'
} > "$site/index.html"
touch "$site/.nojekyll"
echo "site ready: $(wc -l < "$listing") RPMs"
