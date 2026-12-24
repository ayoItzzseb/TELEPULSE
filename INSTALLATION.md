# Installation and packaging

## End-user installation

The intended Windows release is an Inno Setup installer built from a standalone PyInstaller folder. Download the `TELEPULSE-windows` artifact from a successful `Build Windows` GitHub Actions run; [the verified run is here](https://github.com/ayoItzzseb/TELEPULSE/actions/runs/51476388674). Then run `TELEPULSE-Setup.exe`. The installer creates Start Menu and optional desktop shortcuts. It does not bundle a user database or token; data is kept in `%LOCALAPPDATA%\TELEPULSE` and survives application upgrades/uninstall unless manually removed.

Only install builds from a repository/release you trust. For a public release, publish signed binaries and checksums; the current workflow produces unsigned CI artifacts.

## Run from source on Windows

1. Install Python 3.11 or later.
2. Open PowerShell in the project folder.
3. Run:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   python main.py
   ```

4. Create a bot with `@BotFather`, save its token in Settings and use **Test connection**.

## Build locally on Windows

Install Inno Setup 6, then run `build_exe.bat` from a PowerShell or Command Prompt window in the project root. The script installs development dependencies, runs the test suite, creates `dist\TELEPULSE`, then creates `dist\TELEPULSE-Setup.exe` using Inno Setup. A Windows build and installation test must be completed for each release candidate.

The automated `.github/workflows/build-windows.yml` workflow performs the same steps on a GitHub-hosted Windows runner, silently installs the Inno Setup package, smoke-tests startup, and attaches the standalone folder and installer to the workflow run as artifacts.

## Linux development/testing

Linux is suitable for syntax checks, mocked API tests and offscreen UI startup, but a Windows executable must be built on Windows. For Linux:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen pytest -q
QT_QPA_PLATFORM=offscreen python main.py
```

## Data locations

- Windows: `%LOCALAPPDATA%\TELEPULSE\telepulse.db` and `telepulse.log`
- Linux: `$XDG_DATA_HOME/telepulse/` or `~/.local/share/telepulse/`
- Override for tests/portable use: set `TELEPULSE_DATA_DIR` before launching.

The bot token is not part of these files; it is stored in the OS credential manager via `keyring`.

## Troubleshooting

- **Credential store unavailable:** install/run on a desktop account with Windows Credential Manager available; do not switch to plaintext storage.
- **Invalid token:** create/copy the current token in `@BotFather`, save it in Settings and test again. Revoke exposed tokens immediately.
- **Group not recognized:** confirm the bot is a member and the chat ID is correct. Add only groups where you have permission to publish.
- **Bot cannot post:** grant the bot permission to send messages in the group. Telegram `getChat` does not prove admin/posting rights.
- **Scheduled post did not run:** TELEPULSE must have remained open, the machine must have been awake and connected, and the destination must still be verified and enabled.
- **Request timed out:** the API may have accepted a message despite the client timing out. Check Activity before trying again to avoid duplicates.
