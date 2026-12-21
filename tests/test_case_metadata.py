from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_case_001_declares_the_compared_preprocessing_settings():
    config = yaml.safe_load(
        (ROOT / "cases/case_001_highpass_01_vs_1hz/config.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert config["variant_a"]["highpass_hz"] == 0.1
    assert config["variant_b"]["highpass_hz"] == 1.0
    assert config["filter"]["lowpass_hz"] == 40.0
    assert config["reference"] == "preserve"


def test_case_001_event_selection_is_configurable():
    config = yaml.safe_load(
        (ROOT / "cases/case_001_highpass_01_vs_1hz/config.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert config["event_selection"] == {
        "association_window_s": 1.5,
        "min_rt_s": 0.2,
        "max_rt_s": 1.0,
    }
    assert "event_description_regex" not in config.get("epoching", {})
    assert "response_condition" not in config.get("epoching", {})
