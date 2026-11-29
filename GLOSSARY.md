# JFinder

Local-first internship finder for students in India. A posting is fetched from a
source, read into requirements, then judged against one student's profile.

## Language

**Source**:
A named job board or search API that a refresh reads from.
_Avoid_: adapter, feed, scraper

**RawJob**:
A posting as a source reports it, before it is stored or matched.
_Avoid_: listing, result

**Requirement**:
A stated condition read from a posting — degree type, batch year, skill,
experience, location or stipend. Unread requirements stay unknown.
_Avoid_: criterion, filter

**Flag**:
A named reason attached to a verdict, including every degree or batch mismatch.
Flags are retained through all grouping and filtering.
_Avoid_: warning, note, annotation

**Verdict**:
The judgement for one job: a location status, an eligibility value and the
retained flags. It is never just a score.
_Avoid_: match, rank, result

**Location status**:
`in_scope` when the job is in India or remote, `far` otherwise.
_Avoid_: location match, geography

**Eligibility**:
`eligible` only when every requirement was read and met, `borderline` when the
student nearly matches, `unclear` when something could not be read.
_Avoid_: qualified, yes/no, fit

**Failure reason**:
A fixed, safe label for why a source failed, such as `busy (429)` or
`timed out`. It never contains the raw exception, a URL or a key.
_Avoid_: error message, exception, log

**Service**:
One configured model provider, with its own key, selected model and paid-model
flag. A service may hold an environment-supplied key that is never saved.
_Avoid_: provider, account, credential

**Model catalog**:
The bundled list of services, model ids, metadata paths and free/paid marks.
Refreshed ids are merged into it for the current session.
_Avoid_: model list, registry, price list

**Free model**:
A model the router may call automatically. Paid models are labelled but are
never called as a fallback.
_Avoid_: cheap model, default model

**Allowance**:
A fixed safe summary of remaining free capacity reported by a provider, such as
free tokens or requests left. It is never a raw response body or a price.
_Avoid_: quota, balance, billing

**Cooldown**:
The 60-second pause applied to one free model after a `busy (429)` response.
Other free models may still be tried.
_Avoid_: retry delay, backoff, ban

**Requirement hash**:
`sha256(title + "\n" + description)`. Identical posting text shares one stored
`Requirements` row across all jobs while keeping `extracted_by`.
_Avoid_: cache key, job id, dedupe id

**Exhaustion**:
The state where no free model can be called. It is reported with one fixed
sentence and never causes a switch to a paid model.
_Avoid_: rate limit, payment error, quota exceeded
