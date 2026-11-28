from jfinder.extract.rules import extract


def test_mixed_degree_wording_is_any():
    assert extract("B.Tech or any graduate may apply", {}, {}).degree_types == {"ANY"}


def test_btech_and_be_collapse():
    assert extract("B.E./B.Tech required", {}, {}).degree_types == {"ENGINEERING_UG"}


def test_bvoc_is_its_own_family():
    assert extract("Open to BVoc students", {}, {}).degree_types == {"BVOC"}


def test_all_degree_families():
    cases = {
        "B.Sc in Statistics": "BSC",
        "BCA final year": "BCA",
        "MCA students only": "MCA",
        "M.Tech research": "MTECH",
        "MSc Data Science": "MSC",
    }
    for text, expected in cases.items():
        assert extract(text, {}, {}).degree_types == {expected}, text


def test_graduation_batch():
    assert extract("2027 batch only", {}, {}).grad_years == {2027}


def test_batch_after_year_wording():
    assert extract("Open to graduates of 2026 and 2027", {}, {}).grad_years == {2026, 2027}


def test_unrelated_year_is_not_a_batch():
    assert extract("Serving customers since 2019", {}, {}).grad_years == set()


def test_stipend_range():
    r = extract("Stipend: Rs. 15,000 - 20,000 per month", {}, {})
    assert (r.stipend_min, r.stipend_max) == (15000, 20000)


def test_single_stipend():
    assert extract("You get ₹25,000 per month", {}, {}).stipend_min == 25000


def test_ordinary_words_containing_rs_are_not_stipends():
    # "others," used to match the money regex as "rs," and crash on int("").
    text = "Backed by Y Combinator and others, we are looking for talent."
    r = extract(text, {}, {})
    assert (r.stipend_min, r.stipend_max) == (None, None)
    assert extract("40 hours, 5 years, 12 users", {}, {}).stipend_min is None


def test_currency_word_needs_a_word_boundary():
    assert extract("others 500 rupees", {}, {}).stipend_min is None


def test_extract_never_raises_on_hostile_text():
    # Posting text is untrusted: a crash here silently kills a whole board.
    hostile = [
        "",
        " ",
        "others,",
        "hours, years, customers, servers, users, partners, numbers,",
        "rs, rs. rs, ₹, INR , inr, Rs.",
        "₹",
        "Rs.",
        "₹,",
        "1,2,3",
        "₹999999999999999999999999",
        "10,000 -",
        "- 5,000",
        "rs 0",
        "₹1,00,000 to ₹2,00,000",
        "₹ 1 , 2 , 3",
        "Stipend: ₹\n\n\t15,000",
        "🔥💸 ₹25,000/mo — apply now 🚀",
        "2028 2027 2026 2025 batch",
        "0 years, 99+ years",
        "₹" * 500,
        "rs " * 500,
        "a" * 10_000,
    ]
    for text in hostile:
        r = extract(text, {}, {})
        assert r.stipend_min is None or isinstance(r.stipend_min, int)
        assert r.stipend_max is None or isinstance(r.stipend_max, int)
        if r.stipend_min is not None and r.stipend_max is not None:
            assert r.stipend_min <= r.stipend_max


def test_experience_and_remote():
    r = extract("2-3 years of experience, remote role", {}, {})
    assert r.exp_years == 3 and r.remote is True


def test_fresher_means_zero():
    assert extract("Freshers welcome", {}, {}).exp_years == 0


def test_skills_come_from_taxonomy():
    tax = {"python": [], "sql": []}
    assert extract("Python and SQL", {}, tax).skills == {"python", "sql"}
