# Third-party sources

Except the two fonts of the site, nothing from a third party is stored in this repository: no code, no test. It is downloaded from its public source, at a pinned
version, when you run the bench. No reference solution is published here.

| What | Source | Pinned at | License |
|---|---|---|---|
| Task `pc-swe-openjarvis-465`: project and hidden test | [open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis), [PR #465](https://github.com/open-jarvis/OpenJarvis/pull/465) | base `5270149`, merge `3398e0c` | Apache-2.0 |
| Same task: bug report used in the prompt | [issue #297](https://github.com/open-jarvis/OpenJarvis/issues/297), written by its author | fetched, checksum checked | not covered by the code license, hence not copied |
| Same task: selection of the pull request as a task | SWE-rebench, July 2026 slice (Nebius, arXiv 2505.20411) | | CC BY 4.0 |
| Task `tb3-bun-sourcemap-leak`: instruction, project, verifier | [Terminal-Bench 3](https://github.com/harbor-framework/terminal-bench), `tasks/bun-sourcemap-leak`, author Sherif Armanyous | commit `9db2eac` | Apache-2.0 (`licenses/Apache-2.0.txt`). The benchmark carries a canary string asking to keep its data out of training corpora, so it is downloaded, never copied here. |
| Agent | [pi](https://github.com/earendil-works/pi) `@earendil-works/pi-coding-agent` | 1.8.0 | MIT |
| Other agent compared | [Claude Code](https://code.claude.com/docs) `@anthropic-ai/claude-code` | 2.1.352 | Anthropic's, proprietary; installed from npm, not stored here |
| Filler of the speed test | [lodash](https://github.com/lodash/lodash) `lodash.js` | 4.18.1 | MIT |
| Filler past the end of lodash.js (180K) | [protobuf.js](https://github.com/protobufjs/protobuf.js) `dist/protobuf.js` | 7.6.6 | BSD-3-Clause |
| Fonts of the site | [Geist and Geist Mono](https://github.com/vercel/geist-font), Latin subset, stored in `lib/website/assets/fonts/` | | OFL-1.1, texts beside the fonts |

Changes made to the Terminal-Bench task: the instruction is preceded by a short French header; its canary comment
line and the sentence giving a time limit are removed; the agent's image copies the project at run time instead of
baking it in (`docker/tb3-agent.Dockerfile`); `AGENTS.md` and `.gitignore` are added to the project. The verifier is
used unchanged.

`tasks/mini-bug` and everything else here is mine, under the MIT license of `LICENSE`.
