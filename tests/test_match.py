from jfinder.match import evaluate
from jfinder.models import Flag, Job, Profile, Requirements


def _profile(**kw) -> Profile:
    base = dict(
        name="A",
        degree="BVOC",
        specialisation="AIDS",
        year_of_study=2,
        graduation_year=2028,
        cities=["mumbai"],
        remote_ok=True,
        skills={"python"},
    )
    base.update(kw)
    return Profile(**base)


def _job(**kw) -> Job:
    base = dict(company="Acme", title="AI Intern", locations=["Mumbai"], remote=False)
    base.update(kw)
    return Job(**base)


def _req(**kw) -> Requirements:
    base = dict(degree_types={"BVOC"}, grad_years={2028}, skills={"python"})
    base.update(kw)
    return Requirements(**base)


def test_multi_location_in_scope():
    job = _job(locations=["Bengaluru", "Hyderabad"])
    profile = _profile(cities=["hyderabad"])
    assert evaluate(job, _req(), profile).location_status == "in_scope"


def test_far_keeps_degree_flag():
    job = _job(locations=["London"])
    req = _req(degree_types={"ENGINEERING_UG"})
    v = evaluate(job, req, _profile())
    assert v.location_status == "far"
    assert any(f.field == "degree" for f in v.flags)


def test_unknown_requirements_are_unclear():
    req = _req(degree_types=set(), grad_years=set())
    assert evaluate(_job(), req, _profile()).eligibility == "unclear"


def test_remote_respects_remote_ok():
    job = _job(remote=True, locations=[])
    assert evaluate(job, _req(), _profile(remote_ok=False)).location_status == "far"


def test_remote_in_scope_when_allowed():
    job = _job(remote=True, locations=[])
    assert evaluate(job, _req(), _profile(remote_ok=True)).location_status == "in_scope"


def test_any_degree_is_compatible():
    assert evaluate(_job(), _req(degree_types={"ANY"}), _profile()).eligibility == "eligible"


def test_wrong_batch_is_borderline_with_flag():
    v = evaluate(_job(), _req(grad_years={2027}), _profile(graduation_year=2028))
    assert v.eligibility == "borderline"
    assert any(f.field == "grad_year" for f in v.flags)


def test_experience_shortfall_is_borderline():
    v = evaluate(_job(), _req(exp_years=2), _profile(experience_years=0))
    assert v.eligibility == "borderline"
    assert any(f.field == "experience" for f in v.flags)


def test_score_is_jaccard_of_skills():
    v = evaluate(_job(), _req(skills={"python", "sql"}), _profile(skills={"python"}))
    assert v.score == 0.5


def test_flag_carries_both_values():
    v = evaluate(_job(), _req(degree_types={"ENGINEERING_UG"}), _profile())
    flag = next(f for f in v.flags if f.field == "degree")
    assert isinstance(flag, Flag)
    assert flag.posting_value == "ENGINEERING_UG"
    assert flag.profile_value == "BVOC"
