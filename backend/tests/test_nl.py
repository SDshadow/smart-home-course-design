from app.strategy.nl import parse_intent


def test_parse_temperature_command():
    result = parse_intent("把客厅空调调到26度")
    intent = result["intent"]
    assert intent["room"] == "客厅"
    assert intent["type"] == "ac"
    assert intent["capability"] == "target_temp"
    assert intent["value"] == 26
    assert result["source"] == "keyword"
    assert result["needsConfirmation"] is False


def test_parse_light_on():
    result = parse_intent("打开主卧灯")
    intent = result["intent"]
    assert intent["room"] == "主卧"
    assert intent["type"] == "light"
    assert intent["capability"] == "power"
    assert intent["value"] is True


def test_parse_curtain_open():
    result = parse_intent("把客厅窗帘拉开")
    intent = result["intent"]
    assert intent["type"] == "curtain"
    assert intent["capability"] == "opening"
    assert intent["value"] == 100


def test_all_lights_requires_confirmation():
    result = parse_intent("关闭所有灯")
    assert result["intent"]["type"] == "light"
    assert result["intent"]["value"] is False
    assert result["needsConfirmation"] is True


def test_parse_humidity():
    result = parse_intent("把客厅湿度设到55")
    intent = result["intent"]
    assert intent["type"] == "dehumidifier"
    assert intent["capability"] == "target_humidity"
    assert intent["value"] == 55


def test_unknown_device_is_low_confidence():
    result = parse_intent("打开电视")
    assert result["intent"]["type"] == "tv"
    assert result["confidence"] >= 0.5


def test_temperature_without_device_infers_ac():
    """只说了温度、没说设备时，应按能力推断成空调，而不是“关闭所有设备”。"""

    result = parse_intent("把温度调到26度")
    intent = result["intent"]
    assert intent["type"] == "ac"
    assert intent["capability"] == "target_temp"
    assert intent["value"] == 26
    assert intent["value"] is not False


def test_dim_light_maps_to_brightness():
    result = parse_intent("客厅灯调暗一点")
    intent = result["intent"]
    assert intent["room"] == "客厅"
    assert intent["type"] == "light"
    assert intent["capability"] == "brightness"
    assert 0 <= intent["value"] <= 40


def test_ambiguous_toggle_requires_confirmation():
    """没有方向词（开/关）的指令不能直接当成“开启全部设备”。"""

    result = parse_intent("有点热")
    assert result["needsConfirmation"] is True
    assert "请确认" in result["explanation"]
