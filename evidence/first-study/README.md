# Frozen three-method comparison

This folder preserves the original raw receipts for the baseline, delay dispatch, and bounded search, including the matched input refresh experiment. The decision was made before testing global capacity orderings. Original evidence uses its own measured code fingerprint. The [original source, executable UI, tests and complete held-out files](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/tree/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7) are retained together in Git.

To verify that exact version without changing the active branch, use a new, empty directory. All inputs are synthetic.

```sh
mkdir ../fgi-first-study
git archive 4a54e92ab1c9639cca416777ac4fea8dc2eae9a7 | tar -x -C ../fgi-first-study
cd ../fgi-first-study
python -m unittest -q
python fleet_evaluation.py --markdown | cmp - FLEET_DECISION.md
python fleet_quality.py | cmp - FLEET_QUALITY.md
python fleet_release.py --verify
```

[Original decision](FLEET_DECISION.md) · [Original quality limits](FLEET_QUALITY.md) · [Original commands](FLEET_SEARCH.md) · [Current decision](../../FLEET_DECISION.md)
