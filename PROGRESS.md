# Synthetic development log

Each entry pins the tested revision before the log update. Run from the checkout with Python 3.12 and system tzdata.

## Baseline — 1208002eb5c6058052b658c26324484e8b01433e

- PASS `python -m unittest -v` (3). Optional probe `python -m pytest -q` failed, pytest absent. No third-party test dependency required.
- Inspected the previous project's scheduling reference, engine ledger, validation modules and cycle tooling read-only at 99169b0f31034dbac62d20c24ec18779a8e9902c. No legacy runs. Preserve the 33-group checklist, independent reconstruction and whole-cycle timing. Its full census dispatch and economic date offsets are superseded here.
- Next implement the normalized synthetic subset, replay and adversarial checks. No claim of legacy parity.

## Inventory abb70ff67601ca435cbf8195971d5648410121c8 and replay 8b9dc32570e28fbe90923f8f9580dc197ed77aad

- PASS `python -m unittest -v` (14), `python replay.py`. Checked three cuts and validator mutations. Two fully costed aircraft: count-first 900 versus selected 90. With the held third aircraft the total remains unknown.
- Initial manual run exposed a fixture inconsistency: an observed completion used a window reserved to external work. Moved that reservation to shift two before committing and repeated both commands. Standalone checks cover the removed and carried stops, a missing goal and an external dependency.
- Gaps remain in CONSTRAINTS.md. Next exercise the whole pipeline on matched 50k snapshots and fault injection.

## Failed trial 24f7bbe6307767150dabc7ba6d3621af36e557a4

- FAIL `python benchmark.py --jobs 1500 --out results/smoke`: initial modes matched, quiet rejected an unmet protected commitment. A tentative future operation was selected as a lock without evidence its prior chain had completed. The safety rejection is correct and remains enforced.
- Next supply independent exact protected inputs with explicit follow-up completion observations. Compare the entire previous projection separately for churn. Re-run at 3k and 50k.

## Scale e51e38fd4030a65efb6f3a9d244c86b867b505fb

- PASS `python benchmark.py --jobs 3000 --out results/pins` (21 matched runs) and `python benchmark.py --out results/reference` (21 matched runs, evidence/first-run.json). All 50,000 initial operations placed, 30/30 covered, 6,030,885 synthetic units. Worst ordinary verified board 8.3136 s. Injected cache failures recovered in the measured cycle. Quiet, busy, late, fallback and recovery have unknown fleet totals due to explicit stops. Only one assignment per shift is protected. Almost all tentative next-shift jobs churn because the source does not confirm most prior work.
- PASS `python -m unittest -q` at 1b9be86c1fd51734abb413891cfc592cde7a24b4 (20). Optional Ruff lint at this revision reported unused Booking import. Removed in the next change.
- FAIL `python -m unittest -q` at 0c04470809572e5829d9cc3bf10cc9bd621adb0d (24 passed, one fixture error). The new concurrency case replaced the external worker's roster entry. Retain it and recheck. Next verify every HTML cell and test individual certification bundles on the reference load.

## Readback ffa9d5595edf28938edb430b78a1c19dffd19ffc

- PASS `python -m unittest -q` (26), `python replay.py`, optional `ruff check *.py` (0.11.12). Corrected roster fixture retains outside duty. HTML projections with a swapped operation or person fail independent parsing. The same cutoff and phase checks remain mandatory.
- Next remeasure with eight independently specified protected slots per shift, observed completion events for those slots and explicit inspector credentials. Preserve the first trial for comparison rather than pooling unlike runs.
