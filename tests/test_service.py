from vpn_bot.service import _traffic_used


def test_traffic_used_supports_client_traffic_shape() -> None:
    assert _traffic_used({"up": 10, "down": 20}) == 30


def test_traffic_used_prefers_aggregate_field() -> None:
    assert _traffic_used({"usedTraffic": 42, "up": 10, "down": 20}) == 42

