# Portable Windows application

The Windows workflow builds a ZIP containing an official embedded CPython 3.12.10, CPU-only Python dependencies, the existing Orbit application, its schema-2 models and the agreed static embedding weights. It compiles a small native .NET Framework launcher, then runs the packaged executable's real-model save/schedule/persistence smoke test on Windows before publishing a release.

Users extract the entire ZIP and double-click **Orbit.exe**. No Python installation, VS Code, terminal or first-use model download is needed. A small window opens the browser dashboard and stops the local server on close. Mutable data is kept under `%LOCALAPPDATA%\Orbit-Procastinots`; bundled files are not overwritten. Only loopback is used. The app is unsigned, so Windows may display a publisher warning.

Run `packaging/build_windows.py` on Windows inside a clean Python 3.12.10 environment with CPU torch and requirements.txt installed. The GitHub workflow provides this environment and publishes `Orbit-Windows.zip` only after successful native and pytest checks. Download size is substantial because Python/ML dependencies and weights are included.

The launcher deliberately retains the existing four demonstration member identities and experimental predictions. It does not make the application a remote multi-user service.
