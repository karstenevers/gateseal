## Review guidelines

Codex and Claude follow these rules when they review a change to this repository, on a machine or on GitHub. Where a reviewer's built-in rules differ, these rules win.

- Flag a defect only when it breaks something that a user reaches through a documented command, configuration key or CI integration, or that gateseal's own tests and CI run, or when the documentation states something false.
- Rate a finding P0 or P1 only when it breaks the change's main behavior, loses data or opens a security hole. Rate a real defect that stays contained P2.
- Rate these cases P3, or leave them out:
  - an input that no documented use produces, such as a configuration that the schema rejects or a Git state that only a manual edit makes,
  - a use that nobody has asked for yet,
  - hardening against a maintainer's mistake that an existing check or test already catches,
  - a missing edge case in a step that runs once, such as a migration.
- Do not ask for a new option, configuration key or abstraction to cover a rare case. Prefer a fix that deletes or simplifies code.
- A real security hole is never a rare case. Report it at its true severity.
