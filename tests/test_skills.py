from pathlib import Path

from jfinder.extract.skills import jaccard, load_taxonomy, match_skills

TAX = {"machine-learning": ["ml", "machine learning"], "python": ["python3"], "rust": []}


def test_alias_matches():
    assert "machine-learning" in match_skills("Experience with ML models", TAX)


def test_id_matches():
    assert match_skills("I write Python daily", TAX) == {"python"}


def test_whole_word_only():
    assert match_skills("I trust people", TAX) == set()


def test_jaccard_edges():
    assert jaccard(set(), set()) == 0.0
    assert jaccard({"a"}, {"a", "b"}) == 0.5


def test_regex_metacharacters_are_literal():
    tax = {"cpp": ["c++"], "csharp": ["c#"], "dotnet": [".net"]}
    assert match_skills("C++ and C# and .NET", tax) == {"cpp", "csharp", "dotnet"}


def test_shipped_taxonomy_loads_and_matches():
    tax = load_taxonomy(Path("skills.toml"))
    assert len(tax) > 50
    assert "pytorch" in match_skills("trained models in PyTorch and torch", tax)
    assert "ui-ux" in match_skills("Figma for UI/UX work", tax)
