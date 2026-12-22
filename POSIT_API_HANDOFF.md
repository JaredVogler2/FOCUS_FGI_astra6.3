# FOCUS FGI on Posit Connect

## Assignment for the private Kiro team

Give the app and its Python API independent release histories. Start with **two protected content items on one HTTPS origin** if the Connect administrator can authorize the same person at both. Keep the scheduling worker outside web requests. Prove the path with synthetic records and a restricted viewer before connecting any work data.

This is a design and acceptance guide. The public source packages a combined synthetic review. It does not supply a deployable private API or enterprise authentication. In the extracted Kiro kit open `connect.html#split`. In the full checkout open `web/guide/connect.html#split`. Use the complete verified source for application work.

## 1. Agree on the addresses

Record the actual direct content URLs, owners, access groups, deployment GUIDs and previous good bundle IDs in a **private** release record. These examples use invented paths, including an optional proxy prefix. Replace every path with the one assigned by the administrator.

| Purpose | Example address | Connect content |
| --- | --- | --- |
| Browser app | `https://connect.example.org/site/fgi/` | Restricted static HTML if direct user authentication works, otherwise a protected web backend |
| FGI service base | `https://connect.example.org/site/fgi-api/` | Restricted Python WSGI or ASGI application |
| First service read | `https://connect.example.org/site/fgi-api/api/v1/status` | A route within that Python application |
| Optional developer guide | `https://connect.example.org/site/fgi-docs/` | Static reference with two OpenAPI files |

Use assigned `/content/<guid>/` URLs or approved vanity paths, with the external prefix and trailing slash. Use the browser-visible URL after redirects. Avoid dashboard wrapper URLs. The FGI content URL is distinct from Posit’s administration API.

| Browser path | Decision |
| --- | --- |
| Same scheme, host and effective port, two paths | No cross-origin permission is needed. Verify access to **both** items, cookie path, sign-in expiry and the user identity seen by the API. A path is not a security boundary. |
| Different origin, or direct user identity unavailable | Prefer an approved proxy or an app backend under the UI origin. Map a fixed route to the API. Authenticate both hops and preserve the verified end user and audience with approved delegation. A static site cannot proxy requests. |
| Direct request across origins | Use only with administrator support. Posit documents CORS as disabled by default. Follow the checks below before allowing any business data. |
| One combined application | Keep the existing relative URLs under one content item if independent releases are unnecessary. The sample `connect_review:app` demonstrates routing only. |

## 2. Build the Python service first

1. Use `service_lab/README.md` and `web/api-docs/service-openapi.json` as a synthetic contract rehearsal. Start with `GET api/v1/status` and `GET api/v1/outlook/dispatch`. The latter returns JSON. The demo HTML board, parts, tracker, runtime and Ask FOCUS routes need authorized private implementations or explicit replacements. Compare the public `openapi.json` separately. **Do not repoint the entire demo at the smaller service contract.**
2. Replace the fixture identities, site clock, synthetic flags, archived evidence and local SQLite journal. Define the private schema and version explicitly. Read from shared, durable publications with recorded source completeness. Use one controlled publisher per site and cutoff. The worker owns acquisition, optimization and independent verification. Keep frozen assignments separate from the forecast, intrashift events and reviews.
3. Expose an importable application object. One possible private layout is `fgi-api/fgi_api.py` exporting `app` alongside its approved dependencies. Honor WSGI `SCRIPT_NAME` and `PATH_INFO` or the equivalent ASGI root path. Register `/api/v1/status` inside the application. Let the proxy or Connect add the external content mount exactly once. Do not start a listener, solver or background scheduler at import.
4. Accept the Connect identity only from the secured server path after proving clients cannot supply or override it. Confirm the site's `Posit-Connect-Credentials` format, stable user IDs and group mapping. Trusted middleware must bind the authenticated subject to the service. A browser-supplied employee ID, role or forwarding header grants no rights. Deny absent or ambiguous identities.
5. Authorize site, role, MBU, superintendent position, team, fields and actions on **every** route, including exports and machine reads. Use a separate redacted customer view. Return sensitive data with `Cache-Control: private, no-store`. Keep signing material, database credentials and model tokens server-side. Kiro’s network access does not transfer to Connect.

### Administrator sequence

Build clean, reviewed folders from an allowlist in the private project. Exclude source extracts, real worksheets, local journals, tests with fixture grants, credentials and development settings. Pin requirements and verify the target Python runtime. The following are **templates for a future private WSGI build**. `fgi_api:app`, `approvedServer` and these directories are placeholders. For ASGI use the supported `fastapi` command family. Confirm installed CLI syntax before use.

```sh
# Local manifest generation. Inspect the file list and entry point before transfer.
posit connect write-manifest api --help
posit connect write-manifest api --entrypoint fgi_api:app --python "$(command -v python)" fgi-api
```

In a restricted staging environment, establish the owner, viewer groups, target item and secret bindings before exposing any operational data. Use your organization's approved publishing path. Never publish the parent folder. If the CLI cannot guarantee the intended visibility, have the administrator provision the restricted item first.

```sh
# Publishing examples only, after authorization and target verification.
posit connect deploy manifest -n approvedServer fgi-api/manifest.json
# Only for a static UI with proven, direct end-user authentication.
posit connect deploy html -n approvedServer fgi-ui/
# Optional static documentation.
posit connect deploy html -n approvedServer fgi-api-docs/
```

Record the API's direct URL first. Prove a restricted status read, then set the UI's approved base and publish the compatible UI. If using a web backend, use its own Python manifest in place of the static UI command. Keep a compatibility window for already-open mobile tabs. The review packager's `fgi-api-docs/` folder serves documentation only.

## 3. Wire one client to the intended service

Use a reviewed deployment setting for the service root. Allow only approved destinations. Never get the base from the URL query, hash, a chat message or a user-entered field. This example demonstrates **URL construction only**. It sends nothing.

```js
const apiRoot = new URL("https://connect.example.org/site/fgi-api/");
const statusURL = new URL("api/v1/status", apiRoot);
const dispatchURL = new URL("api/v1/outlook/dispatch", apiRoot);
```

- A leading slash drops the mount. A missing trailing slash replaces its last segment. Avoid duplicating `api/v1`. Leave UI assets, video and navigation on the UI root. Review `web/app.js`, `web/economics.js`, `web/visits.js`, the tab-only demo client, download links, agent discovery and board navigation. Check all remaining relative URL constructions. Review server-generated links too.
- Start with one status read under the signed-in user. Require a successful non-redirected JSON response of the expected schema, environment, site and current, unexpired publication. A login page may return HTTP 200. Reject it. Withhold dispatch for missing, withdrawn, future, expired or mismatched results. Do not fall back to public data or yesterday's assignments.
- Pin publication, plan, source revision, forecast and availability versions as appropriate. Recheck status after reading a multi-page board. On a change discard the mixed selection and reload. Clear sensitive views on logout or access loss. Display historical work only under explicit history access.
- Start read-only. For writes enforce server permission, origin and CSRF checks, version checks, retry keys and audit. Never retry a submission blindly after a session or shift change. Use a distinct, least-privileged machine principal for each approved consumer. Ask FOCUS, MCP and ACP must enforce the same data scope. A shared service account alone cannot establish the viewer's authority.

### If browsers must cross origins

Check the exact scheme, host and port with the Connect administrator. Confirm the deployment policy's scope, including other content hosted on the same origin. Avoid a server-wide permission change just for FGI. Configure one consistent CORS response across the proxy, Connect and application. Allow only the reviewed origin, methods and headers. Test `OPTIONS` for a JSON write without a sign-in redirect. Check browser `connect-src` policy and cookie restrictions. Cookie-based cross-origin requests require an approved credentialed client and credential support on the response. A wildcard origin is invalid for this flow. Do not put an API key in a browser or weaken authentication to fix a CORS error. If delegation or browser credentials fail, return to the gateway or the combined deployment.

## 4. Run a disconnected check

From the full verified source, CPython 3.12 with site time zone data can run these checks without drivers or network access.

```sh
python -B -S build_guide.py --check
python -B -S -m unittest -v test_guide.Guide.test_posit_handoff_follows_both_contracts test_service_lab.Rehearsal.test_separate_connect_api_mount
```

The second test simulates the mount and signed-in users at the WSGI boundary. On the busy synthetic opening it expects 9 Quality assignments and 390 for the manager. It checks missing or unauthorized users and a withdrawn publication. This does not test your actual session, proxy, deployment or data. Repeat those checks in private staging.

## 5. Release evidence to keep

| Test | Expected result |
| --- | --- |
| Phone and desktop, direct content and proxy prefix | The app calls only the approved API mount. Imports, deep links, job lookup, lead board and exports reach the right origin and version. |
| App access without API access, two teams, customer, signed out and expired session | A denied request cannot return another scope. No previous user's rows or cached evidence remain. A sign-in redirect or HTML response is handled as a failed read. |
| Worker restart, stale publication, interrupted update and source correction | Both API processes see the same durable revision. No partial release, synthetic fallback or mutation of the opening board. |
| API then UI upgrade, rollback, old tab and one repeated report | Older compatible clients work or request a refresh. Repeating an authorized report produces one event. Roll back to the previous compatible pair without reviving revoked work. |
| Busy shift, ordinary fallback and network delay | Time from the earlier of first pull or cutoff through a complete authorized, verified lead board on a real device. Include authentication and proxy time. Require ≤15 minutes for ordinary runs. Record forecast, initial build and exceptional recovery separately. |

Record the app and API bundle IDs, release revision, anonymized test role, outcome, timing and rollback evidence. Keep failed trials. Stop the rollout on an access leak, unexpected origin, incomplete board or mixed publication. Preserve the last approved software pair while withholding any expired plan.

## Official references

- [Posit Connect Python applications and APIs](https://docs.posit.co/connect/user/publishing-cli-apps/)
- [Vanity URLs](https://docs.posit.co/connect/cookbook/vanities/)
- [Credentials for content](https://docs.posit.co/connect/admin/appendix/advanced-user-group/#content-credentials)
- [Cross-origin access](https://docs.posit.co/connect/admin/security/embedding-cors/#cors)
