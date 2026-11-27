# JFinder

Internship finder for students. Local-first, BYOK (bring your own keys), plug and play.

## Guardrails

- **Personal repo only.** The repo is `github.com/SwayamTiwari-199x/JFinder`. Use the `github.com-personal` SSH alias for the remote — the work config rewrites `git@github.com:` inside work directories, and the explicit alias cannot be rewritten.
- **`gh` is still the work account.** Never run `gh repo create`, `gh issue` or `gh pr` in this directory until `gh auth switch` or a personal `GH_TOKEN` is in place.
- Never commit secrets. `.env` / `config.toml` stay gitignored; ship `.env.example` and a README section on where to get free keys.
- Prefer storing the parsed resume profile over the raw PDF.

## Agent skills

### Issue tracker

GitHub Issues, once a personal-account remote exists. See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical roles, label strings equal to role names. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
