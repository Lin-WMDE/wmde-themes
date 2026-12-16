# wmde-themes

The WMDE theme: all the defaults that make up the look of the desktop.

The theme governs the whole look - color, geometry, text, panel, dock, wallpaper. The package
is mandatory: `wmde-desktop` lists it as a dependency. Without it the stack falls back to the
defaults compiled into libcosmic, which are upstream values and drift with every merge.

## Why a separate package

A clean install and a new user must see WMDE **before a single line of code runs**.
`cosmic-config` reads `/usr/share/wmde/<config-id>/v<N>/<key>` as the system default whenever
the user has no value of their own. This package is that snapshot.

## Contents

| Config | What it sets |
|---|---|
| `fun.wmde.Theme.Dark`, `.Light` | Complete palettes ("WMDE Dark", "WMDE Light"): colors, states, radii, spacing, interface and monospace fonts, icon theme name; blur is off |
| `fun.wmde.Theme.Dark.Builder`, `.Light.Builder` | Input parameters of the palette derivation, with the same fonts and icons |
| `fun.wmde.ThemeBundle.wmde-dark.*`, `.wmde-light.*` | Built-in themes of the "Вигляд" (Appearance) page: theme, builder and wallpaper of each of the two palettes |
| `fun.wmde.Theme.Mode` | Which palette to start with, automatic switching |
| `fun.wmde.Tk` | Title bar buttons, density, applying the theme to other toolkits |
| `fun.wmde.Panel.Panel`, `fun.wmde.Panel` | Panel geometry: size, position, explicit radius and padding (`border_radius_override`, `padding_override`), opacity, contents |
| `fun.wmde.AppList` | Items pinned to the dock |
| `fun.wmde.Background.Dark`, `.Light`, `fun.wmde.Background` | Default wallpaper: the daemon reads the config of the current mode, both modes share one image, switching has no transition |
| `fun.wmde.AppletTime` | Clock: 24-hour format, week starts on Monday (`first_day_of_week` = 0) |

The wallpaper is referenced by path; the file itself is installed by `wmde-bg`. The theme says
what to show, it does not carry the image.

## Boot splash

Plymouth theme `wmde` (`plymouth/wmde/`, installed to `/usr/share/plymouth/themes/wmde/`), using
the `two-step` module like Plymouth's `bgrt` theme. As in the Windows boot: the vendor logo from
the firmware (ACPI BGRT) on a black background, with a five-dot spinner below it. Where the
firmware has no logo (VMs, old boards), `two-step` shows `bgrt-fallback.png` - the WMDE logo.
The distribution enables the splash: the `plymouth` package, the `plymouth` hook in the
initramfs, `splash` on the kernel command line, `Theme=wmde` in `/etc/plymouth/plymouthd.conf`;
the theme package lists `plymouth` only in `optdepends`.

| File | Source |
|---|---|
| `wmde.plymouth` | layout of `bgrt.plymouth`, Noto Sans font, Ukrainian captions |
| `throbber-0001..0060.png` | spinner, drawn by `plymouth/render.py` |
| `bgrt-fallback.png` | `rsvg-convert -w 160 -h 160` from `wmde-settings/resources/wmde-logo.svg` |
| `entry`, `bullet`, `lock`, `capslock`, `keyboard`, `keymap-render` | from the Plymouth 26.134 `spinner` theme, GPL-2.0-or-later: the LUKS password field and keyboard layout indicators |

The images are committed; the build does not draw them. To redraw the spinner, run
`python3 plymouth/render.py`.

## Cursors

Four cursor themes, installed to `/usr/share/icons/`. The compositor selects the theme; the
default is `WMDE-cursors`.

| Directory | Look | Source |
|---|---|---|
| `WMDE-cursors` | dark arrow | `cursors/qogir/svg` |
| `WMDE-cursors-white` | white arrow | `cursors/qogir/svg-Dark` |
| `WMDE-Classic-cursors` | dark sharp arrow | `cursors/classic/svg`, recolored at build time |
| `WMDE-Classic-cursors-white` | white sharp arrow | `cursors/classic/svg` |

`cursors/qogir/` holds the Qogir cursors from the `wmde-icons-base` icon fork
(vinceliuice/Qogir-icon-theme), `cursors/classic/` holds We10XOS
(yeyushengfan258/We10XOS-cursors). Both sets are GPL-3.0; the license texts sit next to them.

The themes are drawn by `cursors/build.py` while the package is built; they are not in the tree.
Each theme has two formats: `cursors/` (Xcursor 24-72) for clients that draw the cursor
themselves, and `cursors_scalable/` (SVG and `metadata.json`) for the compositor. The dark sharp
theme is derived from the white one by swapping the "outline `#151515` - white fill" pairs;
badge icons outside those pairs stay unchanged. A shape from the `REQUIRED` list that is
missing from a theme fails the build.

## Editing

Part of the data **is generated and must not be edited by hand**: the palettes, built-in themes,
mode and wallpaper are overwritten completely the next time the generator runs.

```
tools/bake-theme.sh
```

The script builds `tools/wmde-theme-gen` from source, bakes into a temporary directory and syncs
the result here. Do not build the generator separately and run it from `target/`: a stale
binary silently bakes old values.

Everything else - panel, dock, `fun.wmde.Tk`, clock - is static data and is edited here
directly.

## Custom themes

Ship them as separate packages. This package owns the system default, and a second package
installing the same paths will conflict with it over files.
