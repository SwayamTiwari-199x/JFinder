from jfinder.ingest.normalize import dedupe_key, is_india, normalize_city, title_matches


def test_india_vocabulary():
    assert is_india(["Bengaluru, India"])
    assert is_india(["Remote (India)"])
    assert is_india(["IN"])
    assert not is_india(["London, United Kingdom"])


def test_india_matches_one_of_many():
    assert is_india(["London", "Pune"])


def test_india_rejects_the_word_in():
    assert not is_india(["Remote - anywhere in the world"])


def test_title_filter():
    assert title_matches("Data Science Intern")
    assert title_matches("Internship - Marketing")
    assert title_matches("Graduate Engineer Trainee")
    assert title_matches("GET 2027")
    assert not title_matches("Senior Staff Engineer")
    assert not title_matches("Internal Audit Lead")


def test_normalize_city_aliases():
    assert normalize_city("Bangalore, India") == "bengaluru"
    assert normalize_city("  BOMBAY ") == "mumbai"
    assert normalize_city("Pune") == "pune"


def test_dedupe_key_ignores_case_and_space():
    assert dedupe_key("Acme", "AI  Intern", "Mumbai") == dedupe_key("acme", "ai intern", "mumbai")


def test_dedupe_key_separates_different_jobs():
    assert dedupe_key("Acme", "AI Intern", "Mumbai") != dedupe_key("Acme", "AI Intern", "Pune")
