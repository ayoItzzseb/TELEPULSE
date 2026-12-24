# Changelog

## Unreleased

- Replaced tab navigation with a professional dark sidebar and refreshed the purple/orange visual theme.
- Added explicit destination verification state; new groups are disabled until Telegram recognizes them and remain behind the user authorization attestation.
- Moved the SQLite database and rotating diagnostics outside the installation directory into per-user application data.
- Added secure token-store wrappers that fail closed if keyring cannot access a system credential manager.
- Redacted bot tokens in Telegram transport errors and avoid automatically retrying ambiguous timeouts.
- Added message/chat-ID validation, character counter, preview, one-group visibly tagged test mode, multi-send confirmation, cancellation and rate-limit handling.
- Added template replacement/deletion, schedule editing/cancellation, UTC timestamps, atomic due-job claiming and delivery outcome states.
- Added test suite, Windows PyInstaller/Inno Setup recipe and GitHub Actions Windows build workflow.
- Added installation, user, security, changelog and test-report documentation.
