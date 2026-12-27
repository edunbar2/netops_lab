# Packaging NetOps Labs

NetOps Labs is moving from a desktop app to a website that runs in a container, so GitHub Actions no longer builds installers or attaches packages to releases. The build script is still here for anyone who wants to package the desktop app on their own computer.

## Local Build

Install runtime and build dependencies:

```bash
python -m pip install -r install/requirements.txt
python -m pip install -r tools/requirements-build.txt
```

Build the package for the current OS:

```bash
python tools/build_packages.py
```

Build only the source zip:

```bash
python tools/build_packages.py --source-only
```

Artifacts are written to `dist/release/`.

## Installer Notes

- Windows uses Inno Setup. Local Windows builds need Inno Setup 6 available on `PATH` or in the normal Program Files location.
- macOS native installer packaging is intentionally disabled. macOS users should use the source zip unless Apple Developer ID signing and notarization are added later.
- Linux builds `.deb` and `.rpm` packages that install to `/opt/netops-labs` and add `/usr/local/bin/netops-labs`.
- Portable zips are always produced so users can still choose a manual install or inspection path.

Local Linux RPM builds need `rpmbuild` available. On Ubuntu, install the `rpm` package.

## Runtime Layout

Packaged builds include two PyInstaller executables:

- `NetOps Labs` or `netops-labs`: the Qt GUI.
- `netops-lab-generator`: the CLI generator used by the GUI for preflight, generation, blank topology, and QA commands.

The GUI bundle carries the catalog, templates, docs, and Qt runtime. The generator bundle is intentionally kept lean and does not bundle the Qt runtime or duplicate release data.

The packaged GUI stores user settings and generated labs in a per-user data directory instead of writing inside the installed app directory.
