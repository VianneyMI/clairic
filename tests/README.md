# Tests

```sh
uv run pytest                 # unit tests and doctests, without network
uv run pytest -m live         # live tests against the Clairic API, needs credentials
uv run pyright                # strict type checks, including the typing checks below
```

CI runs `ruff format --check`, `ruff check`, `pyright` and `pytest` on Python 3.11 to 3.14, and
`pytest` again with the lowest direct dependencies (Pydantic 2.11 on Python 3.11).

## Layout

```
tests/
  conftest.py       the anyio backend for async tests
  recorded.py       access to the recorded responses and the vendored schemas
  helpers.py        helpers shared by test modules (settings definitions, a mock transport)
  fixtures/
    responses/      responses recorded from the live API
    schemas/        Cloudflare's published input and output schemas
  test_clairic/     unit tests, mirroring src/clairic/
  test_scripts/     tests of scripts/
  live/             live tests, deselected by default
  typing/           static typing checks, run by pyright
```

`test_clairic/` mirrors the package: each module has a test module of the same name with a `test_`
prefix, and each package folder has a test folder. `clairic/answers/lists.py` is tested in
`test_clairic/test_answers/test_lists.py`, and `clairic/__init__.py` in `test_clairic/test_init.py`.
When a change adds or splits a module, add or split its test module in the same commit.

Test modules in different folders share names, such as `test_lists.py` for answers and settings, so
pytest imports them with `--import-mode=importlib`. `tests/` is on pytest's `pythonpath` and in
pyright's `extraPaths`, so any test can `import recorded` or `import helpers`.

## Recorded responses

Each file in `fixtures/responses/` is one call to the live API:

```json
{"status": 200, "headers": {...}, "request": {...}, "response": {...}}
```

- `request` is the body that was sent, and `response` the body that came back, as JSON or as text
  when Cloudflare did not answer JSON.
- Only the `Content-Type`, `cf-ai-req-id` and `CF-RAY` headers are kept, and the account id and
  token are replaced by `<ACCOUNT_ID>` and `<TOKEN>`.
- Files named `err_*` hold requests the API rejected. A test that refuses a value before any request
  names the recording that shows the API refusing it, such as `err_decimals_7`.

The recordings are the reference for behaviour:

- Compile tests compare `compile_fields(Model)` with the recorded `request["fields"]`, so a change
  to how models are declared must still produce the recorded requests.
- Parsing tests read the recorded `response["result"]["answers"]` back into models.
- Client tests replay recordings through `helpers.Recorder`, a mock transport that also keeps the
  requests the client sent.

`recorded.py` reads them: `load(name)` returns the whole recording, `answers(name)` the answers of a
successful one and `state(name)` the text that was sent. Do not edit a recording by hand. Record a
new one instead, and name the test after what it shows.

## Schemas

`fixtures/schemas/` holds copies of Cloudflare's published input and output schemas. Settings tests
check that every key the SDK can send exists in the input schema, so a removed key fails a test.
The `Clairic schema drift` workflow compares the copies with the published schemas every Monday and
opens a pull request when they differ (see the project README).

## Live tests

`live/` calls the real Clairic API with every field type, estimates, a forecast, the async client
and an invalid token. Image-only tests read the receipt from its recording and the table from
`examples/cecrl-sample.png`. The tests are marked `live` and deselected by default. They read
`CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` from the environment, or from a `.env` file found
by python-dotenv in the current folder or a parent, and are skipped without them.

The live tests take under half a minute, and Cloudflare bills their input tokens. Run them when a
change could alter requests or responses, and before every release.

## Typing checks

`typing/` holds files that pyright checks with the rest of the code base and that are never run:

- `assert_type(expression, T)` fails pyright unless the type is exactly `T`. It pins the types users
  see in their editor, such as `type[UsdAmount]` for `answer.settings`.
- Each file sets `reportUnnecessaryTypeIgnoreComment`, which turns every `# pyright: ignore[rule]`
  into an assertion that the line is an error of that rule, such as a settings class of another field
  type. If the line stops being an error, pyright fails.
- pytest imports these files when it collects doctests. Mistakes that also fail at runtime, such as
  `EstimateAnswer[int]` without settings, sit under `if TYPE_CHECKING:`, which pyright checks and
  Python skips.

pyright cannot see some guarantees, such as settings classes refusing changes. Those have runtime
tests in `test_clairic/`.

## Doctests

pytest also collects the `Usage:` examples in the docstrings of `src/clairic`
(`--doctest-modules`), with `ELLIPSIS` enabled so that long messages can end with `...`. Settings
classes that fail when they are defined appear there with their traceback. In tests, define such
classes with `helpers.define_settings` inside `pytest.raises`, never at module level.
