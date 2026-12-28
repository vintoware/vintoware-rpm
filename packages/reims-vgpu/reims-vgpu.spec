# Built from upstream's source at the weekly release tag's commit, the way
# upstream's own Arch Linux package (os/pkg/reims-vgpu/PKGBUILD) builds it:
# scripts/install-ctl.sh builds reims-ctl, reims-ctl-gui, reims-util (x86_64)
# and the QEMU fork with reims-vgpu's GPU device into a staging directory, and
# .github/release.sh lays them out as the release archive's tree. Upstream signs
# neither commits nor release files, so ./update pins the commit of the latest
# (non-pre-release) release, and %%prep checks out exactly that commit. The
# upstream values below are rewritten by ./update -- edit by hand only for
# packaging fixes (and bump Release when you do).
%global commit 5b25cbd3506452db2c25e554fe6e84d7135b5726
%global upstream_version 2026-12-28.5b25cbd

%global appdir %{_libdir}/reims-vgpu
%ifarch x86_64
%global platform linux-x86_64
%global qemu_system qemu-system-x86_64
%else
%global platform linux-arm64
%global qemu_system qemu-system-aarch64
%endif

# Built with the compilers' own flags, as upstream builds it, not Fedora's:
# the Rust toolchain is upstream's pinned nightly (rustup), and QEMU, SDL3 and
# the C parts of the crates build with upstream's settings.
%undefine _auto_set_build_flags
%global _hardened_build 0
%global _package_note_flags %{nil}
# No debuginfo package: the binaries are stripped.
%global debug_package %{nil}
# The private tree's QEMU provides nothing to the rest of the system.
%global __provides_exclude_from ^%{appdir}/
# Leave the shebangs of the scripts in QEMU's tree as QEMU installs them.
%global __brp_mangle_shebangs %{nil}

Name:           reims-vgpu
Version:        2026.12.28
Release:        3
Summary:        Virtual GPU for macOS VMs on QEMU, with reims-ctl to create and run them
# reims-vgpu: GPL-2.0-or-later OR LGPL-3.0-or-later. QEMU (bundled fork, with
# its firmware images): GPL-2.0-only and the licences in its COPYING/LICENSE.
# Rust crates statically linked into reims-ctl, reims-ctl-gui and reims-util:
# mostly MIT OR Apache-2.0.
License:        (GPL-2.0-or-later OR LGPL-3.0-or-later) AND GPL-2.0-only AND GPL-2.0-or-later AND LGPL-2.1-or-later AND BSD-2-Clause-Patent AND MIT AND Apache-2.0
URL:            https://github.com/steelbrain/reims-vgpu
ExclusiveArch:  x86_64 aarch64

# The build fetches upstream's repository at %%{commit} (with its vendor/qemu
# submodule), the Rust toolchain rust-toolchain.toml pins, crates from
# crates.io and the git dependencies Cargo.toml and Cargo.lock pin, and QEMU's
# meson subprojects at the commits their wraps name. There are no Source files.

# The desktop app froze on KWin at its first frame in which nothing changed.
# Upstream has no fix as of 2026-12-28. Drop this once it does: %%prep fails
# where the patch no longer applies.
Patch0:         gui-wayland-empty-damage.patch

# scripts/install-ctl.sh's list for Fedora (it checks each with
# rpm -q --whatprovides and would try `sudo dnf install` for a missing one).
BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  make
BuildRequires:  git
BuildRequires:  curl
BuildRequires:  ca-certificates
BuildRequires:  pkgconf-pkg-config
BuildRequires:  python3
BuildRequires:  ninja-build
BuildRequires:  flex
BuildRequires:  bison
BuildRequires:  bzip2
BuildRequires:  cmake
BuildRequires:  binutils
BuildRequires:  clang
BuildRequires:  glib2-devel
BuildRequires:  pixman-devel
BuildRequires:  libslirp-devel
BuildRequires:  zlib-devel
BuildRequires:  libfdt-devel
BuildRequires:  pipewire-devel
BuildRequires:  pulseaudio-libs-devel
BuildRequires:  alsa-lib-devel
BuildRequires:  libusb1-devel
BuildRequires:  spice-server-devel
BuildRequires:  gnutls-devel
BuildRequires:  vulkan-loader
BuildRequires:  vulkan-tools
BuildRequires:  libX11-devel
BuildRequires:  libXext-devel
BuildRequires:  libXrandr-devel
BuildRequires:  libXcursor-devel
BuildRequires:  libXi-devel
BuildRequires:  libXfixes-devel
BuildRequires:  libXScrnSaver-devel
BuildRequires:  libXtst-devel
BuildRequires:  libxkbcommon-devel
BuildRequires:  wayland-devel
BuildRequires:  libdecor-devel
BuildRequires:  libglvnd-devel
BuildRequires:  mesa-libgbm-devel
BuildRequires:  libdrm-devel
BuildRequires:  dbus-devel
BuildRequires:  systemd-devel
BuildRequires:  gtk3-devel
# Beyond install-ctl.sh's list: rustup for the pinned toolchain, and what the
# build and release.sh run.
BuildRequires:  rustup
BuildRequires:  diffutils
BuildRequires:  findutils
BuildRequires:  file
BuildRequires:  tar
BuildRequires:  gzip
BuildRequires:  glibc-common
BuildRequires:  systemd-rpm-macros
BuildRequires:  desktop-file-utils

# The library opens Vulkan (and VA-API for the guest's video) at run time, so
# rpm finds no dependency on them. vulkaninfo goes into `reims-ctl report`.
Requires:       vulkan-loader
Requires:       vulkan-tools
Recommends:     mesa-vulkan-drivers
Recommends:     libva
Recommends:     mesa-va-drivers
Requires:       hicolor-icon-theme
# reims-ctl-gui opens these as it runs (the archive's THIRD-PARTY.txt), so rpm
# finds no dependency on them either; a desktop has its own. The portal shows
# its file dialogs.
Recommends:     libwayland-client
Recommends:     libX11
Recommends:     libX11-xcb
Recommends:     libxcb
Recommends:     libXcursor
Recommends:     libXi
Recommends:     libxkbcommon-x11
Recommends:     xdg-desktop-portal

%description
reims-vgpu is a virtual GPU for macOS VMs. It gives x86-64 macOS guests on
x86-64 Linux, and arm64 macOS guests on arm64 Linux (and emulated on x86-64),
accelerated graphics on the host GPU's Vulkan driver. The guest's drivers are
added to the VM's boot image by reims-ctl, so nothing needs installing in the
guest.

This package holds reims-ctl, a tool that creates and runs macOS VMs (it
downloads macOS from Apple), reims-ctl-gui, its desktop app, reims-util on
x86-64, and the build of QEMU with reims-vgpu's device that they run.

%prep
%setup -q -c -T
git init -q src
git -C src fetch -q --depth 1 %{url} %{commit}
git -C src -c advice.detachedHead=false checkout -q FETCH_HEAD
test "$(git -C src rev-parse HEAD)" = %{commit}
# The version the binaries report is the commit's (release.sh version).
test "$(src/.github/release.sh version)" = %{upstream_version}
git -C src apply %{PATCH0}
# reims-ctl and the library, which the patch leaves alone, are stamped with the
# commit, and with -dirty where git sees a changed file.
git -C src update-index --assume-unchanged \
  crates/reims-ctl-gui/vendor/iced_tiny_skia/src/window/compositor.rs
test -z "$(git -C src status --porcelain --untracked-files=no)"

%build
export HOME=$PWD/home CARGO_HOME=$PWD/cargo-home RUSTUP_HOME=$PWD/rustup-home
mkdir -p "$HOME"
export PATH=$CARGO_HOME/bin:$PATH
# rustup into the build directory; install-ctl.sh then installs the toolchain
# rust-toolchain.toml pins.
rustup-init -y -q --no-modify-path --profile minimal --default-toolchain none
%{?_smp_build_ncpus:export CARGO_BUILD_JOBS=%{_smp_build_ncpus}}
# QEMU's configure fetches keycodemapdb and berkeley-softfloat/testfloat from
# QEMU's GitLab at the commits their wraps name: from QEMU's mirrors on GitHub
# instead, which hold the same commits, as upstream's release workflow does.
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=url.https://github.com/qemu/.insteadOf \
  GIT_CONFIG_VALUE_0=https://gitlab.com/qemu-project/
# A user's install into a staging directory, as upstream's release workflow
# runs it; the host's checks are for running VMs, not for building.
REIMS_INSTALL_SKIP_HOST_CHECKS=1 \
  XDG_DATA_HOME=$PWD/stage/data XDG_CACHE_HOME=$PWD/stage/cache \
  XDG_CONFIG_HOME=$PWD/stage/config \
  CARGO_INSTALL_ROOT=$PWD/stage/cargo CARGO_TARGET_DIR=$PWD/target \
  REIMS_VGPU_VERSION=%{upstream_version} \
  src/scripts/install-ctl.sh --yes
src/.github/release.sh package %{platform} %{upstream_version} "$PWD/stage" "$PWD/out" >/dev/null
# The release workflow's own check of the archive, unpacked with no install.
# Its GLIBC_FLOOR is the glibc of Debian 13, where upstream builds its
# archives; these binaries are built against this system's glibc, which rpm's
# libc.so.6(GLIBC_*) requirements then name, so the floor is this glibc.
glibc=$(getconf GNU_LIBC_VERSION)
sed -i "s/^GLIBC_FLOOR=.*/GLIBC_FLOOR=${glibc#glibc }/" src/.github/release.sh
grep -qxF "GLIBC_FLOOR=${glibc#glibc }" src/.github/release.sh
# Nor does its list of the libraries every distribution has under one name
# (LINUX_LIBRARIES) apply: Fedora's QEMU build links more (libbz2.so.1,
# libsasl2, lzo, libcacard), and rpm requires each by its soname. The check
# still loads every program with every library and symbol bound (ldd -r).
grep -qxF '    known_libraries "$root" || bad=1' src/.github/release.sh
sed -i '/^    known_libraries "\$root" || bad=1$/d' src/.github/release.sh
RUNNER_TEMP=$PWD src/.github/release.sh check \
  "$PWD/out/reims-vgpu-%{upstream_version}-%{platform}.tar.gz" %{platform} %{upstream_version}
rm -f out/*.tar.gz

%install
tree=out/reims-vgpu-%{upstream_version}-%{platform}
install -d %{buildroot}%{_libdir}
cp -a "$tree" %{buildroot}%{appdir}
# reims-ctl builds no update of its own for a system's package: `update`
# names this command instead (crates/reims-ctl/src/install.rs, packaged).
cat > %{buildroot}%{appdir}/packaged.toml <<'EOF'
# The reims-vgpu RPM: dnf's updates replace reims-ctl and its QEMU.
update = "sudo dnf upgrade reims-vgpu"
EOF
find %{buildroot}%{appdir} -type d -exec chmod 0755 {} + \
  -o -type f -perm /0111 -exec chmod 0755 {} + \
  -o -type f -exec chmod 0644 {} +

# reims-ctl finds its QEMU beside its own binary's real path, so /usr/bin
# holds links into the tree.
install -d %{buildroot}%{_bindir}
for b in reims-ctl reims-ctl-gui reims-util; do
  if [ -e %{buildroot}%{appdir}/bin/$b ]; then
    ln -s ../%{_lib}/reims-vgpu/bin/$b %{buildroot}%{_bindir}/$b
  fi
done

# The app menu's entry for reims-ctl-gui, as reims-ctl writes it for installs
# that are no system's package (crates/reims-ctl/src/app_entry.rs), and its icon.
install -Dm 0644 src/crates/reims-vgpu-window/icon/reims-vgpu-256.png \
  %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/reims-vgpu.png
install -d %{buildroot}%{_datadir}/applications
cat > %{buildroot}%{_datadir}/applications/reims-ctl-gui.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=reims-ctl
Comment=Create and start macOS VMs
Exec=%{_bindir}/reims-ctl-gui
TryExec=%{_bindir}/reims-ctl-gui
Icon=reims-vgpu
Terminal=false
Categories=System;
StartupWMClass=reims-ctl-gui
EOF

# The hidden app entry install-ctl.sh writes for the VMs' windows (app ID
# reims-vgpu), so GNOME remembers whether a window may take its shortcuts.
cat > %{buildroot}%{_datadir}/applications/reims-vgpu.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=reims-vgpu
Comment=The windows of reims-ctl's VMs
Exec=%{_bindir}/reims-ctl
Icon=reims-vgpu
Terminal=true
NoDisplay=true
StartupWMClass=reims-vgpu
EOF

# The guest's memory reaches the GPU through /dev/udmabuf (reims-ctl doctor),
# whose module nothing else loads. systemd's rules give the device to the kvm
# group and to the user at the screen.
install -d %{buildroot}%{_modulesloaddir}
cat > %{buildroot}%{_modulesloaddir}/reims-vgpu.conf <<'EOF'
# The guest memory reaches the GPU through /dev/udmabuf (reims-ctl doctor).
udmabuf
EOF

%check
app=%{buildroot}%{appdir}
"$app/bin/reims-ctl" --version | grep -qF 'reims-ctl %{upstream_version} (%{commit})'
"$app/bin/reims-ctl-gui" --version | grep -qxF 'reims-ctl-gui %{upstream_version}'
desktop-file-validate %{buildroot}%{_datadir}/applications/*.desktop
"$app/qemu/bin/%{qemu_system}" -device help | grep -qF '"reims-graphics-pci"'
%ifarch x86_64
"$app/bin/reims-util" --version
"$app/qemu/bin/qemu-system-aarch64" -device help | grep -qF '"reims-graphics-pci"'
%endif
# Through the /usr/bin link, reims-ctl runs the tree's QEMU.
export HOME=$PWD/check-home XDG_DATA_HOME=$PWD/check-home/data XDG_CONFIG_HOME=$PWD/check-home/config \
  XDG_CACHE_HOME=$PWD/check-home/cache
mkdir -p "$HOME"
link=$PWD/check-bin/reims-ctl
mkdir -p "${link%/*}"
ln -sf "$app/bin/reims-ctl" "$link"
("$link" doctor 2>&1 || true) | tee doctor.txt
grep -F "$app/qemu/bin/%{qemu_system}" doctor.txt
# `update` refuses and names dnf's command, as packaged.toml says.
if "$link" update > update.txt 2>&1; then
  cat update.txt; echo 'reims-ctl update ran an update of its own' >&2; exit 1
fi
cat update.txt
grep -qF 'sudo dnf upgrade reims-vgpu' update.txt

%files
%license src/LICENSE src/LICENSES
%doc src/README.md src/docs/known-issues.md src/docs/qemu.md
%{appdir}
%{_bindir}/reims-ctl
%{_bindir}/reims-ctl-gui
%ifarch x86_64
%{_bindir}/reims-util
%endif
%{_datadir}/applications/reims-ctl-gui.desktop
%{_datadir}/applications/reims-vgpu.desktop
%{_datadir}/icons/hicolor/256x256/apps/reims-vgpu.png
%{_modulesloaddir}/reims-vgpu.conf

%changelog
* Mon Dec 28 2026 vintoware-rpm bot <noreply@github.com> - 2026.12.28-3
- Fix reims-ctl-gui freezing on KDE Plasma's Wayland session

* Mon Dec 28 2026 vintoware-rpm bot <noreply@github.com> - 2026.12.28-2
- Add reims-ctl-gui, the desktop app, to the app menu and to /usr/bin

* Mon Dec 28 2026 vintoware-rpm bot <noreply@github.com> - 2026.12.28-1
- Update to 2026-12-28.5b25cbd
- Release notes: https://github.com/steelbrain/reims-vgpu/releases/tag/2026-12-28.5b25cbd

* Tue Dec 22 2026 vintoware-rpm bot <noreply@github.com> - 2026.12.22-1
- Update to 2026-12-22.6f5b0c8
- Release notes: https://github.com/steelbrain/reims-vgpu/releases/tag/2026-12-22.6f5b0c8

* Mon Dec 14 2026 vintoware-rpm bot <noreply@github.com> - 2026.12.14-1
- Update to 2026-12-14.9260837
- Release notes: https://github.com/steelbrain/reims-vgpu/releases/tag/2026-12-14.9260837

* Thu Dec 10 2026 vintoware-rpm bot <noreply@github.com> - 2026.12.07-1
- Initial package of reims-vgpu 2026-12-07.abc5591
- Release notes: https://github.com/steelbrain/reims-vgpu/releases/tag/2026-12-07.abc5591
