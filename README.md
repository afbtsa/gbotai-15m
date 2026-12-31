# GBOTai 15m · Paper recorder

Pair a visible GBOTai call card with a local Windows recorder, collect six Polymarket US order books and compare stop distances with a fixed 93¢ target. This is a simulation. It has no order routing, wallet or live balance access.

## First launch

1. Install [Git for Windows](https://git-scm.com/download/win) and [Python 3.10+](https://www.python.org/downloads/windows/). The public repository can be cloned without signing in.
2. Run **Install.bat** once to clone into `%LOCALAPPDATA%\GBOTai-15m`. If you already cloned the project with Git over HTTPS, open **Start.bat** in that checkout instead.
3. Choose **1**. Load the installed **Browser** folder as an unpacked Chrome extension. Paste the local pairing code into the extension on your signed-in 15-minute chart and click **Watch this chart**. See [the setup guide](README.txt) for details.

For an older installation, stop recording first. Copy your settings.json and data CSVs into the new checkout before opening it. Keep the previous folder as a backup. Always load the extension from the installed folder.

## Dashboard and shared paper account

Option **1** opens [the local dashboard](http://127.0.0.1:18493/) on the VPS. The six book feeds and paired chart heartbeats are independent. An active quote feed alone cannot produce an entry. The dashboard is read-only and available to local applications on this machine. Keep it on loopback.

A new account starts with the configured paper cash, $100 by default. Cash, positions and realized results persist in the ignored paper.sqlite file. An entry reserves the full cost including the estimated fee. New positions share available cash, a 2% open risk cap and a 3% daily risk budget by default. The daily budget subtracts realized losses and open risk. Profits do not restore it during the same UTC day. The active simulation uses the 93¢ target and otherwise waits for settlement. Position sizing uses no leverage.

Option **3** compares stops using one shared historical account per scenario. It does not change the dashboard account. Each variant can skip different entries as its available cash changes.

## Updates

Start.bat checks the main branch of https://github.com/afbtsa/gbotai-15m.git before opening the menu. Only trusted maintainers should have write access. The updater runs candidate Python tests and, when Node is installed, the JavaScript checks on your machine. These checks catch regressions. They cannot make untrusted code safe.

Only clean, fast-forward updates are applied. A failed fetch or candidate test leaves the current version installed. Set an empty file named `NO_AUTO_UPDATE` beside Start.bat to opt out. Option **7** manually checks for updates. A standalone ZIP can run offline. It needs Install.bat to enable Git updates.

Updates wait for a restart. No background service or scheduled task is installed. After an extension change, click Reload on chrome://extensions, refresh your chart and pair again. A second Start.bat cannot update an active session. Use the launcher for this protection.

Your settings.json, calls, order books and replay results stay local. Save local data before maintenance. To review the previous revision use `git show refs/gbot/previous`. To temporarily run that revision with a clean checkout, close the recorder and run `git switch --detach refs/gbot/previous`. Return with `git switch main`. Startup will skip automatic updates while detached.

## Research limits

The site includes both locked and best-guess calls in its history. The watcher accepts only fresh locks with matching thresholds. A rounded notification timestamp cannot replace the visible call clock. Replays model a shared balance with sampled books, estimated fees and settlement at round end. Live paper positions stay reserved until a confirmed result arrives. They do not validate live fills or future returns.

Run `python -m unittest -q` for the offline tests, including an isolated local Git update. Run `node test_capture.js` to test the chart parser and watcher with sample text.
