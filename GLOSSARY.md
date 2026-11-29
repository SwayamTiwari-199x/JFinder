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
