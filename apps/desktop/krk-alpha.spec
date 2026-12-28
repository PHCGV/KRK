Name: krk-alpha
Version: 3.0.0
Release: 0.1.alpha%{?dist}
Summary: KRK Alpha - participante de sala
License: LicenseRef-Proprietary AND MIT AND BSD-3-Clause
ExclusiveArch: x86_64
Requires: gtk3, nss, alsa-lib, libdrm, mesa-libgbm, libXcomposite, libXdamage, libXrandr, libxkbcommon, libXScrnSaver
%global debug_package %{nil}
%global __os_install_post %{nil}
%global _build_id_links none
%global __provides_exclude_from ^/opt/krk-alpha/.*$
%global __requires_exclude ^(libffmpeg|libEGL|libGLESv2|libvk_swiftshader|libvulkan)\\.so.*$

%description
Cliente experimental de karaokê para ensaios privados em rede local.

%install
mkdir -p %{buildroot}/opt/krk-alpha %{buildroot}%{_datadir}/applications
cp -a "%{_sourcedir}/linux-unpacked/." %{buildroot}/opt/krk-alpha/
chmod 0755 %{buildroot}/opt/krk-alpha/chrome-sandbox
cat > %{buildroot}%{_datadir}/applications/krk-alpha.desktop <<'ENTRY'
[Desktop Entry]
Type=Application
Name=KRK Alpha
Exec=/opt/krk-alpha/krk-alpha
Icon=audio-input-microphone
Categories=AudioVideo;Audio;
Terminal=false
ENTRY

%files
/opt/krk-alpha
%{_datadir}/applications/krk-alpha.desktop
