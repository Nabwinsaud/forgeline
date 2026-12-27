# Changelog

## [0.7.0](https://github.com/Nabwinsaud/forgeline/compare/v0.6.0...v0.7.0) (2026-12-27)


### Features

* **rules:** raise the app's version when users can notice a change ([#56](https://github.com/Nabwinsaud/forgeline/issues/56)) ([885074b](https://github.com/Nabwinsaud/forgeline/commit/885074bcc9eb2c228f5dc8dfb3249b6eac3c3642))

## [0.6.0](https://github.com/Nabwinsaud/forgeline/compare/v0.5.1...v0.6.0) (2026-12-02)


### Features

* a sturdier runner: retries, one runner per repo, budget cap, cheaper re-reviews, approve from the PR ([#52](https://github.com/Nabwinsaud/forgeline/issues/52)) ([a2f5153](https://github.com/Nabwinsaud/forgeline/commit/a2f51532a85835494582e1e6f7a2cede28050bb8))
* skills reach headless agents; add grill, lean-change, diagnosing-bugs ([#51](https://github.com/Nabwinsaud/forgeline/issues/51)) ([9e1baf4](https://github.com/Nabwinsaud/forgeline/commit/9e1baf49b8ded2a90804b9bd91c92386079b4fef))


### Bug Fixes

* **runner:** pause on a usage-limit reply instead of failing the stage ([#49](https://github.com/Nabwinsaud/forgeline/issues/49)) ([c4b5d40](https://github.com/Nabwinsaud/forgeline/commit/c4b5d4099a45821fe941b9c7fe73af21eb35e872))

## [0.5.1](https://github.com/Nabwinsaud/forgeline/compare/v0.5.0...v0.5.1) (2026-12-01)


### Bug Fixes

* **packs:** keep a hand-written reviewer instead of overwriting it ([#47](https://github.com/Nabwinsaud/forgeline/issues/47)) ([93ef155](https://github.com/Nabwinsaud/forgeline/commit/93ef15509738cb949513edc9439dbad4f210d0d7))

## [0.5.0](https://github.com/Nabwinsaud/forgeline/compare/v0.4.0...v0.5.0) (2026-11-27)


### Features

* domain packs, shareable starter rules ([#43](https://github.com/Nabwinsaud/forgeline/issues/43)) ([14b7a8f](https://github.com/Nabwinsaud/forgeline/commit/14b7a8f123df76e2fc6e177276464247849825e0)), closes [#32](https://github.com/Nabwinsaud/forgeline/issues/32)
* forgeline learn turns repeated review findings into rules ([#42](https://github.com/Nabwinsaud/forgeline/issues/42)) ([6ac4c5a](https://github.com/Nabwinsaud/forgeline/commit/6ac4c5aa22acb0367aa70816bbb8be12a91135c2)), closes [#30](https://github.com/Nabwinsaud/forgeline/issues/30)
* forgeline watch and forgeline replay ([#41](https://github.com/Nabwinsaud/forgeline/issues/41)) ([b1f2f51](https://github.com/Nabwinsaud/forgeline/commit/b1f2f510acd55ab0262c6826832accb9b762c37e)), closes [#31](https://github.com/Nabwinsaud/forgeline/issues/31)
* intake asks questions instead of guessing ([#39](https://github.com/Nabwinsaud/forgeline/issues/39)) ([720076e](https://github.com/Nabwinsaud/forgeline/commit/720076effaf0995f518304d7589cd5b7e8abd442)), closes [#29](https://github.com/Nabwinsaud/forgeline/issues/29)

## [0.4.0](https://github.com/Nabwinsaud/forgeline/compare/v0.3.1...v0.4.0) (2026-11-27)


### Features

* forgeline do starts a job from one sentence ([#36](https://github.com/Nabwinsaud/forgeline/issues/36)) ([be29761](https://github.com/Nabwinsaud/forgeline/commit/be29761d5ecb939dbf3c85decd0da717825d08dc)), closes [#27](https://github.com/Nabwinsaud/forgeline/issues/27)
* zero-config init for more stacks, monorepos and empty repos ([#38](https://github.com/Nabwinsaud/forgeline/issues/38)) ([a5609b7](https://github.com/Nabwinsaud/forgeline/commit/a5609b7399471f43e6e517e624e9312bce824d80)), closes [#28](https://github.com/Nabwinsaud/forgeline/issues/28)

## [0.3.1](https://github.com/Nabwinsaud/forgeline/compare/v0.3.0...v0.3.1) (2026-11-27)


### Bug Fixes

* rebase on latest base and re-run the gate before merging ([#25](https://github.com/Nabwinsaud/forgeline/issues/25)) ([b0f1777](https://github.com/Nabwinsaud/forgeline/commit/b0f17775e5dc72a1e85c6c3e72f9bfe086413a9a))

## [0.3.0](https://github.com/Nabwinsaud/forgeline/compare/v0.2.0...v0.3.0) (2026-11-26)


### Features

* add create-forgeline CLI and automated releases ([#1](https://github.com/Nabwinsaud/forgeline/issues/1)) ([cbedbf8](https://github.com/Nabwinsaud/forgeline/commit/cbedbf8c6f1328e8f4f8e2b0669e404bce3f99a8))
