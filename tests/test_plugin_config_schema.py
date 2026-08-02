from pydantic import BaseModel

from automas_script_maafw_pack_m9a.schema import Config


def test_pack_exposes_empty_host_config_model() -> None:
    assert issubclass(Config, BaseModel)
    assert Config.model_json_schema()["properties"] == {}
    assert Config.model_validate({}).model_dump() == {}
