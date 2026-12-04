# Linux desktop app

Same codebase and desktop mode as Windows. The shell is `backend/src/desktop/linux/` (pywebview on Qt, PySide6).

## Run from source

```bash
uv sync
(cd frontend && npm ci && npx ng build --output-path ../.build/frontend)
UPTIME_FRONTEND_DIST=$PWD/.build/frontend/browser uv run python backend/desktop_main.py
```

Start at sign-in is only offered by the installed Flatpak.

## Flatpak

```bash
flatpak install --user flathub org.flatpak.Builder org.kde.Platform//6.11 org.kde.Sdk//6.11 io.qt.PySide.BaseApp//6.11
uv run python .scripts/build_flatpak.py --install   # also writes .build/dist/Uptime.flatpak
flatpak run io.github.oabdallat.Uptime
```

Data is in `~/.var/app/io.github.oabdallat.Uptime/data/Uptime` (from source: `~/.local/share/Uptime`).

## Differences from Windows

| Area | Linux |
| --- | --- |
| Vault with no master password | Wrapping key kept in the system keyring (KWallet, GNOME Keyring) through Secret Service |
| Windows Hello lock | Not available; use a master password |
| Closing the window | Hides to the tray. With no tray (stock GNOME without an AppIndicator extension) it quits, so monitoring stops |
| Window position | Not restored on Wayland; size and maximized state are |
| Start at sign-in | Background portal |

**Moving from Windows:** turn the Windows lock off before making the backup. Linux cannot unlock a vault
locked with Windows Hello, so it refuses to restore such a backup.

## Manual release checklist (run on the installed Flatpak)

- [ ] Drag, edge snap, double-click maximize, minimize, resize from every edge and corner
- [ ] Close hides to tray; tray click brings it to the front; tray Lock / Unlock / Quit
- [ ] A failing endpoint raises a desktop notification
- [ ] Master password: set, lock, unlock, remove
- [ ] Backup to a folder and restore it; export and import; open data folder
- [ ] Start at sign-in survives a log-out and starts in the tray
- [ ] Log out with the app running is not blocked
- [ ] Arabic (right-to-left) title bar and resize edges
- [ ] Repeat on GNOME and on an X11 session

## Not done yet for Flathub

Flathub builds offline from source: the Angular app has to be built inside the manifest (pinned npm
sources) instead of copied in prebuilt, and the metainfo needs screenshots. Distributing Qt also means
shipping its LGPL notice (the runtime and base app carry the licence texts) and a dependency licence audit.
