# GBOTai 15m · Paper recorder

Pair a visible GBOTai call card with a local Windows recorder, collect six Polymarket US order books and compare stop distances with a fixed 93¢ target. This is a simulation. It has no order routing, wallet or live balance access.

## Windows reconnect

Run **Connect.bat** with Chrome as your default browser. Keep the signed-in chart tabs open. After updating, reload the unpacked extension once at chrome://extensions. While Connect is waiting, click **Pair & watch all charts** with the code blank and allow site access once. Future runs reuse the recorder or start it, open the dashboard and show fresh chart counts. This does not clear a paper pause.

Connect temporarily hard-links the local pairing file into the unpacked extension for up to two minutes of polling. Keep the installation private and outside synced folders. Normal exit removes the link. If force-closed, rerun Connect to clean it up. Never share the installed Browser folder.

## First launch

1. Install [Git for Windows](https://git-scm.com/download/win) and [Python 3.10+](https://www.python.org/downloads/windows/). The public repository can be cloned without signing in.
2. Run **Install.bat** once to clone into `%LOCALAPPDATA%\GBOTai-15m`. If you already cloned the project with Git over HTTPS, open **Start.bat** in that checkout instead.
3. Choose **1**. Load the installed **Browser** folder as an unpacked Chrome extension. Paste the local pairing code into the extension on your signed-in 15-minute chart and click **Pair & watch all charts** and allow site access. See [the setup guide](README.txt) for details.

For an older installation, stop recording first. Copy your settings.json and data CSVs into the new checkout before opening it. Keep the previous folder as a backup. Always load the extension from the installed folder.

## Dashboard and shared paper account

Option **1** opens [the local dashboard](http://127.0.0.1:18493/) on the VPS. The six book feeds and paired chart heartbeats are independent. An active quote feed alone cannot produce an entry. The dashboard controls paper entries and is available to local applications on this machine. Keep it on loopback.

A new account starts with the configured paper cash, $100 by default. Cash, positions and realized results persist in the ignored paper.sqlite file. An entry reserves the full cost including the estimated fee. New positions share available cash, a 2% open risk cap and a 3% daily risk budget by default. The daily budget subtracts realized losses and open risk. Profits do not restore it during the same UTC day. The active simulation uses the 93¢ target and otherwise waits for settlement. Position sizing uses no leverage.

Option **3** compares stops using one shared historical account per scenario. It does not change the dashboard account. Each variant can skip different entries as its available cash changes.

## Updates

Start.bat checks the main branch of https://github.com/afbtsa/gbotai-15m.git before opening the menu. Only trusted maintainers should have write access. The updater runs candidate Python tests and, when Node is installed, the JavaScript checks on your machine. These checks catch regressions. They cannot make untrusted code safe.

Only clean, fast-forward updates are applied. A failed fetch or candidate test leaves the current version installed. Set an empty file named `NO_AUTO_UPDATE` beside Start.bat to opt out. Option **7** manually checks for updates. A standalone ZIP can run offline. It needs Install.bat to enable Git updates.

Updates wait for a restart. No background service or scheduled task is installed. After an extension change, click Reload on chrome://extensions, refresh your charts and verify the dashboard. A second Start.bat cannot update an active session. Use the launcher for this protection.

Your settings.json, calls, order books and replay results stay local. Save local data before maintenance. To review the previous revision use `git show refs/gbot/previous`. To temporarily run that revision with a clean checkout, close the recorder and run `git switch --detach refs/gbot/previous`. Return with `git switch main`. Startup will skip automatic updates while detached.

## Research limits

The site includes both locked and best-guess calls in its history. The watcher accepts only fresh locks with matching thresholds. A rounded notification timestamp cannot replace the visible call clock. Replays model a shared balance with sampled books, estimated fees and settlement at round end. Live paper positions stay reserved until a confirmed result arrives. They do not validate live fills or future returns.

Run `python -m unittest -q` for the offline tests, including an isolated local Git update. Run `node test_capture.js` to test the chart parser and watcher with sample text.

## 2.3.0 · Entry and stop comparison

In Start.bat choose **9** after recording calls and books. This reads local CSVs and requests missing public settlements. No account login is involved. Keep the recorder stopped during replay for a consistent snapshot.

- The first 70% of distinct paired rounds (rounded down) train the comparison. All coins in a round stay together. Entry ceilings of 70, 80, 85, 90 and 92 cents are limited by both the current and recorded caps. Stops are off or 5 through 30 cents below entry in 5-cent steps.
- The highest training net among variants with trades wins, breaking ties by smaller realized drawdown, more trades, smaller stop distance then higher cap. The comparison does not change settings. Even a losing variant can win this ranking.
- The later rounds compare that choice against the current cap with stops off. Delayed scenarios require entry quotes at least three seconds after receipt instead of one and two qualifying target bids. Every scenario starts with fresh paper cash. The target is always 93 cents.
- Review comparison.csv for net after modeled fees, realized peak-to-trough drawdown, counts and exclusions. unpaired.csv lists calls excluded before splitting. Without usable training trades only the baseline runs. Tiny samples, missing books and repeatedly checking the same holdout can mislead. Settlement is modeled at round end. The paper dashboard blocks new entries while a prior settlement is pending, so its fills can differ.
- Optional settings.json fields max_spread_cents (default 100) and min_target_profit_cents (default 0) apply to paper entries and replay. The latter measures per-contract profit if the target fills after both fee reserves. Zero or negative upside always blocks entry. This is not a forecast.

## 2.4.0 · Paper execution

**Pause entries** on the local dashboard blocks new paper buys and cancels waiting entries. It persists across restarts. It leaves recording, 93¢ exits and settlement running. Confirm **Resume entries** to clear it. The separate paused setting still applies. Calls recorded during an emergency pause remain available for historical analysis. A dashboard disconnect alone does not stop the recorder.

The recorder checks the matching 15-minute market and side before sizing from available simulated cash. An entry buys up to displayed size once. Unfilled demand is discarded. A pending 93¢ sale covers the purchased quantity. The dashboard shows remaining versus original contracts and the latest exit. The local paper ledger stores individual exits and fees. After a feed error the recorder retries market verification after two seconds. Missed fills are never invented.

Replay and streaming use the same partial target model. Each qualifying bid contributes up to visible size. At a steady price, only increases over previously consumed visible depth count again. A price change or loss of the target resets that estimate. There is no queue data. Each fill rounds its estimated fee up separately. Cash is released as each fill occurs. Any balance left at expiry settles separately. In trades.csv, exit_price and reason describe the last fill, fills records the full sequence, and net includes all exits. Research stops still require depth for the entire remaining size. Keep a backup before updating and do not open a partially filled 2.4 ledger with older code.

## 2.4.1 · Recorder timing and Windows startup

Run `Start.bat --record` to check for updates and open the paper recorder directly. Use Start.bat without arguments for the menu. Keep the console open while collecting calls. Chrome pairing is still required.

The recorder now requests timestamped book URLs and rejects responses with a positive HTTP cache age or more than three seconds of request latency. New files such as BTC_timed.csv include the request start. Replays use that time for the entry delay and the receipt time for simulated execution. Keep both old and new files. Older BTC.csv style logs lack request times, so replay assumes instantaneous delivery for those rows. Previously recorded stale quotes cannot be repaired. Check exclusions before interpreting results.

## 2.5.0 · Optional paper hold to settlement

Set `paper_settlement_only` to true in local settings.json to disable the dollar order ceiling, aggregate exposure limit, daily loss budget, entry price ceiling and target-based exits together. This applies to the paper recorder only. Open positions wait for official results while enabled. Fees, valid prices below $1, available cash, configured sizing, quote depth, signal checks and manual pause remain in effect. Multiple positions can collectively use most of the paper balance. Set the flag to false to restore the saved limits and target. Historical menu comparisons continue to test the separate 93¢ strategy.

## 2.6.0 · Reconnect and restart

Reload the unpacked extension once in Chrome. Pair with the new code and approve access to gbotai.org. The extension watches open 15m chart pages at /chart, including restored and newly opened tabs. It cannot sign you in, restore closed tabs or choose coins. Check for six current watchers on the dashboard.

The code stays in data/paper-pair.key and local Chrome extension storage. Keep both private. Observation exports exclude the code. Stop all & forget pairing clears the saved extension code and revokes site access. To rotate the recorder code, stop the recorder, delete data/paper-pair.key and start again.

The recorder retries unexpected exits after 2 seconds, backing off to 60 seconds. Ctrl+C stops it. Closing the launcher ends supervision. A shortcut to Start.bat with the --record argument in the Windows Startup folder launches the recorder at user sign-in. Remove that shortcut to turn off startup. The repository alone does not install startup shortcuts.

## Paper review

Run **Review.bat** in the installed project to reconcile the wallet and compare actual hold-to-settlement fills. The dashboard uses a recent activity window. The report reads the complete local paper ledger and timed books, excludes historical target orders from hold tests and uses the recorded quantity for each trade. Model edge equals locked confidence as a probability minus the fee-inclusive cost per contract. This is an uncalibrated estimate.

A stop triggers at a displayed bid at least 5, 10 or 20 cents below entry. The test uses the first recorded bid requested at least one second later, charges the modeled exit fee and requires sufficient displayed size. Gaps over ten seconds, missing exit observations and insufficient size exclude the trade from both sides of that comparison. Missing data can bias results. Drawdown uses realized results ordered by each scenario’s exit time and excludes intratrade moves. No change to entry, sizing, risk or exit settings. Keep local data private.

## Optional paper limits

With both `paper_settlement_only` and `guarded_hold` enabled in percent mode, entries reserve fees and use at most the configured percentage of available cash. Total open cost is capped as a percentage of current realized equity. Free cash after reserving a new entry must remain at or above opening equity times one minus the daily loss percentage. The day starts at 00:00 UTC. Profits increase the cushion. Prior positions remain open and can already exceed a newly selected limit.

Locked confidence must exceed the fee-inclusive break-even probability by strictly more than `min_edge_points` percentage points. This does not establish that the model is calibrated. The paper review tests 2% sizing, 6% combined exposure, 5% daily net loss and a 5-point margin against older settled holds with $100 initial cash, capping quantities at recorded fills. It separates future guarded fills. The legacy target and stop research menu uses different exit rules.
