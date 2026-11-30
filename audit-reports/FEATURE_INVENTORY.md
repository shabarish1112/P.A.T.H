# Feature and surface inventory

A feature is a logical workflow; the same UI can contain both working functions and verified defects. **Working** means evidence exists for the scoped implementation, not a production guarantee. **Broken** denotes a verified material defect. **Incomplete** denotes a missing capability or policy gap. **Unverified** denotes an execution boundary.

## Application routes and surfaces

- Public: /login. Protected: /, /datasets, /transactions, /profiles/:kind, /control, /anomalies, /investigation, /investigation/:transactionId, /analytics, /queue, /change-password. /admin additionally requires admin. Unknown routes redirect.
- Profiles render vendor and agency variants; Investigation renders lookup and selected-payment variants. These account for the 14 screen variants captured at six widths.
- Roles: analyst (read and run analysis), reviewer (analyst capabilities plus review decisions), admin (review, user and dataset administration, audit log). Password-change-required accounts are restricted server-side.
- Shared controls: sidebar, top navigation, mobile drawer/backdrop and Escape handling, logout, onboarding disclosure, async retry/empty states, tables and row actions, status badges, toasts and charts. Forms cover login, password change, user creation, CSV/ZIP imports, manual model configuration, transaction lookup, profile search, and review decisions.
- Background work: automatic and manual anomaly jobs, lease heartbeat and stale-job handling, supervised bundle training during import, scheduled retention. Integrations: Mongo/PyMongo, optional Redis, optional Ollama, browser/Vite, Docker/Caddy/Nginx, GitHub CI/release and Vercel configuration.
- Authentication: Argon2 password verification, memory-only browser access token, rotating HttpOnly refresh cookie, refresh reuse detection, token version invalidation, password change/reset, server role dependencies and client route guards.
- Logging: structured request status/timing and correlation IDs, generic exception responses, model job exceptions, immutable-style audit events under scoped database permissions, health endpoints, user toasts and error boundary.

Detailed line-level listings for 259 files, 35 declared API operations, 171 database call sites, and 96 JSX control declarations are in [inventory.json](evidence/inventory.json). [Browser evidence](evidence/browser-audit.json) includes rendered controls, dimensions, synthetic route variants, axe results and captured errors. Repeated row controls are described by their shared implementation; not every individual record was clicked.

## Workflow status

| Feature | Status | Evidence or limitation |
|---|---|---|
| Login and protected routes | Working | Isolated normal sign-in, unauthorized browser redirect and backend role tests |
| Refresh rotation and reuse detection | Working | Backend security suite; multi-tab UX not verified |
| Logout | Incomplete | Browser logout works; access-token expiry window AUD-016 |
| Forced password change | Working | Backend/frontend tests and six forced-change screen captures |
| Admin account creation | Working | API probe and frontend tests; initial credential policy AUD-015 |
| Admin role updates, deactivation, reset | Incomplete | Server tests pass; UI lifecycle actions absent AUD-011 |
| CSV upload and validation | Working | Backend tests, isolated probes, validation rendering; extreme amount case AUD-019 |
| Seven-file ZIP and CSV import | Working | Backend suite and isolated populated browser data; production-scale upload not verified |
| Dataset replacement and history | Working | Backend integration and active/archive rendering |
| Inactive dataset removal | Broken | Dependent records remain AUD-003 |
| Automatic IF/EIF/DIF | Working | Backend integration exercises both upload types; progress visible in browser |
| Manual model controls | Working | Frontend and backend tests; now under advanced disclosure |
| Restart recovery | Incomplete | Stale work becomes failed instead of resuming AUD-005 |
| Dashboard metrics | Broken | Top-K metric is mislabeled AUD-007 |
| Dashboard explanation and critical links | Working | Frontend and backend suites; unscreened copy AUD-026 |
| Monthly chart rendering | Working | Populated isolated browser with explicit lookup compatibility shim; real Mongo query not verified here |
| Anomaly risk filtering | Working | Frontend tests and populated screen |
| Anomaly browsing above 500 | Incomplete | No cursor pagination AUD-009 |
| Transaction search and pagination | Working | Backend/frontend tests; populated browser route |
| Investigation lookup and evidence | Working | Backend/frontend tests and populated/empty screenshots |
| Supervised scoring and evaluation | Working | Backend tests for training and predictions; evaluation and results rendered |
| Vendor and agency profiles | Working | Both populated variants rendered; backend scope tests |
| Evidence assistant fallback | Working | Backend/frontend tests; live model separate |
| Live Ollama inference | Unverified | Disabled in disposable environment; provider transport mocked in tests |
| Review decision integrity | Broken | Missing payment accepted and audit failure leaves write AUD-001/002 |
| Review history | Incomplete | Active-run scope blocks historical access AUD-010 |
| Audit log display | Working | Backend audit tests and populated admin route; production grants not exercised |
| Dark theme and mobile navigation | Working | All-width rendering plus frontend drawer tests |
| Keyboard and accessible chart operation | Incomplete | Shared scroll region and alternative-data findings AUD-012/013/014 |
| Readiness and liveness | Working | Backend test checks; production topology not verified |
| Committed E2E workflow | Broken | Admin flow fails locator resolution AUD-004 |
| Production Docker and TLS | Unverified | Engine unavailable AUD-006 |
| Hosted production deployment | Unverified | Out of scope; no requests against deployed service |
| Backup restoration | Unverified | No disposable restore rehearsal executed |
| Frontend production build | Working | Vite build passed |
| Dependency advisory gates | Incomplete | Runtime checks pass; development advisory uncovered AUD-017 |
| Exports and record downloads | Incomplete | No general browser export workflow found; offline classifier tooling has CSV outputs |

21 working, 8 incomplete, 4 broken, 4 unverified (37 workflows).
