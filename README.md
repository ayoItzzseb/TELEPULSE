# TELEPULSE

TELEPULSE is a Windows-first desktop client for managing authorized Telegram group announcements. It uses the official Telegram Bot API, PySide6 and local SQLite storage.

## Safety and scope

Use only groups you own/administer or where you have explicit permission to post. TELEPULSE does not scrape, join, or discover groups. Destinations must be registered manually, recognized through Telegram `getChat`, and separately enabled by the user. Telegram verification confirms the destination identity; it cannot prove your authorization to publish. Multi-send is an explicit, sequential action with a final confirmation. Test mode selects exactly one group and prefixes the message with `[TELEPULSE TEST]`.

## Run from source

Requires Python 3.11+.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

The SQLite database and rotating log are stored in the current user's application data directory (`%LOCALAPPDATA%\TELEPULSE` on Windows). The bot token is held only in the OS credential store using `keyring` (Windows Credential Manager on Windows). Saving fails closed if a secure keyring backend is unavailable.

## Build on Windows

For a reproducible build and test, use the included GitHub Actions workflow (`Build Windows`). It runs tests on a Windows runner, builds a standalone PyInstaller directory, and creates an Inno Setup installer. Locally, run `build_exe.bat` on Windows with Python 3.11+ and Inno Setup installed. See [INSTALLATION.md](INSTALLATION.md).

## Documentation

Installation: [INSTALLATION.md](INSTALLATION.md). Operation: [USER_GUIDE.md](USER_GUIDE.md). Security boundaries: [SECURITY.md](SECURITY.md). Change history: [CHANGELOG.md](CHANGELOG.md). Verification status: [TEST_REPORT.md](TEST_REPORT.md).

## Current limitations

The app must remain running and connected to the internet for scheduled announcements to execute. Telegram rights cannot be inferred from `getChat`, so the user must attest to authorization. This Linux development environment cannot itself create or install a native Windows executable; the GitHub Actions workflow is the native Windows packaging route. No live Telegram credentials were supplied, so online integration remains untested until the user configures a bot token.
