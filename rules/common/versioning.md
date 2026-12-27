# Versioning

An app people install or depend on says which version it is. A change they can notice raises it,
in the same branch, so two different builds never carry the same number.

- First find out how the repo versions itself. If a tool does it (release-please,
  semantic-release, changesets, tags in CI), never edit version numbers or the changelog by hand:
  follow the tool, for example with the right commit type or a changeset file.
- Otherwise raise the app's own version (`package.json`, `app.json`, `pyproject.toml`,
  `build.gradle`, ...) as `MAJOR.MINOR.PATCH`:
  - MAJOR: something that worked before stops working, or saved data or clients must be migrated.
  - MINOR: a new feature or a clearly different behavior.
  - PATCH: a fix, a small adjustment, or a speed-up.
- Take the highest level that applies, and set the lower numbers to 0 (`1.4.2` -> `1.5.0`).
- Raise it once per branch, compared with the base branch. Not once per commit, retry or stage.
- Mobile apps: also raise the store's build number (`versionCode`, `buildNumber`,
  `CFBundleVersion`) by one. Stores refuse a number that was used before.
- Keep every place that holds the version the same, including lockfiles. Change the source and
  regenerate the rest; never edit generated files.
- When base raised the version too, start from base's number and raise that once.
- Update the changelog if the repo keeps one, in words its users understand.
- Do not raise it for changes to only docs, tests, CI, or code with the same behavior.
- No version in the repo? Do not introduce one unless the spec asks for it.
- The domain harness may set other rules, such as who decides on a new MAJOR.
