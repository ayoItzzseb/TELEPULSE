# Test report

**Execution environment:** Linux aarch64 cloud sandbox, Python 3.12.3. This is not the requested Windows workspace.

**Result:** Passed the mocked/isolated checks below on 2026-12-24.

| Check | Result | Notes |
| --- | --- | --- |
| Python syntax/bytecode compilation | Passed | `compileall` on entry point, application modules and tests. |
| Import/dependency check | Passed | PySide6, pytest, keyring and requests import in the project virtual environment. |
| Unit tests | Passed: 11/11 | Validation, token redaction, allowlist gating, template persistence, schedule claim, migration and mocked delivery. |
| UI startup | Passed | Qt offscreen startup and graceful shutdown; six navigation pages constructed. |
| Database tests | Passed | Isolated SQLite tests, including starter-schema migration. |
| Mocked Bot API delivery | Passed | No live network or Telegram token used. |

**Not run:** Live Telegram API integration (no token supplied), native Windows executable build, Windows installer execution and installed-app test. The repository's Windows CI workflow is configured to perform Windows tests/build/package on GitHub Actions after push.

**Not run:** Live Telegram API integration (no token supplied), native Windows executable build, Windows installer execution and installed-app test. These are not represented as passed. The repository's Windows CI workflow is configured to perform native Windows build and packaging on GitHub Actions after push; the artifact must still be inspected and installed on Windows before calling the release fully verified.
