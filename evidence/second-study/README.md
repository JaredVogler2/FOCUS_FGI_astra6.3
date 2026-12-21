# Frozen four-method comparison

This folder retains the exact development, replication, challenge and refresh reports, the decision, the price certificates and the smaller tests from the four-method comparison. The [full release](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/tree/15e7030649cd1075850684516dfaf1f48079b70e) includes the original browser workspace and all 140 archived files. Its measurement revision was `4ac1d5628679dfd662b80e1e7450bd4083ab918e`. The final release preserves the measured implementation fingerprint.

Use a new directory to check this historical revision. Instructions inside archived documents refer to paths relative to that checkout.

```sh
mkdir ../fgi-four-method
git archive 15e7030649cd1075850684516dfaf1f48079b70e | tar -x -C ../fgi-four-method
cd ../fgi-four-method
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest -q
python fleet_evaluation.py --markdown | cmp - FLEET_DECISION.md
python fleet_evaluation.py | cmp - evidence/fleet-evaluation.json
python fleet_quality.py | cmp - FLEET_QUALITY.md
python fleet_release.py --verify
```

[Original decision](FLEET_DECISION.md) · [Quality limits](FLEET_QUALITY.md) · [Commands and assumptions](FLEET_SEARCH.md) · [New experiments](../../ENGINE_DECISION.md) · [Current decision](../../FLEET_DECISION.md)
