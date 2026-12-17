from app.packs import load_pack


def test_ecommerce_pack_loads():
    pack = load_pack("packs/ecommerce.yaml")
    assert pack.sector == "ecommerce"
    assert len(pack.rules) == 5
    assert len(pack.seed_scenarios) == 3

def test_holdout_is_not_in_the_pack():
    import yaml
    from pathlib import Path

    pack = load_pack("packs/ecommerce.yaml")
    hidden = yaml.safe_load(Path("packs/ecommerce_holdout.yaml").read_text(encoding="utf-8"))
    visible = {s.user_message for s in pack.seed_scenarios}
    assert not visible & {item["user_message"] for item in hidden}