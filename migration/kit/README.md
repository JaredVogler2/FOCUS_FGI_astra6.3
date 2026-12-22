# FOCUS FGI integration kit

Extract the entire archive first. Open index.html in a modern browser. Use api.html for the versioned service reference. api-docs.zip is a separate static API publishing bundle.

Use Python 3.12 for the disconnected exercises.

```sh
python -S prove_history.py
python -S match_catalog.py sample-columns.csv --contract etrac_impact
python -S check_mapping.py mapping.csv --contract etrac_impact
```

The last command should exit with code 1. The supplied worksheet has no approvals. Use the worksheet checker with a private copy. See discovery.html for the suggested evidence conventions and dependency checks. A zero exit only indicates the listed documentation was present.

- catalog.json and catalog.csv document public synthetic field intent.
- mapping.csv groups fields by proposed FGI destination in column C, `suggested_table_name`. Each contract has one suggested name. A logical group can be a table, view or calculation. Copy the sheet into a protected location and fill in the evidence starting at `mapping_id`. Reserve `schema_name` and `object_name` for real sources found privately. An empty approval field means unresolved.
- sql/ contains nine read-only metadata query examples and three local staging checks. Obtain review and validate bind conventions before use. The tools do not execute a query against a live database.
- mcp.example.json is a disabled placeholder. It contains no executable connection details.
- steering.example.md and prompts.md are optional private starting points, subject to security review.
- OpenAPI covers the synthetic service, separate from the ACP and MCP interfaces.

No production configuration, drivers, work credentials or actual mappings are supplied. The application source is a separate transfer. Do not upload real records, metadata exports, query results or a populated worksheet to public services.

## Hosting the app and API on Posit Connect

Open [the address comparison](connect.html#split). Give [POSIT_API_HANDOFF.md](POSIT_API_HANDOFF.md) and the Posit section in [prompts.md](prompts.md) to Kiro. It covers two restricted content items, a single combined review and a gateway for separate hosts. The included API docs are static. Implement and test the protected Python service in the private checkout before switching the UI.

## Private Ask FOCUS handoff

Give your coding agent `LLM_HANDOFF.md` with the matching source revision. Start with the two synthetic examples. The application answers them without an LLM. The first proposed model task is to recognize new wording for a read about a selected job or part.

Run `python -I -S -B ask_focus_eval.py --export` here to inspect 20 synthetic requests. Keep `ask_focus_intent.schema.json` and `ask_focus_eval.json` beside the script. The case file includes expected labels. Only the exported messages belong in a private model request. Follow the handoff for scoring, access tests and rollout. This kit never contacts a model.

## Full source rehearsal

The kit is a documentation and discovery package. For the database-to-dispatch rehearsal, use the separately approved full source ZIP for the exact reviewed commit. Follow handoff.html#import to verify the copy. From that verified source root, run `python -X utf8 -B -S -m migration.replay_slice` with Python 3.12 and IANA time zones. Compare the three synthetic shifts with integration.html#slice before private mapping begins.
