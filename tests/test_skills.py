from skill_checkup.skills import Unit, check_loaded, digest, listing, settings_for

UNITS = [Unit("mine", "personal", ["mine"], "1"), Unit("p@m", "plugin", ["p:a", "p:b"], "2")]


def test_settings_switch_skills_and_plugins_differently():
    assert settings_for(UNITS, frozenset()) == {"skillOverrides": {"mine": "off"}, "enabledPlugins": {"p@m": False}}
    assert settings_for(UNITS, frozenset({"mine", "p@m"})) == {}


def test_check_loaded():
    assert check_loaded(UNITS, frozenset({"mine"}), ["mine", "bundled"]) is None
    assert "should be off" in check_loaded(UNITS, frozenset({"mine"}), ["mine", "p:a"])
    assert "should be on" in check_loaded(UNITS, frozenset({"p@m"}), ["p:a"])


def test_digest_ignores_process_markers(tmp_path):
    (tmp_path / "SKILL.md").write_text("x")
    before = digest(tmp_path)
    (tmp_path / ".in_use").mkdir()
    (tmp_path / ".in_use/123").write_text("")
    assert digest(tmp_path) == before
    (tmp_path / "SKILL.md").write_text("y")
    assert digest(tmp_path) != before


def test_listing_handles_multiline_and_similar_names():
    text = (
        "The following skills are available for use with the Skill tool:\n\n"
        "- pdf: One.\n- not a skill\n- pdf-tools: Two.\n- p:a: Three.\n\nToday is Monday."
    )
    found = listing([{"messages": [{"role": "system", "content": [{"text": text}]}]}], ["p:a", "pdf", "pdf-tools"])
    assert found == {"pdf": "- pdf: One.\n- not a skill", "pdf-tools": "- pdf-tools: Two.", "p:a": "- p:a: Three."}
