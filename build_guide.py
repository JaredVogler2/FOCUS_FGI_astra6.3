"""Build offline documentation and bounded, deterministic synthetic handoff bundles."""

import argparse
from csv import DictWriter
from io import BytesIO, StringIO
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from migration.api_reference import operations
from migration.site import (
    BASE,
    KIT,
    PAGES,
    ROOT,
    block,
    catalog,
    constraints,
    dictionary,
    discovery,
    overview,
    protocol,
    shell,
)
from workspace import schema
from service_lab.contract import schema as service_schema

TARGET = ROOT / "web"
BASIC = (
    "contract",
    "field",
    "suggested_table_name",
    "layer",
    "domain",
    "type",
    "intent",
    "grain",
    "join",
    "check",
    "search",
    "source",
)
MAPPING = (
    "mapping_id",
    "engine",
    "catalog",
    "schema_name",
    "object_name",
    "source_columns",
    "source_grain",
    "business_key",
    "join_rule",
    "units_timezone",
    "null_rule",
    "effective_at",
    "recorded_at",
    "correction_policy",
    "transform_version",
    "query_reference",
    "freshness_limit",
    "security_class",
    "owner",
    "profile_evidence",
    "test_reference",
    "decision",
    "approved_by",
    "approval_date",
    "exception",
)
EXTRA = (
    "ask_focus_eval.py",
    "ask_focus_eval.json",
    "ask_focus_intent.schema.json",
    "prove_history.py",
    "match_catalog.py",
    "check_mapping.py",
    "sample-columns.csv",
    "mcp.example.json",
    "steering.example.md",
    "prompts.md",
    "README.md",
)
QUERIES = (
    "as-known",
    "revision-checks",
    "join-checks",
    *(
        f"{engine}-{what}"
        for engine in ("oracle", "teradata", "sqlserver")
        for what in ("columns", "keys", "lineage")
    ),
)


def grid(mapping=False):
    out = StringIO(newline="")
    writer = DictWriter(out, BASIC + (MAPPING if mapping else ()), lineterminator="\n")
    writer.writeheader()
    for record in catalog:
        for field in record["columns"]:
            row = {k: record[k] for k in BASIC if k in record}
            row.update(
                field=field["name"],
                type=field["type"],
                intent=field["intent"],
                search=field["search"],
            )
            if any(
                str(s).lstrip().startswith(("=", "+", "-", "@")) for s in row.values()
            ):
                raise ValueError("Unexpected spreadsheet formula prefix in dictionary")
            writer.writerow(row)
    return out.getvalue().encode()


def serialize(value):
    return (
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()


def archive(files):
    out = BytesIO()
    with ZipFile(out, "w") as dest:
        for name, content in sorted(files.items()):
            item = ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            dest.writestr(item, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    return out.getvalue()


def bundle_copy(contents, absent):
    """Replace self-downloads with a working in-document link inside an archive."""
    copy = {}
    for name, value in contents.items():
        if name.endswith(".html"):
            text = value.decode()
            for omitted in absent:
                text = re.sub(
                    r'<a class="download" href="'
                    + re.escape(omitted)
                    + r'" download>[^<]+</a>',
                    '<a class="download" href="openapi.json" download>OpenAPI ↓</a>'
                    if omitted == "api-docs.zip"
                    else '<a class="download" href="catalog.html">Dictionary</a>',
                    text,
                )
                text = re.sub(
                    r'<a href="' + re.escape(omitted) + r'" download>([^<]+)</a>',
                    r"\1",
                    text,
                )
                if omitted == "api-docs.zip":
                    text = text.replace("Standalone docs ↓", "")
                if omitted == "kiro-kit.zip":
                    text = text.replace(
                        "Download kiro-kit.zip and extract the whole archive before opening",
                        "Keep the extracted files together when opening",
                    )
            value = text.encode()
        copy[name] = value
    return archive(copy)


def render():
    raw = schema()
    fragments = {
        "dictionary": dictionary(),
        "operations": operations(raw),
        "queries": discovery(),
        "proofs": "\n".join(
            '<details class="query"><summary>'
            + title
            + "</summary>"
            + block((KIT / "sql" / (file + ".sql")).read_text(), file + ".sql")
            + "</details>"
            for file, title in (
                ("revision-checks", "Check revisions and time ties"),
                ("as-known", "Reconstruct the event stream as known"),
                ("join-checks", "Find missing and ambiguous impact joins"),
            )
        ),
        "protocol": protocol(),
        "mcp-example": block(
            (KIT / "mcp.example.json").read_text(),
            "Disabled example · mcp.example.json",
        ),
        "walk": overview(),
        "rules": constraints(),
        "rules-count": "33",
        "tables": str(sum(d["layer"] == "SQLite" for d in catalog)),
        "records": str(len(catalog)),
        "fields": str(sum(len(d["columns"]) for d in catalog)),
    }

    def page(key, standalone=False):
        text = (BASE / "pages" / (key + ".html")).read_text().strip()
        text = re.sub(r"\{\{([a-z-]+)\}\}", lambda m: fragments[m[1]], text)
        html = shell(key, text, standalone=standalone)
        return ("\n".join(s.rstrip() for s in html.splitlines()) + "\n").encode()

    shared = {
        "guide.css": (BASE / "guide.css").read_bytes(),
        "guide.js": (BASE / "guide.js").read_bytes(),
        "openapi.json": serialize(raw),
        "service-openapi.json": serialize(service_schema()),
    }
    api = {**shared, "index.html": page("api", standalone=True)}
    api["api-docs.zip"] = bundle_copy(api, ["api-docs.zip"])
    docs = {
        **shared,
        "api-docs.zip": api["api-docs.zip"],
        **{key + ".html": page(key) for key in PAGES},
        "catalog.json": serialize(
            {"version": 1, "synthetic": True, "records": catalog}
        ),
        "catalog.csv": grid(),
        "mapping.csv": grid(True),
    }
    kit = {
        **docs,
        "LLM_HANDOFF.md": (ROOT / "LLM_HANDOFF.md").read_bytes(),
        "POSIT_API_HANDOFF.md": (ROOT / "POSIT_API_HANDOFF.md").read_bytes(),
        **{entry: (KIT / entry).read_bytes() for entry in EXTRA},
        **{f"sql/{n}.sql": (KIT / "sql" / (n + ".sql")).read_bytes() for n in QUERIES},
    }
    docs["kiro-kit.zip"] = bundle_copy(kit, ["guide-site.zip", "kiro-kit.zip"])
    docs["guide-site.zip"] = bundle_copy(docs, ["guide-site.zip"])
    return {
        directory + "/" + name: data
        for directory, items in (("guide", docs), ("api-docs", api))
        for name, data in items.items()
    }


def build(check=False, target=TARGET):
    files = render()
    for folder in ("guide", "api-docs"):
        other = {
            p.relative_to(target).as_posix()
            for p in (target / folder).rglob("*")
            if p.is_file()
        } - files.keys()
        if other:
            raise ValueError(
                "Unexpected files in public documentation directory "
                + str(sorted(other))
            )
    changed = []
    for name, data in files.items():
        file = target / name
        if file.is_file() and file.read_bytes() == data:
            continue
        if check:
            changed.append(name)
        else:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
    if changed:
        raise ValueError(
            "Stale generated guide. Run python -S build_guide.py. Changed "
            + str(changed)
        )
    print(
        f"{'Verified' if check else 'Built'} {len(files)} public files, {len(catalog)} records, {sum(len(d['columns']) for d in catalog)} fields"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    build(cli.parse_args().check)
