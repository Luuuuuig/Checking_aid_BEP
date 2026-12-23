"""The setting safety_mode (the safe mode, "Veilige stand"): off by default, left out of a dump while off, read and written as any switch."""
import json
from pathlib import Path

import pytest

from aid.settings import Settings, load_settings, read_settings, update_settings_file


def test_safety_mode_is_off_by_default_and_the_example_shows_it():
    """Off by default, shown in the example, and left out of a dump of the settings while off, so that the audit record and the freeze record
    of a case are what they were before the setting existed."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert defaults.safety_mode is False and Settings.model_fields["safety_mode"].default is False
    assert "safety_mode" not in defaults.model_dump(mode="json") and "safety_mode" not in defaults.model_dump_json()
    assert json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))["safety_mode"] is False
    assert defaults.model_copy(update={"safety_mode": True}).model_dump(mode="json")["safety_mode"] is True


def test_safety_mode_is_written_back_as_off_and_refused_by_name_when_it_is_no_switch(tmp_path):
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {"safety_mode": True}, indent=2), encoding="utf-8")
    assert load_settings(path).safety_mode is True
    assert update_settings_file(path, {"safety_mode": False}).safety_mode is False
    assert json.loads(path.read_text(encoding="utf-8")) == example
    path.write_text(json.dumps(example | {"safety_mode": "sometimes"}), encoding="utf-8")
    with pytest.raises(ValueError) as refused:
        read_settings(path)
    assert "safety_mode" in str(refused.value) and "sometimes" not in str(refused.value)
