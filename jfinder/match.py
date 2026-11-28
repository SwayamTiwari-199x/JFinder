from __future__ import annotations

from jfinder.extract.skills import jaccard
from jfinder.ingest.normalize import normalize_city
from jfinder.models import Flag, Job, Profile, Requirements, Verdict


def evaluate(job: Job, req: Requirements, profile: Profile) -> Verdict:
    flags: list[Flag] = []

    if job.remote:
        in_scope = profile.remote_ok
    else:
        in_scope = bool(
            {normalize_city(c) for c in profile.cities} & {normalize_city(c) for c in job.locations}
        )

    degrees = req.degree_types
    if degrees and "ANY" not in degrees and profile.degree not in degrees:
        flags.append(Flag("degree", ", ".join(sorted(degrees)), profile.degree))

    if req.grad_years and profile.graduation_year not in req.grad_years:
        flags.append(
            Flag(
                "grad_year",
                ", ".join(str(y) for y in sorted(req.grad_years)),
                str(profile.graduation_year),
            )
        )

    if req.exp_years is not None and req.exp_years > profile.experience_years:
        flags.append(
            Flag("experience", f"{req.exp_years} years", f"{profile.experience_years} years")
        )

    # Unknown is never eligible: an unread requirement is reported, not assumed away.
    if not req.degree_types or not req.grad_years:
        flags.append(Flag("requirements", "not stated", "unknown", kind="unknown"))
        eligibility = "unclear"
    elif flags:
        eligibility = "borderline"
    else:
        eligibility = "eligible"

    return Verdict(
        location_status="in_scope" if in_scope else "far",
        eligibility=eligibility,
        flags=flags,
        score=jaccard(req.skills, profile.skills),
    )
