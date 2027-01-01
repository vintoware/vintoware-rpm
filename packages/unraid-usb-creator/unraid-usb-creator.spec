# Built from the source of vintoware/usb-creator-next, a fork of Unraid's
# unraid/usb-creator-next, against Fedora's Qt. The upstream values below are
# rewritten by ./update from the fork's latest GitHub release -- edit by hand
# only for packaging fixes (and bump Release when you do).
%global commit 9b907418d7613d323811f375533002ab1aee8af2
%global upstream_version 2.0.11.1-unraid.1-vintoware.1

Name:           unraid-usb-creator
Version:        2.0.11.1.unraid1.1
Release:        1
Summary:        Write Unraid OS to a USB flash drive (unofficial build)
# The app and drivelist: Apache-2.0. Statically linked: libarchive and yescrypt
# (BSD-2-Clause), xz (0BSD), zlib (Zlib), zstd (BSD-3-Clause), libusb
# (LGPL-2.1-or-later). Embedded, to be written to the drive: syslinux
# (GPL-2.0-or-later). Roboto fonts: Apache-2.0.
License:        Apache-2.0 AND BSD-2-Clause AND 0BSD AND Zlib AND BSD-3-Clause AND LGPL-2.1-or-later AND GPL-2.0-or-later
URL:            https://github.com/vintoware/usb-creator-next
ExclusiveArch:  x86_64 aarch64

# The build fetches the repository at %%{commit} and, at the commits it pins,
# its submodules (the libraries above), so there is no Source for them.
Source0:        com.limetech.unraid-usb-creator.policy

BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  git-core
BuildRequires:  cmake >= 3.22
BuildRequires:  ninja-build
BuildRequires:  pkgconf-pkg-config
BuildRequires:  cmake(Qt6Core) >= 6.9
BuildRequires:  cmake(Qt6DBus)
BuildRequires:  cmake(Qt6Gui)
BuildRequires:  cmake(Qt6LinguistTools)
BuildRequires:  cmake(Qt6Network)
BuildRequires:  cmake(Qt6Quick)
BuildRequires:  cmake(Qt6Svg)
BuildRequires:  gnutls-devel
BuildRequires:  libcurl-devel
BuildRequires:  libidn2-devel
BuildRequires:  liburing-devel
BuildRequires:  nettle-devel
BuildRequires:  systemd-devel
# lsblk, which the build checks for.
BuildRequires:  util-linux
BuildRequires:  desktop-file-utils
BuildRequires:  libappstream-glib
# %%check starts the app.
BuildRequires:  xorg-x11-server-Xvfb
BuildRequires:  xorg-x11-xauth
BuildRequires:  dejavu-sans-fonts
BuildRequires:  python3

# QML modules the app imports (QtQuick, Controls, Layouts, Qt.labs); rpm sees
# only the libraries it links.
Requires:       qt6-qtdeclarative%{?_isa}
# lsblk lists the drives; pkexec runs the app as root, with the policy below.
Requires:       util-linux
Requires:       /usr/bin/pkexec
Requires:       hicolor-icon-theme
Recommends:     qt6-qtwayland%{?_isa}
Recommends:     xdg-desktop-portal

%description
Writes Unraid OS to a USB flash drive, and sets the server name, network and
Wi-Fi before the first boot. It shows the GUID an Unraid licence is bound to
for each drive.

This is an unofficial build of Unraid USB Creator for Fedora, from a fork that
adds Linux aarch64 support. Its update check is off; updates arrive through
dnf.

%prep
%setup -q -c -T
git init -q src
git -C src fetch -q --depth 1 %{url} %{commit}
git -C src -c advice.detachedHead=false checkout -q FETCH_HEAD
test "$(git -C src rev-parse HEAD)" = %{commit}
# The app's version is `git describe`'s, and the shallow fetch has no tags.
git -C src tag v%{upstream_version}
# Keep the edit below out of it (it would say "-dirty").
git -C src update-index --assume-unchanged src/CMakeLists.txt
# Fetches the submodules, and checks each against the tag the project expects.
sh src/debian/fetch-vendor-deps.sh
# Use Fedora's libcurl, which gets its TLS fixes through dnf. The bundled one
# does not compile against nettle 4 either (Fedora 45 and later).
grep -qF '    include(dependencies/curl.cmake)' src/src/CMakeLists.txt
sed -i 's|^    include(dependencies/curl.cmake)|    find_package(CURL REQUIRED)|' src/src/CMakeLists.txt

%build
# Keep the static libraries' symbols private. Exported, the app's zlib and zstd
# would replace Fedora's inside libcurl, Qt and libpng, for some functions only.
export LDFLAGS="%{build_ldflags} -Wl,--exclude-libs,ALL"
# BUILD_SHARED_LIBS: Fedora's macro turns it on, which would build the bundled
# libraries shared. GENERATE_COUNTRIES_FROM_REGDB would download a list that is
# not pinned to a version; without it the app uses the one in its source.
%cmake -S src/src -G Ninja \
  -DCMAKE_BUILD_TYPE=MinSizeRel \
  -DBUILD_SHARED_LIBS=OFF \
  -DENABLE_CHECK_VERSION=OFF \
  -DGENERATE_COUNTRIES_FROM_REGDB=OFF
%cmake_build

%install
%cmake_install
install -Dm 0644 %{SOURCE0} \
  %{buildroot}%{_datadir}/polkit-1/actions/com.limetech.unraid-usb-creator.policy
# Opens Raspberry Pi boards in USB boot mode to every user. Nothing here
# writes to those.
rm %{buildroot}%{_prefix}/lib/udev/rules.d/99-rpiboot.rules

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/com.limetech.unraid-usb-creator.desktop
appstream-util validate-relax --nonet \
  %{buildroot}%{_metainfodir}/com.limetech.unraid-usb-creator.metainfo.xml
! nm -D --defined-only %{buildroot}%{_bindir}/unraid-usb-creator |
  grep -E ' (inflate|deflate|crc32|ZSTD_|lzma_|archive_)'
# The app asks for root only if a policy names its own path.
grep -qF 'exec.path">%{_bindir}/unraid-usb-creator<' %{SOURCE0}
# Start the app and have it capture its first two screens, as the project's CI
# does: this loads every QML module the wizard needs.
export HOME=$PWD/check-home XDG_RUNTIME_DIR=$PWD/check-run
install -d -m 0700 "$HOME" "$XDG_RUNTIME_DIR"
timeout 120 xvfb-run -a env QT_QPA_PLATFORM=xcb QT_QUICK_BACKEND=software \
  %{buildroot}%{_bindir}/unraid-usb-creator \
  --enable-language-selection --e2e-capture-dir "$PWD/capture"
python3 src/e2e/docs/verify_manifest.py capture/manifest.jsonl --expected-frames 2

%files
%license src/license.txt src/LICENSE
%doc src/README.md
%{_bindir}/unraid-usb-creator
%{_datadir}/applications/com.limetech.unraid-usb-creator.desktop
%{_datadir}/icons/hicolor/scalable/apps/unraid-usb-creator.svg
%{_datadir}/polkit-1/actions/com.limetech.unraid-usb-creator.policy
%{_metainfodir}/com.limetech.unraid-usb-creator.metainfo.xml

%changelog
* Fri Jan 01 2027 vintoware <141831576+vintoware@users.noreply.github.com> - 2.0.11.1.unraid1.1-1
- Initial package of Unraid USB Creator 2.0.11.1-unraid.1-vintoware.1
