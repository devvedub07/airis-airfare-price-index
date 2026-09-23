import pytest

from backend.sources.basket import BasketError, load_psd_basket


def _w(tmp_path, text):
    p = tmp_path / "psd.csv"
    p.write_text(text)
    return p


def test_absent_file_means_no_psd_override(tmp_path):
    assert load_psd_basket(tmp_path / "nope.csv") is None


def test_psd_weights_are_normalised_and_versioned(tmp_path):
    b = load_psd_basket(_w(tmp_path, "route_code,weight,version\nDEL-BOM,3,PSD-1\nDEL-BLR,1,PSD-1\n"))
    assert {r["code"] for r in b} == {"DEL-BOM", "DEL-BLR"}
    assert abs(sum(r["weight"] for r in b) - 1.0) < 1e-12
    assert b[0]["weight"] == pytest.approx(0.75)
    assert b[0]["version"] == "PSD-1" and b[0]["origin_city"] == "Delhi"


def test_a_route_outside_the_simulator_table_is_still_accepted(tmp_path):
    b = load_psd_basket(_w(tmp_path, "route_code,weight\nPNQ-GOI,1\n"))
    assert b[0]["origin"] == "PNQ" and b[0]["origin_city"] == "PNQ"


@pytest.mark.parametrize("text,msg", [
    ("route_code\nDEL-BOM\n", "missing column"),
    ("route_code,weight\nDELBOM,1\n", "route codes"),
    ("route_code,weight\nDEL-BOM,1\nDEL-BOM,2\n", "duplicate"),
    ("route_code,weight\nDEL-BOM,-1\n", "positive"),
    ("route_code,weight\nDEL-BOM,abc\n", "positive"),
])
def test_a_malformed_psd_file_fails_loudly_instead_of_falling_back(tmp_path, text, msg):
    with pytest.raises(BasketError, match=msg):
        load_psd_basket(_w(tmp_path, text))
