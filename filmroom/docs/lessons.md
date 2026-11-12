## LESSON-20261111-windows-tempfile-access: Test temporary directories in this managed Windows environment

- Date: 2026-11-11
- Tags: validation, Windows, sandbox
- Applicable scenarios: Python tests that create nested files or directories in a managed Windows sandbox.
- Severity: low
- Source: Initial `unittest` validation of the NBA_Film download workflow.
- Problem: `TemporaryDirectory` created a directory, but subsequent nested writes and cleanup failed with `PermissionError: [WinError 5]`.
- Root cause: The managed test process could not access directories created by `TemporaryDirectory` in this environment, including under the workspace.
- Fix: Pure planning tests use mocked filesystem reads; the real folder creation and stop flow were checked in a short lived download and then cleaned up.
- Prevention: When tests fail on temporary directory access here, validate the directory ACL or use a controlled test path and clean it up after checking its resolved location.
