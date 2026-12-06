from app.strategy.comfort import compute_comfort, resolve_season, should_toggle


def test_summer_with_humidity_and_hysteresis():
    decision = compute_comfort(indoor=31.2, outdoor=34, humidity=72, month=7)
    assert decision.season == "summer"
    assert decision.target == 27
    assert decision.action == "cool"
    assert "夏季" in decision.reason
    assert "27" in decision.reason


def test_winter_dry_air_raises_target_and_heats():
    decision = compute_comfort(indoor=16.5, outdoor=2, humidity=35, month=1)
    assert decision.season == "winter"
    assert decision.target == 21
    assert decision.action == "heat"
    assert 18 <= decision.target <= 22


def test_transition_prefers_natural_ventilation():
    decision = compute_comfort(indoor=24, outdoor=22, humidity=55, month=4)
    assert decision.season == "transition"
    assert decision.target is None
    assert decision.action == "ventilate"
    assert "自然通风" in decision.reason


def test_target_stays_inside_comfort_band():
    hot_humid = compute_comfort(indoor=35, outdoor=40, humidity=95, month=8)
    assert 24 <= hot_humid.target <= 28

    dry_winter = compute_comfort(indoor=10, outdoor=-5, humidity=10, month=1)
    assert 18 <= dry_winter.target <= 22


def test_hysteresis_keeps_current_state_inside_band():
    decision = compute_comfort(indoor=26.2, outdoor=33, humidity=55, month=7)
    assert decision.target == 26
    assert decision.action == "maintain"

    assert should_toggle(False, 26.2, 26, 1.0) is None
    assert should_toggle(False, 27.0, 26, 1.0) is True
    assert should_toggle(True, 24.8, 26, 1.0) is False


def test_season_resolution():
    assert resolve_season(7, 20) == "summer"
    assert resolve_season(1, 20) == "winter"
    assert resolve_season(4, 20) == "transition"
    assert resolve_season(4, 30) == "summer"
    assert resolve_season(4, 0) == "winter"
