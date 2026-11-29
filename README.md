# JFinder

A local internship finder for students in India. It reads public job-board feeds,
works out whether you are actually eligible for each posting, and shows you the
reason — including the reason it might reject you.

No account. No server of ours. No scraping of LinkedIn, Indeed, Internshala,
Naukri or Cutshort. Your resume, profile and API key stay on your machine.

## What it does

1. You fill in a profile (or upload a PDF resume and let it pre-fill the form).
2. It fetches internship and fresher postings from public Workday, Greenhouse and
   Lever boards, keeps only India and remote roles, and removes duplicates.
3. It extracts each posting's requirements: degree family, graduation batch,
   experience, stipend, skills.
4. It compares every posting to your profile and sorts them into **Eligible**,
   **Worth a shot** and **Out of reach** — and never hides the reason.

Three verdicts, deliberately separate:

| Verdict | Meaning |
|---|---|
| **Eligible** | Every stated requirement matches your profile. |
| **Worth a shot** | One requirement doesn't fit (degree, batch, experience), or the posting never said. The flag tells you which. |
| **Out of reach** | Wrong city and not remote. Kept visible so nothing is silently filtered. |

A posting whose requirements could not be read is never called eligible. It says
so, and you decide.

## Run it

Requires Python 3.11+.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m jfinder
```

Your browser opens at `http://127.0.0.1:<random port>`. Everything lives next to
the app: `jfinder.db`, `config.toml`, `companies.toml`.

There is also a Windows build:

```bash
pip install pyinstaller
pyinstaller --noconfirm jfinder.spec
```

then run `dist\JFinder\JFinder.exe`. It is unsigned, so SmartScreen will warn once —
"More info" → "Run anyway". That warning is about the missing code-signing
certificate, not about what the app does.

## Keys are optional

The app works with **zero keys**. Without a language model it reads requirements
with regex rules, which handles most postings; the rest show as "we couldn't read
the requirements".

If you want the fallback, both options below have a free tier and need no card:

- **Groq** — <https://console.groq.com> — default, `openai/gpt-oss-20b`. Groq says
  inference inputs are not retained by default; JFinder makes no stronger
  training claim.
- **Google Gemini** — <https://aistudio.google.com> — selectable. Google says its
  free tier uses submitted content to improve its products, which matters because
  the input can be your resume. Pick Groq if that bothers you.

Paste the key into **Settings**. It is written to `config.toml` beside the app and
sent only to the provider you chose. If you would rather keep it out of a file,
the same values can come from the environment — see `.env.example`.

## Adding companies

`companies.toml` lists the job boards to poll. It is seeded from
`companies.seed.toml` on first run; edit your copy freely. The shipped seed holds
15 Greenhouse boards, each verified live to have India internships —
see `companies.seed.notes.md` for how they were found and what was left out.
Three shapes:

```toml
[[workday]]
tenant = "acme"
wd     = "wd3"
site   = "Careers"
name   = "Acme"          # optional display name

[[greenhouse]]
token = "acme"
name  = "Acme"

[[lever]]
company = "acme"
name    = "Acme"
```

A board that 404s is logged in `runs` and skipped; it never aborts the refresh.

## Known limits

- **Workday** descriptions are fetched per posting, capped at 15 per company per
  refresh, because the list endpoint does not include them.
- **Adzuna** is optional and off until you add a free app ID and key in Settings.
  It adds employers that don't run a public ATS board; when the same posting also
  appears on an employer board, the employer's apply link wins.
- Requirements that are not stated in the posting stay unknown. That is a feature.
- India-only, remote included. There is no visa or work-authorisation logic.
- v1 does not auto-apply, write cover letters, send alerts, rewrite your resume,
  or sync between machines.

## Tests

```bash
python -m pytest
```

Tests never touch the network: adapters run against `httpx.MockTransport`, and the
LLM client is mocked the same way.

### If you are contributing

The same three gates run locally and in CI:

```powershell
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest --cov=jfinder --cov-fail-under=85
```

Every push and pull request to `main` runs these plus a PyInstaller build. A `v*`
tag publishes the EXE as a release. `PROTOCOL.md` defines the review → test →
gate → record loop that each stage follows; a red gate blocks the next stage.

## Project documents

If you are changing this code rather than using it:

| File | Answers |
|---|---|
| `RULE.md` | what must never be broken, and the harm if it is |
| `PROTOCOL.md` | how a stage is reviewed, tested, gated and recorded |
| `REFERENCE.md` | endpoints, commands, config keys, file map |
| `KNOWLEDGE.md` | what is verified, and what is still unknown |
| `ISSUES.md` | open defects and their status |
| `STAGES.md` | what is finished and what is next |
| `companies.seed.notes.md` | how the starter company list was built |

## Privacy, plainly

Outbound requests go to the job boards in `companies.toml` and, only if you set a
key, to your model provider. Nothing else. Delete `jfinder.db` and the app forgets
your profile; delete `config.toml` and it forgets your key.
