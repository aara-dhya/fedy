# Task-to-Resource Learning Map

Maps all tasks (`T001`–`T051`) in [tasks.md](./tasks.md) to the most relevant learning resources, following strict priority:

**Priority:** `1. Video Lectures` → `2. Guides` → `3. Documentation` → `4. Books`  
*(When no high-signal video lecture teaches a specific implementation detail, the mapping moves down to the next relevant tier.)*

---

## Phase 1: Setup (`T001`–`T004`)

| Tasks | Topic | Tier | Resource |
| :--- | :--- | :--- | :--- |
| **T001** | `src/` project layout | **Video** | [ArjanCodes (YouTube)](https://www.youtube.com/watch?v=Af6Zr0tNNdE) — *Python Project Structure & Best Practices*, [Python Packaging Guide: `src` vs `flat` Layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/), [Real Python: Python Project Structure](https://realpython.com/python-application-layouts/) |
| **T002** | `pyproject.toml`, `ruff`, `mypy --strict`, `pytest` | **Guide** | [Python Packaging Guide: `pyproject.toml`](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/), [Ruff Docs](https://docs.astral.sh/ruff/), [mypy Strict Mode](https://mypy.readthedocs.io/en/stable/command_line.html#cmdoption-mypy-strict) |
| **T003** | `.gitignore` & secret hygiene | **Guide** | [GitHub: Ignoring files](https://docs.github.com/en/get-started/getting-started-with-git/ignoring-files) & [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) |
| **T004** | Offline deterministic fixtures | **Video** | [Corey Schafer (YouTube)](https://www.youtube.com/@coreyms) — *Python Unit Testing / pytest Fixtures* & [pytest Fixtures Docs](https://docs.pytest.org/en/stable/how-to/fixtures.html) |

---

## Phase 2: Foundational (`T005`–`T012`)

| Tasks | Topic | Tier | Resource |
| :--- | :--- | :--- | :--- |
| **T005, T008** | Pydantic v2 settings (`config.py`) & domain models (`domain.py`) | **Video** | [ArjanCodes (YouTube)](https://www.youtube.com/@ArjanCodes) — *Why Python Needs Pydantic for Real Applications*, [Pydantic Settings Docs](https://docs.pydantic.dev/latest/concepts/pydantic_settings/), [Pydantic Models Docs](https://docs.pydantic.dev/latest/concepts/models/) |
| **T006** | SQLite WAL, `PRAGMA query_only=ON` & DDL | **Docs** | [SQLite Write-Ahead Logging (WAL)](https://www.sqlite.org/wal.html) & [SQLite PRAGMA Statements](https://www.sqlite.org/pragma.html) |
| **T007** | `.json.gz` archive & SHA-256 verification | **Docs** | Python Stdlib: [`gzip`](https://docs.python.org/3/library/gzip.html) & [`hashlib`](https://docs.python.org/3/library/hashlib.html) |
| **T009** | Frozen `/v1/` Pydantic schemas matching OpenAPI | **Guide** | [FastAPI: Response Model](https://fastapi.tiangolo.com/tutorial/response-model/) & [Pydantic Frozen Models](https://docs.pydantic.dev/latest/api/config/#pydantic.config.ConfigDict.frozen) |
| **T010** | SQLite repository with point-in-time queries | **Book** | [*Architecture Patterns with Python*](https://www.cosmicpython.com/book/chapter_02_repository.html) (Ch. 2: Repository Pattern) + [SQLite Indexing](https://www.sqlite.org/queryplanner.html) |
| **T011** | Read-only FastAPI app factory (`GET`/`HEAD`) | **Video** | [freeCodeCamp (YouTube)](https://www.youtube.com/@freecodecamp) — *FastAPI Course for Beginners* & [FastAPI Tutorial](https://fastapi.tiangolo.com/tutorial/) |
| **T012** | CLI entrypoint with subcommands | **Video** | [mCoding (YouTube)](https://www.youtube.com/@mCoding) / [ArjanCodes](https://www.youtube.com/@ArjanCodes) — *Python CLIs* & [`argparse` Docs](https://docs.python.org/3/library/argparse.html) |

---

## Phase 3: User Story 1 — Upcoming Meeting Probabilities (`T013`–`T024`)

| Tasks | Topic | Tier | Resource |
| :--- | :--- | :--- | :--- |
| **T013** | Rate-bracket normalization unit tests | **Video** | [Corey Schafer (YouTube)](https://www.youtube.com/@coreyms) — *Python Unit Testing*, [pytest Parametrize Docs](https://docs.pytest.org/en/stable/how-to/parametrize.html), [Real Python: Testing with pytest](https://realpython.com/pytest-python-testing/) |
| **T014** | Future-leak / point-in-time unit tests | **Guide** | [Real Python: Python Testing](https://realpython.com/pytest-python-testing/) (applied to `published_at <= cutoff` assertions), [scikit-learn Common Pitfalls: Data Leakage](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage), [pytest Parametrize Docs](https://docs.pytest.org/en/stable/how-to/parametrize.html) |
| **T015** | `/v1/` API contract tests (`TestClient`, `405`) | **Guide** | [FastAPI Testing Guide](https://fastapi.tiangolo.com/tutorial/testing/), [Starlette `TestClient` Docs](https://www.starlette.io/testclient/), [FastAPI Handling Errors](https://fastapi.tiangolo.com/tutorial/handling-errors/) |
| **T016, T018** | Mocked HTTP (`MockTransport`) & market adapters | **Docs** | [HTTPX Advanced Transports (`MockTransport` / `BaseTransport`)](https://www.python-httpx.org/advanced/transports/), [Python `typing.Protocol` Docs](https://docs.python.org/3/library/typing.html#typing.Protocol), [Polymarket Developer Docs](https://docs.polymarket.com/) |
| **T017** | FOMC calendar & target-range state | **Docs** | [Federal Reserve: FOMC Calendars](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) & Python [`zoneinfo`](https://docs.python.org/3/library/zoneinfo.html) |
| **T019** | Macro vintage (`published_at`) adapters | **Guide** | [ALFRED (Archival FRED) Vintage Data Guide](https://alfred.stlouisfed.org/), [U.S. Treasury Daily Par Yield Curve Rates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.html), [Python `csv` Module Docs](https://docs.python.org/3/library/csv.html) |
| **T020** | PiT feature builder & fold-local median imputation | **Video** | [StatQuest (YouTube)](https://www.youtube.com/@statquest) — *Cross-Validation* & [scikit-learn `SimpleImputer`](https://scikit-learn.org/stable/modules/impute.html) |
| **T021** | Fixed-seed NumPy bootstrap 95% CIs | **Video** | [StatQuest (YouTube)](https://www.youtube.com/@statquest) — *Bootstrapping Main Ideas* & [NumPy `default_rng`](https://numpy.org/doc/stable/reference/random/generator.html) |
| **T022** | L2 multinomial logistic model & logit blending | **Video** | [StatQuest (YouTube)](https://www.youtube.com/@statquest) — *Logistic Regression & Regularization* & [scikit-learn `LogisticRegression`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html) |
| **T023** | `/v1/` event & probability endpoints | **Video** | [freeCodeCamp (YouTube)](https://www.youtube.com/@freecodecamp) — *FastAPI Routing & Query Params*, [FastAPI Path Parameters](https://fastapi.tiangolo.com/tutorial/path-params/), [FastAPI Query Parameters](https://fastapi.tiangolo.com/tutorial/query-params/) |
| **T024** | Wiring `ingest` & `estimate` CLI commands | **Guide** | [Real Python: Building Python CLIs](https://realpython.com/command-line-interfaces-python-argparse/), [Python `argparse` Sub-commands](https://docs.python.org/3/library/argparse.html#sub-commands), [Command Line Interface Guidelines](https://clig.dev/) |

---

## Phase 4: User Story 2 — Historical Calibration (`T025`–`T034`)

| Tasks | Topic | Tier | Resource |
| :--- | :--- | :--- | :--- |
| **T025, T029** | Brier score, clipped log score & Wilson 95% CIs | **Video** | [StatQuest (YouTube)](https://www.youtube.com/@statquest) — *ROC & Calibration* + [scikit-learn Calibration](https://scikit-learn.org/stable/modules/calibration.html) & [statsmodels `proportion_confint`](https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.proportion_confint.html) |
| **T026** | Determinism & fixed-seed tests | **Guide** | [NumPy Random Reproducibility](https://numpy.org/doc/stable/reference/random/index.html) & [scikit-learn Controlling Randomness](https://scikit-learn.org/stable/common_pitfalls.html#controlling-randomness) |
| **T027** | Offline full-rebuild & `<60s` runtime test | **Docs** | Python [`time.perf_counter`](https://docs.python.org/3/library/time.html#time.perf_counter) & [pytest Docs](https://docs.pytest.org/en/stable/) |
| **T028** | Pydantic v2 calibration models | **Video** | [ArjanCodes (YouTube)](https://www.youtube.com/@ArjanCodes) — *Pydantic V2 Data Modeling*, [Pydantic Models Docs](https://docs.pydantic.dev/latest/concepts/models/), [Pydantic Validators Docs](https://docs.pydantic.dev/latest/concepts/validators/) |
| **T030** | Paired bootstrap 95% CIs (`model - market`) | **Book** | [StatQuest (YouTube)](https://www.youtube.com/@statquest) — *Bootstrapping Main Ideas*, [SciPy `scipy.stats.bootstrap` Docs](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html), [*All of Statistics*](https://link.springer.com/book/10.1007/978-0-387-21736-9) (Wasserman, Ch. 8: The Bootstrap) |
| **T031** | Expanding-window walk-forward & `n < 30` notice | **Video** | [StatQuest (YouTube)](https://www.youtube.com/@statquest) / [Rob Hyndman](https://otexts.com/fpp3/tscv.html) — *Time-Series Cross-Validation*, [scikit-learn `TimeSeriesSplit`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) |
| **T032** | Calibration SQLite persistence & queries | **Docs** | [SQLite `INSERT` / `ON CONFLICT`](https://www.sqlite.org/lang_UPSERT.html), [SQLite `CREATE INDEX` Docs](https://www.sqlite.org/lang_createindex.html), [Python `sqlite3` Docs](https://docs.python.org/3/library/sqlite3.html) |
| **T033** | `GET /v1/calibration` route & contract test | **Guide** | [FastAPI User Guide](https://fastapi.tiangolo.com/tutorial/), [FastAPI Response Model](https://fastapi.tiangolo.com/tutorial/response-model/), [FastAPI Testing Guide](https://fastapi.tiangolo.com/tutorial/testing/) |
| **T034** | Wiring `rebuild` CLI subcommand | **Guide** | [Real Python: Building Python CLIs](https://realpython.com/command-line-interfaces-python-argparse/), [Python `argparse` Sub-commands](https://docs.python.org/3/library/argparse.html#sub-commands), [Python `logging` HOWTO](https://docs.python.org/3/howto/logging.html) |

---

## Phase 5: User Story 3 — Sharp-Move Market Alerts (`T035`–`T042`)

| Tasks | Topic | Tier | Resource |
| :--- | :--- | :--- | :--- |
| **T035, T039** | `HMAC-SHA256` webhook signing & bounded-retry `httpx` | **Video** | [Computerphile (YouTube)](https://www.youtube.com/@Computerphile) — *HMAC & Signatures* + [GitHub Webhook Verification Guide](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) & Python [`hmac`](https://docs.python.org/3/library/hmac.html) |
| **T036** | Cooldown dedupe, 5xx retry & secret-hygiene tests | **Guide** | [HTTPX Transports](https://www.python-httpx.org/advanced/transports/) & [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) |
| **T037** | `SharpMoveAlert` & `WebhookAlertPayload` models | **Video** | [ArjanCodes (YouTube)](https://www.youtube.com/@ArjanCodes) — *Pydantic V2 Validation*, [Pydantic Serialization Docs](https://docs.pydantic.dev/latest/concepts/serialization/), [webhook-alert-v1.md](./contracts/webhook-alert-v1.md) |
| **T038** | Sharp-move rule evaluator & cooldown dedupe | **Docs** | Python [`datetime.timedelta`](https://docs.python.org/3/library/datetime.html#timedelta-objects) & [webhook-alert-v1.md](./contracts/webhook-alert-v1.md) |
| **T040** | `alert_events` SQLite persistence & sanitized reads | **Docs** | [SQLite Date/Time & Queries](https://www.sqlite.org/lang_datefunc.html), [Python `sqlite3` Parameterized Queries](https://docs.python.org/3/library/sqlite3.html#how-to-use-placeholders-to-bind-values-in-sql-queries), [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) |
| **T041** | `GET /v1/alerts` route & contract test | **Guide** | [FastAPI Query Parameters](https://fastapi.tiangolo.com/tutorial/query-params/), [FastAPI Query Validation](https://fastapi.tiangolo.com/tutorial/query-params-str-validations/), [FastAPI Testing Guide](https://fastapi.tiangolo.com/tutorial/testing/) |
| **T042** | Wiring `evaluate-alerts` CLI & post-ingest hook | **Guide** | [Real Python: Building Python CLIs](https://realpython.com/command-line-interfaces-python-argparse/), [Python `argparse` Sub-commands](https://docs.python.org/3/library/argparse.html#sub-commands), [Command Line Interface Guidelines](https://clig.dev/) |

---

## Phase 6: User Story 4 — Static Dashboard (`T043`–`T048`)

| Tasks | Topic | Tier | Resource |
| :--- | :--- | :--- | :--- |
| **T043** | Static HTML & zero-CDN build tests | **Docs** | Python [`html.parser`](https://docs.python.org/3/library/html.parser.html) & [pytest `tmp_path`](https://docs.pytest.org/en/stable/how-to/tmp_path.html) |
| **T044** | Vendoring Chart.js UMD & CSS styling | **Docs** | [Chart.js Installation](https://www.chartjs.org/docs/latest/getting-started/installation.html) & [MDN CSS Layout](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/CSS_layout) |
| **T045** | Chart.js bar charts (95% CIs) & calibration plots | **Video** | [Traversy Media (YouTube)](https://www.youtube.com/@TraversyMedia) — *Chart.js Crash Course* & [Chart.js Docs](https://www.chartjs.org/docs/latest/) |
| **T046, T047** | Jinja2 static template & HTML/JSON builder | **Video** | [Corey Schafer (YouTube)](https://www.youtube.com/@coreyms) — *Jinja2 Templating* & [Real Python: Jinja Templating](https://realpython.com/primer-on-jinja-templating/) |
| **T048** | Wiring `build-dashboard` CLI & FastAPI static `/` | **Docs** | [FastAPI Static Files](https://fastapi.tiangolo.com/tutorial/static-files/), [Starlette `StaticFiles` Docs](https://www.starlette.io/staticfiles/), [Python `shutil` File Operations](https://docs.python.org/3/library/shutil.html) |

---

## Phase 7: Polish & Cross-Cutting (`T049`–`T051`)

| Tasks | Topic | Tier | Resource |
| :--- | :--- | :--- | :--- |
| **T049** | Clarifying [webhook-alert-v1.md](./contracts/webhook-alert-v1.md) & `README.md` | **Guide** | [Make a README](https://www.makeareadme.com/), [webhook-alert-v1.md](./contracts/webhook-alert-v1.md), [Google Technical Writing Courses](https://developers.google.com/tech-writing) |
| **T050** | `ruff check`, `ruff format --check`, `mypy --strict` | **Docs** | [Ruff Docs](https://docs.astral.sh/ruff/) & [mypy Docs](https://mypy.readthedocs.io/en/stable/) |
| **T051** | Full offline `pytest` & [quickstart.md](quickstart.md) validation | **Guide** | [pytest Usage](https://docs.pytest.org/en/stable/how-to/usage.html) & [Gitleaks (Secret Scanning)](https://github.com/gitleaks/gitleaks) |
