"""Make three isolated, local Posit Connect review directories from a Git release.

No server, credentials or publishing. Only the explicit public files at HEAD
are considered, even when the checkout contains private or ignored files.
Recheck against the same commit after transfer and after CLI manifest creation.
"""

import argparse
from hashlib import sha256, md5
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
# Positive lists, including the sources checked by both frozen implementation IDs.
MODULES = """
audit_fleet audit_report benchmark check_inspection_scale check_readiness
connect_review contracts decision_contract decision_data decision_service decision_explain interventions demo_shifts etrac experience experience_benchmark fgi_scope
fleet_baseline fleet_beam fleet_benchmark fleet_board fleet_bound fleet_cases fleet_claims
fleet_certificate fleet_closeout_audit fleet_cost fleet_crew fleet_cycle fleet_deadlines
fleet_decision fleet_dispatch fleet_evaluation fleet_exchange fleet_explain fleet_follow
fleet_global fleet_intake fleet_limits fleet_neighborhood fleet_oracle fleet_order_check
fleet_organization fleet_price_lp fleet_quality fleet_ranks fleet_release fleet_results
fleet_search fleet_slack fleet_source fleet_study_view fleet_suffix forward_archive
fleet_training training_risk fleet_inspection fleet_views
forward_audit forward_benchmark forward_decision forward_delivery forward_explain
forward_impact forward_projection forward_quality forward_release forward_risk
forward_solver forward_source forward_supply forward_verify hosted inspection_catalog
inspection_demo inspection_events inspection_view inspections knowledge management model
operations planner reference_view refresh replay_graph run_times sensitivity shift_calendar
shift_cycle verify whole_soi workforce workload worklog workspace
""".split()
WEB = """
analytics.css analytics.html analytics.js app.js economics.css economics.js
command.css command.js
fleet-board.css fleet-board.js fleet-follow.js fleet-results.css fleet-results.js
fleet-reviews.css fleet-reviews.js fleet-training.css fleet-training.js
fleet-inspections.css fleet-inspections.js visits.html visits.js
fleet-study.js icons.js index.html inspections.js management.js outlook.css outlook.js
roles.css roles.js shift-practice.js
walkthrough.html walkthrough.css walkthrough.js walkthrough.vtt walkthrough.mp4
walkthrough.webp shift-card.pdf video-qr.png
preview.js style.css
""".split()
DOCS = "index.html guide.css guide.js openapi.json service-openapi.json api-docs.zip".split()
GUIDE = (
    DOCS
    + """api.html ask-focus.html catalog.csv catalog.html catalog.json
connect.html cutover.html discovery.html guide-site.zip handoff.html integration.html
kiro-kit.zip mapping.csv""".split()
)
SCENES = "initial quiet busy late removal fallback recovery".split()
SUITES = (
    "development heldout stress challenge_a challenge_b challenge_c challenge_d".split()
)
APP = "fgi-review"
STATIC = {"fgi-guide": "guide/guide-site.zip", "fgi-api-docs": "api-docs/api-docs.zip"}
ENTRYPOINT = "connect_review:app"
REQUIREMENTS = b"# Standard library only. Provide CPython 3.12 and OS time zone data.\n"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def allowlist():
    return {
        ".python-version",
        "FLEET_QUALITY.md",
        "FORWARD_QUALITY.md",
        *(m + ".py" for m in MODULES),
        *("web/" + name for name in WEB),
        *("web/guide/" + name for name in GUIDE),
        *("web/api-docs/" + name for name in DOCS),
        *(
            "fixtures/synthetic_" + k + ".csv"
            for k in ("clock", "completions", "etrac")
        ),
        *(
            "evidence/" + k + ".json"
            for k in (
                "reference",
                "render-verified",
                "inspection-scale",
                "fleet-evaluation",
                "forward/conditions",
            )
        ),
        *("evidence/job-network/" + s + ".jsonl.gz" for s in SCENES),
        *("evidence/decisions/" + s + ".json.gz" for s in SCENES),
        "evidence/shift-views/inventory.json",
        *(
            f"evidence/shift-views/{policy}-{scene}.json.gz"
            for policy in ("economics", "outlook")
            for scene in SCENES
        ),
        *(
            f"evidence/{prefix}fleet-artifacts/{s}.zip"
            for prefix in ("", "forward/")
            for s in SCENES
        ),
        *(
            f"evidence/{prefix}{name}.json"
            for prefix in ("fleet-", "forward/")
            for name in [
                *SUITES,
                "refresh",
                "decision",
                *("prices-" + k for k in SUITES),
            ]
        ),
    }


def git(*args):
    return subprocess.check_output(("git", *args), cwd=HERE)


def committed(sha, expected):
    present = set(git("ls-tree", "-r", "-z", "--name-only", sha).decode().split("\0"))
    missing = sorted(expected - present)
    need(
        not missing,
        f"Release incomplete at {sha}. Missing {len(missing)} required files, including {', '.join(missing[:4])}",
    )
    # Never copy working-directory contents, the .git directory, active feedback
    # or a database catalog. Also reject symbolic links inside the pinned tree.
    payload = git("archive", "--format=tar", sha, "--", *sorted(expected))
    files = {}
    with tarfile.open(fileobj=BytesIO(payload), mode="r:") as src:
        for item in src:
            if item.isdir():
                continue
            need(
                item.isfile() and item.name in expected and item.name not in files,
                "Unexpected or unsafe archive member",
            )
            files[item.name] = src.extractfile(item).read()
    need(set(files) == expected, "Release archive differs from allowlist")
    return files


def unpack(data, expected):
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.namelist()
        need(
            len(entries) == len(expected) and set(entries) == expected,
            "Static site inventory changed",
        )
        return {p: archive.read(p) for p in entries}


def contents(sha):
    need(re.fullmatch(r"[0-9a-f]{40}", sha), "Invalid release commit")
    source = committed(sha, allowlist())
    files = {APP + "/" + p: b for p, b in source.items()}
    files[APP + "/requirements.txt"] = REQUIREMENTS
    files[APP + "/review-commit.txt"] = (sha + "\n").encode("ascii")
    for name, zipfile in STATIC.items():
        names = GUIDE if name == "fgi-guide" else DOCS
        entries = unpack(source["web/" + zipfile], set(names) - {Path(zipfile).name})
        files.update({name + "/" + k: v for k, v in entries.items()})
    inventory = dict(
        synthetic=True,
        commit=sha,
        entrypoint=ENTRYPOINT,
        sha256={path: sha256(data).hexdigest() for path, data in sorted(files.items())},
    )
    files["review-inventory.json"] = (
        json.dumps(inventory, indent=2, sort_keys=True) + "\n"
    ).encode()
    return files


def check_manifest(manifest, files):
    """Match the Posit CLI v1 publishing manifest to the staged file list."""
    keys = {"version", "metadata", "python", "locale", "environment", "files"}
    need(
        isinstance(manifest, dict)
        and set(manifest) == keys
        and isinstance(manifest["python"], dict)
        and isinstance(manifest["files"], dict)
        and isinstance(manifest["locale"], str)
        and re.fullmatch(r"[\w.\-@]{1,64}", manifest["locale"]),
        "Unexpected manifest shape. Check the publishing client version",
    )
    py = manifest["python"]
    need(
        manifest["version"] == 1
        and manifest["metadata"] == {"appmode": "python-api", "entrypoint": ENTRYPOINT},
        "Unexpected application or entrypoint",
    )
    need(
        set(py) == {"version", "package_manager"}
        and isinstance(py["package_manager"], dict)
        and set(py["package_manager"]) == {"name", "version", "package_file"}
        and py["package_manager"]["package_file"] == "requirements.txt"
        and py["package_manager"]["name"] == "pip"
        and re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", str(py["package_manager"]["version"]))
        and re.fullmatch(r"3\.12\.\d+", str(py["version"]))
        and manifest["environment"] == {"python": {"requires": "~=3.12.0"}},
        "Review needs a Python 3.12 manifest using requirements.txt",
    )
    appfiles = {
        k[len(APP) + 1 :]: v for k, v in files.items() if k.startswith(APP + "/")
    }
    listed = manifest["files"]
    need(
        set(listed) == set(appfiles),
        "Manifest does not contain the exact application inventory",
    )
    # Check the CLI's transfer fields for interoperability. The independent
    # release inventory uses SHA-256 and exact Git file comparisons.
    for name, data in appfiles.items():
        need(
            listed[name] == {"checksum": md5(data, usedforsecurity=False).hexdigest()},
            "Manifest checksum differs from staged content",
        )


def unique_keys(pairs):
    row = dict(pairs)
    need(len(row) == len(pairs), "Ambiguous duplicate manifest key")
    return row


def inspect(folder, files):
    need(
        folder.is_dir() and not folder.is_symlink(),
        "Review staging folder is missing or linked",
    )
    paths = set()
    directories = {parent.as_posix() for p in files for parent in Path(p).parents}
    for path in folder.rglob("*"):
        name = path.relative_to(folder).as_posix()
        need(not path.is_symlink(), "Symlink found in staging area")
        if path.is_dir():
            need(name in directories, "Unexpected directory in staging area")
        else:
            need(path.is_file(), "Staging area must contain regular files")
            paths.add(name)
    manifest = APP + "/manifest.json"
    if manifest in paths:
        check_manifest(
            json.loads((folder / manifest).read_bytes(), object_pairs_hook=unique_keys),
            files,
        )
        paths.remove(manifest)
    need(paths == set(files), "Missing or unexpected files in staging area")
    for name, data in files.items():
        need(
            (folder / name).read_bytes() == data,
            f"Staged file differs from the release at {name}",
        )


def stage(folder, files):
    need(
        not folder.exists() and not folder.is_symlink(),
        "Choose a new staging directory",
    )
    folder.mkdir(parents=True)
    for name, data in files.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(data)


def command():
    return [sys.executable, "-I", "-S", "-B", str(HERE / "check_connect_stage.py")]


def profile(target, files, sha):
    inspect(target, files)
    result = subprocess.run(
        command() + ["--profile"], check=True, stdout=subprocess.PIPE, cwd=target / APP
    )
    inspect(target, files)
    return dict(
        app_commit=sha,
        inventory=sha256(files["review-inventory.json"]).hexdigest(),
        **json.loads(result.stdout, object_pairs_hook=unique_keys),
    )


def smoke(folder):
    # Interpreter isolation prevents the source tree, PYTHONPATH, user
    # packages and the publishing client's environment from masking omissions.
    subprocess.run(
        command(),
        check=True,
        cwd=folder / APP,
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    action = ap.add_mutually_exclusive_group(required=True)
    action.add_argument("--stage", type=Path)
    action.add_argument("--check", type=Path)
    action.add_argument(
        "--profile",
        type=Path,
        help="Measure local cold, warm and concurrent reads of a checked transfer",
    )
    args = ap.parse_args()
    target = args.stage or args.check or args.profile
    try:
        sha = git("rev-parse", "HEAD").decode().strip()
        files = contents(sha)
        if args.profile:
            print(json.dumps(profile(target, files, sha), indent=2))
            return
        if args.stage:
            need(
                not target.exists() and not target.is_symlink(),
                "Choose a fresh staging directory",
            )
            target.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=target.parent) as tmp:
                prepared = Path(tmp) / "transfer"
                stage(prepared, files)
                smoke(prepared)
                inspect(prepared, files)
                need(
                    not target.exists() and not target.is_symlink(),
                    "Destination changed",
                )
                prepared.rename(target)
        else:
            inspect(target, files)
            smoke(target)
            inspect(target, files)
        print(f"Verified {len(files) - 1} staged files from {sha}")
        print("Inventory SHA-256", sha256(files["review-inventory.json"]).hexdigest())
        print("Synthetic review only. No publishing or server access.")
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"Staging failed. {e}") from e


if __name__ == "__main__":
    main()
