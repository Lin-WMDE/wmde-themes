rootdir := ''
prefix := '/usr'

base-dir := absolute_path(clean(rootdir / prefix))
# cosmic-config finds the system default through XDG_DATA_DIRS with the "wmde" prefix,
# so the tree has to land at <datadir>/wmde/<config-id>/v<N>/<key>.
default-schema-target := base-dir / 'share' / 'wmde'
# The boot splash theme; Plymouth finds themes by name under this directory.
plymouth-target := base-dir / 'share' / 'plymouth' / 'themes' / 'wmde'
# Cursor themes are icon-theme directories with a cursors/ subdirectory.
icons-target := base-dir / 'share' / 'icons'
cursor-themes := 'WMDE-cursors WMDE-cursors-white WMDE-Classic-cursors WMDE-Classic-cursors-white'
# GTK themes; GTK and the settings daemon look them up by name under this directory.
themes-target := base-dir / 'share' / 'themes'
gtk-themes := 'WMDE WMDE-dark'

default:
    @just --list

# Install every default that makes up the theme.
install:
    cd default_schema && find * -type f -exec install -Dm0644 '{}' '{{default-schema-target}}/{}' \;
    cd plymouth/wmde && find * -type f -exec install -Dm0644 '{}' '{{plymouth-target}}/{}' \;
    python3 cursors/build.py '{{icons-target}}'
    cd gtk && find * -type f -exec install -Dm0644 '{}' '{{themes-target}}/{}' \;

# Uninstalls everything (requires same arguments as given to install).
# Removes exactly the files this package installed - never a glob over the shared
# wmde/ directory, which other packages also write into.
uninstall:
    cd default_schema && find * -type f -exec rm -f '{{default-schema-target}}/{}' \;
    cd plymouth/wmde && find * -type f -exec rm -f '{{plymouth-target}}/{}' \;
    for t in {{cursor-themes}}; do rm -rf '{{icons-target}}'/"$t"; done
    for t in {{gtk-themes}}; do rm -rf '{{themes-target}}'/"$t"; done

# Show the current git commit
git-rev:
    @git rev-parse --short HEAD
