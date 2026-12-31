GBOTai 15-minute locked calls | Windows | Polymarket US paper research

This version pairs a signed-in Chrome chart with a local Python recorder.
No broker credentials, live balance, order submission, or phone access.
Use only where your membership and exchange terms allow this data use.

START
1. Use Git for Windows and Python 3.10+. Run Install.bat once for updates.
   Run Start.bat on your Windows VPS. Choose 1. Keep the window running.
   You should see a local pairing code and verified exchange markets. Use
   the code only on this machine. Restarting the bridge changes the code.
2. In desktop Chrome on the same VPS open chrome://extensions. Remove the
   previous paper extension if installed. Enable Developer mode, click Load
   unpacked, and select the new Browser directory. Pin the extension.
3. Sign in to https://gbotai.org/chart yourself. Pick one 15-minute coin,
   bring the full call card into view and choose the matching threshold.
   Open the extension, enter the local code and press Watch this chart.
   For other coins use separate chart tabs, if supported by GBOTai. Start
   each watcher separately. Confirm the correct asset remains on each tab.
   The watcher tries to resume after a refresh on the same chart tab.
   Verify the heartbeat. If permission expired, click Watch this chart again.
   Keep tabs active. A new browser session requires pairing again.
   Browser throttling, sleep and page changes can cause missed calls.
4. Watch the green badge and console. The first two seconds are ignored.
   A lock already present at startup is recorded locally as an observation
   only. Saved for replay means the receiver added a row to calls.csv.
   If the page clearly shows a new lock but the badge keeps waiting, the
   actual page text differs from the test fixture. Stop and review the
   format. No browser login or real-world signal was tested here.
5. Let the recorder finish each 15m round. After settlement press Ctrl+C
   to end recording, then choose 3 from the menu. This compares stops on completed calls.
   Results replace trades.csv and skipped.csv each run. Re-run for pending
   settlements. Ctrl+C stops recording. Only run one recorder at once.

DASHBOARD AND RECOVERY
- Option 1 opens http://127.0.0.1:18493/ on the recorder computer. If no
  browser opens, enter the address there. It is visible to local processes.
  Do not expose this server on a public interface or forward its port.
- Heartbeats run every five seconds on a recognized 15m card. Silent means
  no heartbeat for 15 seconds. Quotes disappear after eight seconds. Verify
  both indicators. A heartbeat does not prove that the next lock will parse.
- Delivery gets at most five attempts for temporary failures within ten
  seconds of the original lock. An expired or changed signal is ignored.
- The dashboard simulates the 93 cent target with no stop. Open positions
  stay reserved while waiting for a confirmed binary settlement. Downtime
  can miss a target. Historical calls are never submitted as new entries.
- The paper.sqlite ledger persists across updates. Changing paper_cash_usd
  affects new accounts and replays only. To start fresh, stop the recorder
  and archive the database and data CSVs in a separate backup directory.
- The local dashboard does not place trades. Real money and exchange
  credentials are never required. Menu option 2 only records quotes.

WHAT THE RECORDER DOES
- Uses only one visible 15m card per tab. Looks for Locked in, the threshold,
  confidence, exact lock offset, remaining time and side. Excludes best guesses.
  No extraction of phone notifications. A notification fixture is tested for
  agreement only. It lacks exact time and does not list recommended units.
- Sends structured fields to the local paired receiver on 127.0.0.1:18493.
  No full page text is saved. The extension stores one observation per
  asset/round locally. Save observations exports a JSON diagnostic log.
  Clear local log does not clear the Python data files.
- Clock must be synced. Thresholds follow the recorded defaults of 75%,
  except BNB at 80%. Change settings.json and the website together.
  The receiver checks clocks, a 10-second maximum lock age, at least 20
  seconds remaining and duplicates in calls.csv. File timestamps are UTC
  Unix seconds. Only new calls enter the study. No backdating to the lock.
- Records six public Polymarket US order books on a two-second polling
  interval plus network time. Keep the per-asset CSVs. A printed error
  means no quote for that sample. Check disk space over time.
- This is an independent US venue experiment. GBOTai's direction and
  reference prices can differ from US rules. The replay uses the US
  book and official US result for that asset and time, never the displayed
  GBOTai comparison price or its win label. Do not infer venue equivalence.

PAPER SETTINGS AND TEST METHOD
- Option 4 edits settings.json. Defaults are $100 starting cash, 92 cent
  maximum ask and 1% of unreserved cash. Entries share a 2% open cap and
  a 3% daily risk cap based on UTC day opening equity at cost. Open costs
  and realized losing trades reduce daily headroom. Wins do not reset it.
  The shared replay recalculates cash for each stop variant. The legacy
  balance columns in calls.csv are ignored. Placeholders are not fills.
- mode = percent uses percent_per_unit of available funds, fixed uses
  dollars_per_unit, recommended multiplies percent_per_unit by explicit
  units. The last mode skips both supplied examples because no units appear.
  Do not substitute confidence for units. Settings are paper examples.
- Entry uses the first observed chosen-side ask at least one second after
  receipt. Size is whole contracts capped by depth and budget. DOWN quotes
  complement the UP book. Reject nonpositive profit at the 93 cent target
  after estimated fees, missing depth, and stale or incomplete data.
- Model a sale at 93 cents on the first observed bid at least that high
  with sufficient size. For a stricter test set target_samples to 2 to
  require two successive observations. Displayed prices cannot prove fills.
  Reserve taker fees rounded up on both legs without rebates.
- Compare no stop with 5, 10, 15, 20, 25 and 30 cents below entry. A
  positive bid at or below a stop triggers an exit on the next sufficiently
  deep bid, possibly worse. A nonpositive stop never fires. Otherwise hold
  through settlement. Each stop has its own ledger. Skip gaps over eight
  seconds and histories missing the last eight seconds. Report exclusions.
- Replays release funds at modeled exits. They assume binary settlements
  are available at the round boundary and exclude incomplete rounds. This
  can overstate available funds or introduce selection bias. Review excluded
  calls for each variant. The dashboard waits for observed settlement.
- This can miss brief moves and overstate fills. No stop selection yet.
  Check a later, untouched sample before treating a result as evidence.
- Option 5 runs offline Python tests with synthetic calls. Developer test
  node test_capture.js checks reconstructed visible text and mocked events.
  No real trading settings or profiles are changed.

PUBLIC REFERENCES
https://docs.polymarket.us/fees
https://docs.polymarket.us/api-reference/events/get-event-by-slug
https://docs.polymarket.us/api-reference/markets/get-market-book
https://docs.polymarket.us/api-reference/markets/get-market-bbo

Option 9 compares entry caps and stops on a chronological split. Check
comparison.csv and unpaired.csv. See README.md for assumptions. No settings
are changed. Pause recording before replay. Paper entries now wait for
outstanding settlements and skip when the wallet and reserved costs differ.

2.4.0 PAPER EXECUTION
Use Pause entries on the dashboard to stop buys and cancel waiting calls.
It survives restarts. Recording, simulated exits and settlement continue.
Resume entries requires confirmation. Partial 93-cent exits release only
the filled cost basis. Each fill incurs a separately rounded fee estimate.
Left / bought shows remaining and original contracts. See README.md.
