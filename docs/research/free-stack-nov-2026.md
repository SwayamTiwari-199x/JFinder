# Free-tier stack for JFinder — research, November 2026

Scope: a solo second-year student in India, hosting a FastAPI + Jinja app with Google
sign-in, resume PDF upload, BYOK LLM keys, and one daily ATS ingestion job. Everything
below is checked against vendor pages in November 2026. Where a vendor no longer
publishes a number, the cell says **unconfirmed** instead of a guess.

---

## 1. Free LLM APIs

| Provider | Free models available today | Free tier OK for a hosted app with real users? | Free prompts used for training? | JSON / structured output | Cheapest paid, $/1M input |
|---|---|---|---|---|---|
| **Google Gemini** | `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite` ([pricing](https://ai.google.dev/gemini-api/docs/pricing)) | Yes, no contractual bar — but see training column | **Yes.** Free tier states "Content used to improve our products"; paid tier does not | Yes, `responseSchema` / JSON mode ([docs](https://ai.google.dev/gemini-api/docs/structured-output)) | **$0.30** (`gemini-3.5-flash-lite`); `gemini-3.8-flash` $0.75 until 2026-12-31, then $1.50 |
| **Groq** | `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-safeguard-20b` ([limits](https://console.groq.com/docs/rate-limits)) | Yes — free plan is rate-limited, not licence-restricted; no uptime SLA | **Unconfirmed** (free-tier data-use terms not stated on the limits page) | Yes, strict `json_schema` ([docs](https://console.groq.com/docs/structured-outputs)) | **$0.075** (`gpt-oss-20b`); `gpt-oss-120b` $0.15 ([pricing](https://groq.com/pricing)) |
| **Cerebras** | **None.** No recurring free tier — $5 one-time trial credits, expiring 30 days after a verified payment method ([pricing](https://www.cerebras.ai/pricing)) | No — trial only | Unconfirmed | Yes | **Unconfirmed** (paid `gpt-oss-120b` listed only as 500K TPM / 1K RPM) |
| **OpenRouter** | 11 `:free` models: `inclusionai/ling-3.2-flash`, `baidu/ernie-5.5-flash-preview`, `liquid/lfm-3-1.7b`, `particle-ai/particle-1`, `recursive/flint-v1.0`, `nvidia/nemotron-3.5-super-vl`, `nvidia/nemotron-3.5-lightning`, `nvidia/nemotron-3-ultra-550b-a55b`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`, `google/gemma-4-26b-a4b-it`, `google/gemma-4-31b-it` ([model list API](https://openrouter.ai/api/v1/models)) | Yes, but 20 RPM / 50 RPD until you have bought 10 credits lifetime ([limits](https://openrouter.ai/docs/api-reference/limits)) | Unconfirmed (per-model) | Most — not `recursive/flint-v1.0`, `nvidia/nemotron-3.5-lightning`, `nemotron-3-nano-omni`, or the two Gemma models | No markup — you pay the upstream provider's price; **unconfirmed** as a single figure |
| **Mistral** | **None for API use.** Free plan is chat/Vibe only; creating API keys requires billing activation ([pricing](https://mistral.ai/pricing)) | No | Paid plans: "Opt-out available" | Yes ([docs](https://docs.mistral.ai/inference/conversations/structured-output)) | **$0.10** (`Ministral 3 3B`); `Mistral Small 4` $0.15 / $0.60 out ([pricing](https://docs.mistral.ai/inference/pricing)) |
| **GitHub Models** | **Retired 30 July 2026** — playground, catalog, inference API and BYOK all removed ([docs](https://docs.github.com/en/github-models)) | No | — | — | — |

Groq's free-plan ceilings per model: `gpt-oss-120b`, `gpt-oss-20b` and `qwen3.8-27b` are
**30 RPM / 1,000 RPD / 8K TPM / 200K TPD**; `gpt-oss-safeguard-20b` is 3 RPM / 1,000 RPD;
`whisper-large-v3` is 20 RPM / 2,000 RPD.

Gemini's per-model free RPM/RPD/TPD tables are no longer published — they are visible only
inside AI Studio ([aistudio.google.com/rate-limit](https://aistudio.google.com/rate-limit)).
Limits are per project, reset at midnight Pacific. **Exact free RPM/RPD: unconfirmed.**

**For JFinder:** Gemini and Groq are the only two free tiers that are both real and usable
in production. Gemini is the wrong default for resume text because the free tier trains on
it; Groq is the better default (no training statement found, but also no free-tier
guarantee). Cerebras and Mistral are not free options in 2026. GitHub Models is gone.

---

## 2. Free Python hosting

| Platform | Free compute | Sleeps / expires? | Card required? | Persistent disk | Catch |
|---|---|---|---|---|---|
| **Render** ([docs](https://render.com/docs/free)) | 0.1 CPU, 512 MB, 750 instance-hours/month per workspace | Spins down after 15 min idle, ~1 min to wake; **free Postgres deleted 30 days after creation** | No | No (ephemeral) | No shell, no one-off jobs, cannot receive private-network traffic. Docs: "Do not use them for production applications" |
| **Koyeb** ([pricing](https://www.koyeb.com/pricing)) | 1 web service, 512 MB / 0.1 vCPU / 2 GB SSD | Free Postgres capped at 5 h active time, 1 GB | Yes — $29 pre-auth hold, released immediately | No | Frankfurt or Washington DC only. Koyeb is joining Mistral AI |
| **Fly.io** ([pricing](https://fly.io/docs/about/pricing/)) | $1 credit with no card; $5/month credit once a card is added; up to 3 Machines | No — Machines stay up and bill against the credit | Card for the $5 credit | Yes, volumes | `shared-cpu-1x` 256 MB = $2.19/30 days, 512 MB = $3.69 — the credit covers one small always-on machine. Managed Postgres $4/month. Egress to India $0.12/GB |
| **Railway** ([pricing](https://railway.com/pricing)) | $1/month usage credit, 1 project / 3 services, max 1 vCPU / 0.5 GB per service, 0.5 GB volume | Services sleep after 5–10 min without outbound traffic | No | Yes, 0.5 GB | 0 custom domains. "Managed databases start on Hobby" — whether Postgres works on Free is **unconfirmed** |
| **HF Spaces, Docker** ([pricing](https://huggingface.co/pricing)) | **Docker and Gradio Spaces now require a paid plan** (PRO / Team). Only Static Spaces are free | Free-hardware Spaces sleep when unused | No | No | CPU Basic 2 vCPU / 16 GB is $0/hour but gated behind the paid plan |
| **Cloud Run** ([pricing](https://cloud.google.com/run/pricing)) | Per billing account per month: 180,000 vCPU-s, 360,000 GiB-s, 2M requests (request-based); 240,000 vCPU-s / 450,000 GiB-s (instance-based); 1 GiB North America egress | Scales to zero by default; cold start queues a request for up to **3.5× average startup time or 10 s, whichever is greater** ([tips](https://cloud.google.com/run/docs/tips/general)) | Yes | No (in-memory FS) | Billing account required even inside the free allowance |
| **Oracle Always Free** ([docs](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)) | 2× `VM.Standard.E2.1.Micro` (1 GB each) **plus** 1,500 OCPU-h + 9,000 GB-h/month of `A1.Flex` = 2 OCPU / 12 GB always-on; 200 GB block, 10 TB/month egress | No expiry | Yes (card for identity check) | Yes, 200 GB | **Idle reclamation**: Oracle may reclaim an instance if, over 7 days, 95th-percentile CPU < 20%, network < 20%, and (A1 only) memory < 20% |

**For JFinder:** Render's free web service is the fastest path but its free database
self-destructs at 30 days and the service sleeps. Cloud Run has the most generous
compute allowance and no sleep penalty beyond a cold start. Oracle A1 gives you a real
always-on VM with a disk — and a real risk of silent reclamation if traffic is tiny.

---

## 3. Free Postgres

| Service | Free storage | Compute / connection limits | Pauses or sleeps? | Card? |
|---|---|---|---|---|
| **Neon** ([pricing](https://neon.tech/pricing)) | 1 GB per project, 20 GB per account, 100 projects | 100 CU-hours per project, autoscaling to 2 CU, 5 GB egress per project | **Scales to zero after 5 min — cannot be disabled.** Resumes in "a few hundred milliseconds". Limits suspend compute; data is not deleted | No |
| **Supabase** ([pricing](https://supabase.com/pricing)) | 500 MB database, 1 GB file storage, 5 GB egress | Shared CPU, 500 MB RAM, unlimited API requests, 50,000 MAU, 2 active projects | **Paused after 1 week of inactivity** | No |
| **Aiven** ([pricing](https://aiven.io/pricing)) | 1 GB total | 1 dedicated VM, 1 CPU, 1 GB RAM, **no connection pooling** | No time limit, but Aiven may shut down services unused for extended periods | No |
| **Railway** ([pricing](https://railway.com/pricing)) | Shares the $1/month credit | 0.5 GB volume | Sleeps with the service | No |
| **Turso** ([pricing](https://turso.tech/pricing)) | 5 GB, 100 databases | 500M rows read/month, 10M rows written/month, 3 GB syncs, 1-day point-in-time restore | No | No |

Turso is SQLite, not Postgres — it only fits if you drop `psycopg`/SQLAlchemy-Postgres.

**For JFinder:** Neon is the only free Postgres that is permanent, card-free, and does not
pause on a timer. The 5-minute scale-to-zero adds a few hundred ms to the first query after
idle, which is invisible next to an LLM call. Aiven's missing connection pooling is a real
problem for FastAPI on a small instance.

---

## 4. Scheduling the daily ATS ingestion

| Mechanism | Minimum interval | Reliability | Cost | Catch |
|---|---|---|---|---|
| **GitHub Actions `schedule`** ([syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onschedule)) | **5 minutes** | Runs on the latest commit of the default branch; runs can be delayed under load | Free minutes for public repos | Scheduled workflows in a **public** repo are **disabled after 60 days of no repository activity** ([docs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)); disabled by default on forks |
| **cron-job.org** ([site](https://cron-job.org/en/)) | 1 minute (up to 60 runs/hour) | Execution history, failure notifications, webhook/Slack/Telegram alerts | Free, donation-funded, 15+ years running | Third party holds a URL and optional auth header; you must expose an HTTP endpoint |
| **Cloud Scheduler → Cloud Run** ([pricing](https://cloud.google.com/scheduler/pricing)) | 1 minute | Google-managed, retries, OIDC auth | **3 jobs/month free per billing account**, then $0.10/job/31 days | Only worth it if the app already lives on Cloud Run |

**For JFinder:** GitHub Actions is the zero-cost choice, but a daily-only cron plus no other
repo activity will hit the 60-day disable in a public repo. Either keep the repo private, or
add a weekly no-op commit, or use cron-job.org to ping a `/internal/ingest` endpoint guarded
by a shared secret. cron-job.org needs no card and gives you failure emails, which Actions
does not do for free.

---

## 5. India DPDP Act 2023 + DPDP Rules 2025

Status as of November 2026: the Act is in force only in part. The commencement
notification ([G.S.R. 843(E)](https://egazette.gov.in/WriteReadData/2025/267647.pdf)) brought
in the Data Protection Board and machinery provisions on **13 November 2025**; the remaining
substantive provisions commence **13 May 2027**. The Rules were notified on
**13–14 November 2025** ([SCC](https://www.scconline.com/blog/post/2025/11/14/meity-notified-digital-personal-data-protection-rules-2025/),
[PIB](https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2190014)) with their own staged dates:
Rules 1, 2, 17–21 from 13-11-2025; Rule 4 (consent managers) from 13-11-2026; **Rules 3, 5–16,
22–23 from 13-5-2027**.

| Obligation | What it requires | When it bites |
|---|---|---|
| **Consent + notice** | Notice before or with the consent request: itemised description of data, the purpose, how to withdraw consent, how to exercise rights and complain. Consent must be free, specific, informed, unconditional and unambiguous, by clear affirmative action; withdrawal must be as easy as giving it | Rules 3 → 13-5-2027 |
| **Purpose limitation** | Process only for the purpose stated in the notice; no reuse for a new purpose without fresh consent | Act, on commencement 13-5-2027 |
| **Erasure** | Erase on withdrawal or when the purpose is served, unless law requires retention. Rules add: **48 hours' advance notice before erasure**, and a minimum **1 year** retention of personal data and logs | Act + Rules 8 / Seventh Schedule → 13-5-2027 |
| **Breach notification** | Notify the Board and **each affected Data Principal**: initial description, then a detailed report **within 72 hours** | Rules 7 → 13-5-2027 |
| **Security safeguards** | Encryption, masking or tokenisation; access control; logging and monitoring; backups; retain logs 1 year; contractual safeguards from processors | Rules 6 → 13-5-2027 |
| **Grievance / DPO contact** | Publish a Data Protection Officer or other responsible person's contact on the site; respond to rights requests within 90 days | Rules 9 → 13-5-2027 |
| **Hobby / student exemption** | **There isn't one.** The Act excludes processing by an individual "for any personal or domestic purpose" ([s. 3(2)(a)](https://prsindia.org/files/bills_acts/bills_parliament/2023/Digital_Personal_Data_Protection_Act,_2023.pdf)). A hosted app that ingests other students' resumes is not personal or domestic use. Government may exempt classes of fiduciaries including startups from some obligations by notification — **none issued as of Nov 2026, unconfirmed** | — |
| **Penalties** | Up to ₹250 crore for failure to take security safeguards; up to ₹200 crore for children's-data obligations ([PRS](https://prsindia.org/billtrack/digital-personal-data-protection-bill-2023)) | After commencement |

**For JFinder:** nothing is enforceable against you until 13 May 2027, but the design is
cheap to get right now: a one-screen consent notice naming resume text and the LLM provider,
a real delete-my-account button that also deletes stored ciphertext, a 72-hour breach note in
your runbook, and no plaintext resume text in logs. Do not rely on a "student project"
exemption — there is none.

---

## 6. Secrets at rest (BYOK API keys)

| Option | What it is | Verdict |
|---|---|---|
| **`cryptography` Fernet** ([docs](https://cryptography.io/en/latest/fernet/)) | AES-128-CBC + HMAC-SHA256, URL-safe base64 token, 32-byte key, timestamp embedded, `MultiFernet` for rotation | Good default. Handles nonce and MAC for you. Not for very large files (whole message in memory). No AAD, so ciphertext is not bound to a user |
| **AESGCM from `cryptography`** | AES-256-GCM, you supply a 96-bit nonce and optional AAD | Best fit for a key vault: pass `user_id` as AAD so one user's ciphertext cannot be replayed as another's. You must never reuse a nonce |
| **libsodium `secretbox` via PyNaCl** ([docs](https://pynacl.readthedocs.io/en/latest/secret/)) | XSalsa20-Poly1305, fast, no timestamp | Fine, but you manage the nonce and there is no rotation helper — more rope than Fernet |
| **`itsdangerous`** ([docs](https://itsdangerous.palletsprojects.com/)) | Signing only, not encryption | Wrong tool — signed is not secret |

Pattern that works on every host in section 2: one 32-byte master key in the platform's
secret store (Fly secrets, Cloud Run env, Render env, or a `0600` file on the Oracle VM),
loaded once at startup; store `v1:<fernet-token>` per user so you can rotate to `v2` with
`MultiFernet([new, old])` and re-encrypt lazily on read.

Common mistakes, in the order they actually happen: key committed to the repo or baked into
the Docker image; the same key in dev and prod; no rotation plan; logging the decrypted key;
reusing one nonce across messages; deriving the key from a password with no KDF (use
Argon2id, [docs](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/#argon2));
and storing ciphertext with no user binding, so a row swap decrypts someone else's key.

**For JFinder:** Fernet + `MultiFernet` + env-var master key is the right amount of code.
If you want the extra property that a stolen DB row cannot be decrypted in another user's
context, use AESGCM with `user_id` as AAD instead.

---

## Recommendation for this exact project

1. **App host: Cloud Run** (free allowance is large, scale-to-zero costs you only a cold
   start, and it pairs with Cloud Scheduler). **Fallback: Oracle A1** if you want a real disk
   and no cold start — accept the idle-reclamation risk and keep the daily job as the
   heartbeat that keeps CPU above 20% for a few minutes.
2. **Postgres: Neon.** Permanent, card-free, 1 GB, scales to zero in 5 minutes. Do not use
   Render's free Postgres — it is deleted 30 days after creation.
3. **Scheduler: cron-job.org hitting a secret-guarded `/internal/ingest`**, with GitHub
   Actions as a backup trigger. Avoid relying on Actions alone in a public repo (60-day
   disable).
4. **BYOK default: Groq `gpt-oss-20b`** (free, structured output, $0.075/1M if you ever pay),
   with **Gemini `gemini-3.5-flash-lite`** as the paid/opt-in alternative — and tell users in
   the consent notice that Gemini's free tier trains on submitted content. Skip Cerebras,
   Mistral free, and GitHub Models entirely.
5. **Secrets: Fernet, master key in the platform secret store, `v1:` prefix, `MultiFernet`
   rotation.** One key per environment.

Cost at this scale: ₹0/month, with two caveats — Cloud Run needs a billing account, and
every free tier here is rate-limited rather than contracted.
