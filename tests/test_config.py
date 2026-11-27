from jfinder.config import Config


def test_config_round_trips(tmp_path):
    cfg = Config(llm_provider="groq", llm_model="openai/gpt-oss-20b", default_city="Mumbai")
    p = tmp_path / "config.toml"
    cfg.save(p)
    assert Config.load(p).default_city == "Mumbai"


def test_env_overrides_api_key():
    assert Config.from_env(Config(), {"JFINDER_LLM_API_KEY": "k"}).llm_api_key == "k"


def test_load_missing_file_gives_defaults(tmp_path):
    cfg = Config.load(tmp_path / "nope.toml")
    assert cfg.llm_provider == "groq" and cfg.llm_api_key == ""


def test_saved_key_survives_quotes(tmp_path):
    p = tmp_path / "config.toml"
    Config(llm_api_key='a"b\\c').save(p)
    assert Config.load(p).llm_api_key == 'a"b\\c'
