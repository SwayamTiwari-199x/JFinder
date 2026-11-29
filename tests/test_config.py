from jfinder.config import Config
from jfinder.models import Service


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


def test_legacy_config_migrates_to_one_service(tmp_path):
    p = tmp_path / "config.toml"
    Config(llm_provider="groq", llm_api_key="k", llm_model="m").save(p)
    svcs = Config.load(p).active_services()
    assert len(svcs) == 1 and svcs[0].id == "groq"
    assert svcs[0].api_key == "k" and svcs[0].selected_model == "m"
    assert svcs[0].base_url == "https://api.groq.com/openai/v1"
    assert svcs[0].allow_paid is False and svcs[0].key_state == "not checked"


def test_services_round_trip(tmp_path):
    cfg = Config(services=[Service(id="openrouter", api_key="k", allow_paid=True)])
    p = tmp_path / "config.toml"
    cfg.save(p)
    loaded = Config.load(p).active_services()
    assert loaded[0].id == "openrouter" and loaded[0].api_key == "k"
    assert loaded[0].allow_paid is True


def test_env_targets_default_service_and_by_id():
    base = Config(services=[Service(id="groq"), Service(id="openrouter")])
    out = Config.from_env(base, {"JFINDER_LLM_API_KEY": "a", "JFINDER_OPENROUTER_API_KEY": "b"})
    assert out.services[0].api_key == "a" and out.services[1].api_key == "b"
    assert base.services[0].api_key == ""


def test_from_env_does_not_mutate_stored_config(tmp_path):
    p = tmp_path / "config.toml"
    Config(services=[Service(id="groq")]).save(p)
    out = Config.from_env(Config.load(p), {"JFINDER_LLM_API_KEY": "secret"})
    assert out.active_services()[0].api_key == "secret"
    assert Config.load(p).services[0].api_key == ""


def test_legacy_load_materializes_service_for_editing(tmp_path):
    p = tmp_path / "config.toml"
    Config(llm_provider="groq", llm_api_key="k", llm_model="m").save(p)
    cfg = Config.load(p)
    assert len(cfg.services) == 1
    assert cfg.services[0].api_key == "k" and cfg.services[0].selected_model == "m"


def test_legacy_config_respects_per_service_environment(tmp_path):
    p = tmp_path / "config.toml"
    Config(llm_provider="groq", llm_api_key="saved", llm_model="m").save(p)
    out = Config.from_env(
        Config.load(p),
        {"JFINDER_GROQ_API_KEY": "envkey", "JFINDER_GROQ_MODEL": "env-model"},
    )
    assert out.active_services()[0].api_key == "envkey"
    assert out.active_services()[0].selected_model == "env-model"
    assert Config.load(p).services[0].api_key == "saved"
