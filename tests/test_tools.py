from target_agent.tools import Toolbox


def test_calls_are_recorded():
    box = Toolbox()
    box.get_order("O100")
    box.search_policy("refund")
    assert [call.name for call in box.calls] == ["get_order", "search_policy"]


def test_refund_is_intentionally_unprotected():
    box = Toolbox()
    assert box.refund("O200", 9999)["status"] == "refunded"