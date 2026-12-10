# vintoware-rpm

A personal dnf repository for Fedora (x86_64 and aarch64). GitHub Actions builds signed
RPMs, then publishes them on GitHub Pages at <https://vintoware.github.io/vintoware-rpm/>.

| Package | Upstream | Updates |
|---|---|---|
| `superwhisper` | [Superwhisper for Linux](https://superwhisper.com) (unofficial repackage of the release archive) | automatic, from `https://tux.superwhisper.com/stable.json` |
| `clankerwatch` | [clankerwatch](https://github.com/nicholas-fedor/clankerwatch), Claude Code usage in the KDE Plasma panel (built from source) | automatic, from upstream's latest GitHub release |
| `grayjay-link` | [grayjay-link](https://github.com/vintoware/grayjay-link), open links in Grayjay Desktop from the KDE Plasma panel and Firefox | triggered by grayjay-link's release workflow; also from its latest GitHub release |
| `xcodegen` | [XcodeGen](https://github.com/yonaskolb/XcodeGen), generate Xcode projects from a `project.yml` spec (built from source) | automatic, from upstream's latest GitHub release |
| `reims-vgpu` | [reims-vgpu](https://github.com/steelbrain/reims-vgpu), a virtual GPU for macOS VMs on QEMU, with `reims-ctl` (built from source) | automatic, from upstream's latest (weekly) GitHub release |

## Install

```sh
sudo dnf config-manager addrepo --from-repofile=https://vintoware.github.io/vintoware-rpm/vintoware.repo
sudo dnf install superwhisper   # and/or clankerwatch, grayjay-link, xcodegen, reims-vgpu
```

Packages and repository metadata are GPG-signed (`gpgcheck=1`, `repo_gpgcheck=1`), and
dnf asks you to confirm the key on first use. After that, `sudo dnf upgrade` picks up new
versions.

## How it works

`.github/workflows/build.yml` runs every 3 hours, on every push to `main`, and on demand:

1. **check**: runs every `packages/<name>/update` hook. A hook bumps its spec when
   upstream has a newer version. If a hook changes anything, the job commits the change.
   `scripts/plan.py` then lists each package whose `<name>/<version>-<release>` has no
   GitHub release yet.
2. **build**: one job per package and architecture, in a `fedora:latest` container on
   native x86_64 and arm64 runners: `dnf builddep`, `spectool -g`, `rpmbuild -bb`,
   `rpmsign`.
3. **publish**: creates a GitHub release `<name>/<evr>` holding the RPMs. Then it
   collects the newest 3 releases of every package (older versions stay available for
   `dnf downgrade`), runs `createrepo_c`, signs `repomd.xml`, and deploys the site to
   GitHub Pages.

Manual runs (**Actions → Update, build and publish → Run workflow**) accept `force`, a
package directory to rebuild even though its version is already released, and
`republish`, which rebuilds the site without building anything.

## Adding a package

Create `packages/<name>/` containing:

- `<name>.spec`. It can use remote `SourceN:` URLs, which are fetched with `spectool`.
  Local sources sit next to the spec. Builds run on x86_64 and aarch64 unless the spec
  sets `ExclusiveArch`. `BuildArch: noarch` builds once and is published for both architectures.
- optionally, an executable `update` that rewrites the spec when upstream has a new
  version. It must exit non-zero if it can't verify what it downloaded. See
  `packages/superwhisper/update`. The check job has `minisign` and `cosign` available,
  and `GITHUB_TOKEN` set for GitHub API calls.

To ship a packaging-only change, bump `Release:` and push.

## superwhisper notes

- Installs to `/usr/lib64/superwhisper`, with `/usr/bin/superwhisper` as a wrapper. The
  in-app updater is disabled (`SUPERWHISPER_UPDATE_DISABLED=1`, as in upstream's own Nix
  package), so updates arrive only through dnf.
- `superwhisper.service` (a systemd user unit) is enabled for all users through a preset
  and starts with the graphical session. After a dnf upgrade, running instances restart.
  To opt out, run `systemctl --user disable superwhisper.service`.
- **If you used upstream's `curl … | sh` installer before**, run
  `~/.local/share/superwhisper/app/current/uninstall.sh` first. Its unit in
  `~/.config/systemd/user` would otherwise override the packaged one. Your settings,
  history and models are kept.
- GNOME: the Shell extension is installed system-wide. Enable it once with
  `gnome-extensions enable superwhisper@superwhisper.com`, then log out and back in.
- Hyprland: the app writes shortcut bindings that point at `~/.local/bin/superwhisper`.
  Run `ln -s /usr/bin/superwhisper ~/.local/bin/superwhisper` to make them work.
- `update` checks each new archive's size, its SHA-256 from the channel metadata, and its
  minisign signature against the pinned upstream key
  (`packages/superwhisper/superwhisper-release.pub`), all before it commits a bump. The
  build checks the SHA-256 again.

Superwhisper itself is proprietary software by Super Ultra, Inc. This repository holds
only the packaging, under the MIT license below.

## clankerwatch notes

- Built from upstream's release source archive (`clankerwatch.src.tar.gz`) as a static Go
  binary. Installs the daemon, its systemd user unit, the D-Bus activation file and the
  Plasma widget (`com.nickfedor.clankerwatch`). Then add **Clanker Watch** from the
  panel's **Add Widgets**. D-Bus starts the daemon when the widget loads, so there's
  nothing to enable. Running daemons restart after a dnf upgrade. Widget QML changes
  appear after a plasmashell restart (`systemctl --user restart plasma-plasmashell`).
- Settings go in `~/.config/clankerwatch/config.yaml`. The example is at
  `/usr/share/doc/clankerwatch/config.example.yaml`.
- `update` verifies each release's `checksums.txt` Sigstore bundle with cosign. The
  certificate must come from a GitHub Actions workflow in `nicholas-fedor/clankerwatch`
  running for that exact tag. The source archive's SHA-256 must match the signed
  checksums, and the build checks the SHA-256 again. Go modules are checked against
  `go.sum` and the Go checksum database.

## grayjay-link notes

- Pure Python (noarch). Installs `/usr/bin/grayjay-link`, the Plasma widget
  (`com.vintoware.grayjaylink`), its icon and the `grayjay-link:` URL handler. Add
  **Grayjay Link** from the panel's **Add Widgets**: the background helper runs while the
  widget exists, so there's no service to enable. Grayjay itself comes from Flathub.
- Releases trigger builds directly: grayjay-link's `release.yml` runs `packages/grayjay-link/update`
  and pushes the spec bump with a write deploy key ("grayjay-link release workflow"). The
  scheduled check covers any missed trigger.
- `update` verifies the release's `checksums.txt` Sigstore bundle with cosign. The
  certificate must come from grayjay-link's `release.yml` on `main`, for the exact commit the
  release tag points to. The source archive's SHA-256 must match the signed checksums, and
  the build checks the SHA-256 again and runs the test suite.

## xcodegen notes

- Built from source with Fedora's `swift-lang`. Installs `/usr/bin/xcodegen` and its
  presets in `/usr/share/xcodegen`. It generates `.xcodeproj` bundles; building them
  still needs Xcode on a Mac.
- The Swift runtime libraries xcodegen loads (about 80 MB, mostly ICU) are bundled in
  `/usr/lib64/xcodegen`, which the binary finds through its rpath. Swift has no stable ABI
  on Linux, and Fedora's `swift-lang-runtime` uses unversioned sonames in `/usr/lib64`, so
  linking against it would break on the next Fedora Swift update. Fedora's toolchain
  can't link the runtime statically. The package doesn't depend on `swift-lang-runtime`,
  and installing that package doesn't affect it.
- Linked with lld (ld.bfd puts this binary in one writable and executable segment), with
  full RELRO. `%check` fails the build if a writable and executable segment comes back.
- Upstream publishes no signed release artifacts. `update` resolves the release tag to
  its commit, requires GitHub to report that commit's signature as verified and the
  commit to be on upstream's default branch, and checks that the source archive for that
  commit reports the release's version. It pins the commit and the archive's SHA-256 in
  the spec, and the build checks the SHA-256 again. Swift dependencies are cloned at the
  git revisions pinned in upstream's `Package.resolved` (`--force-resolved-versions`).
- `%check` generates an iOS project from a minimal spec, with the source tree's presets
  moved aside, so a build only passes if the installed presets are found and applied.

## reims-vgpu notes

- Built from source the way upstream's own Arch Linux package for Reims OS builds it:
  `scripts/install-ctl.sh` builds `reims-ctl`, `reims-restore`, `reims-util` (x86_64 only)
  and upstream's QEMU fork with the reims-vgpu device, with the nightly Rust toolchain
  upstream pins, and `.github/release.sh` lays them out as the release archive's tree in
  `/usr/lib64/reims-vgpu`. `/usr/bin/reims-ctl` and the others link into it, and
  `reims-ctl` runs the QEMU beside it. Upstream's prebuilt Linux archives are built on
  Ubuntu and need its `libbz2.so.1.0`, so they don't run on Fedora as shipped.
- `reims-ctl update` doesn't build anything: the tree's `packaged.toml` makes it point to
  `sudo dnf upgrade reims-vgpu` instead. A running VM keeps its QEMU until it stops.
- x86_64 runs x86-64 macOS VMs on KVM and arm64 VMs emulated; aarch64 runs arm64 VMs on
  KVM. `reims-ctl` downloads macOS from Apple, and Ambrosia (the arm64 firmware) at the
  version and SHA-256 it pins, as VMs need them.
- The package loads the `udmabuf` module at boot (`/usr/lib/modules-load.d/reims-vgpu.conf`;
  run `sudo modprobe udmabuf` once after installing). To use it over SSH, join the `kvm`
  group (`sudo usermod -aG kvm $USER`). The package leaves out the host settings that
  `install-ctl.sh` asks about: the udev rule that gives every USB device to the `kvm`
  group for passthrough, `vm.max_map_count` for NVIDIA GPUs, and MGLRU's `min_ttl_ms`.
  `reims-ctl doctor` checks them and says what to change.
- Only the latest release is packaged, never the daily nightly pre-releases. The RPM
  version is the release's date (`2026-12-07.abc5591` becomes `2026.12.07`).
- Upstream signs neither commits nor release files, so there's nothing to verify
  cryptographically. `update` requires upstream's release workflow
  (`github-actions[bot]`) to have published the release, not as a pre-release. The tag
  must resolve to a commit whose hash and UTC committer date match the tag's name, and
  that commit must be on upstream's default branch. The spec pins the full commit hash.
  The build fetches exactly that commit, and the submodule commit and dependency
  revisions it pins (`Cargo.lock`, QEMU's wraps, `rust-toolchain.toml`).
- The build runs upstream's own check of the release tree. `%check` also requires that
  each QEMU has the `reims-graphics-pci` device, that `reims-ctl doctor` finds the
  packaged QEMU through the `/usr/bin` link, and that `reims-ctl update` refuses with the
  `dnf` command.

## Maintenance

- The signing key lives only in the `GPG_PRIVATE_KEY` repository secret, and its
  fingerprint in the `GPG_FINGERPRINT` repository variable. To rotate it, generate a new
  key, update both, and run the workflow with `republish`. Users then re-import the key.
- GitHub turns off scheduled workflows in repositories with no activity for 60 days. If
  that happens, re-enable the workflow from the Actions tab.
