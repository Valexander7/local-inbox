# Contributing to Local Inbox

Start with the [offline demo](README.md#try-it-offline). For a first change, pick a case below and reproduce it with invented messages. You can work on the entire demo without connecting a messaging account.

## Pick a first change

| Task | Start here | How to tell it works |
| --- | --- | --- |
| Add a regression test for a duplicate that hides a missing message | [Comparison tests](tests/test_compare.py) and [comparison tool](tools/compare.py) | Give two sources the same case ID. Index the first twice and omit the second. The report flags one duplicate on the first source, one missing item on the second and a failed overall match. |
| Add a regression test for a Matrix reconnect with overlapping pages | [Matrix tests](tests/test_matrix.py) and [reader](localinbox/matrix.py) | Simulate a short timeline with an event repeated across two history pages. Each event appears once. If the pages never reach the last known event, the saved position stays unchanged. |
| Search by a participant's name | [Demo search](desktop/app.js) and [browser tests](tools/ui-test.cjs) | Searching for `Min Park` finds **Studio planning** by its visible sender name. Clearing the search restores all chats. Hidden text stays hidden. |

## Run the checks

Use a local checkout on macOS or Linux with Python 3.11+ and SQLite. From the project root run

```sh
python3 -m unittest tests.test_compare tests.test_matrix
make check
```

`make check` runs the unit tests, checks the demo and documentation, then replays 800 synthetic records. Tests for encrypted storage and MCP skip when their optional packages are missing. See [setup and verification](docs/operations.md) to include them.

| If you change | What to run |
| --- | --- |
| Demo templates, JavaScript, styles or sample data | `make preview` and `make check` |
| Report chapters, diagram or report templates | `npm run report` and `node tools/report.cjs --check` |
| Browser interactions or layout | `make ui` |
| Native Mac window | `make desktop-test` on a Mac with Swift |

For report or browser work, use Node.js 24 and run `npm ci --ignore-scripts`. Browser checks also need the test engines. Install them with `node_modules/.bin/playwright-core install --only-shell chromium webkit`. The [test workflow](.github/workflows/test.yml) includes the Linux system dependencies. Commit regenerated HTML with its source.

## Share a change

1. Create a branch in your fork or writable checkout. Keep the change focused on one behavior.
2. Add a test or a short reproduction using only fictional data. Keep live messaging disabled. Leave real chat exports, phone numbers, account details, keys, databases and personal screenshots out of the repository and discussion.
3. Open a pull request against `main`. Describe what you saw, what changed and which checks you ran. Mention any skipped checks. For a visual change, show the result with the packaged samples.

For a new connector, describe which account types it can read and how it handles gaps, edits and lost access. Check the [network notes](docs/networks.md) and [pilot criteria](docs/roadmap.md) before trying a real source.
