from backend.sources.live_indigo import (
    amounts_from_payload, city_name, is_edge_block_page,
)


def test_city_name_from_basket():
    assert city_name("DEL") == "Delhi"
    assert city_name("BOM") == "Mumbai"


def test_amounts_from_booking_json():
    payload = {
        "flights": [
            {"totalFare": 5120, "adultCount": 1, "year": 2026},
            {"price": {"amount": 6488.0, "currency": "INR"}},
        ]
    }
    fares = amounts_from_payload(payload)
    assert 5120 in fares
    assert 6488 in fares
    assert 1 not in fares
    assert 2026 not in fares


def test_akamai_failover_is_a_block_not_a_parse_miss():
    html = (
        '<img src="https://www.goindigo.in/akamfailoverpage/indigologo.svg">'
        "<h1>Something went wrong</h1>"
        "<p>Please contact our customer support team.</p>"
    )
    assert is_edge_block_page(html, "Something went wrong") is True
    assert is_edge_block_page("<div>₹ 4,999 Search flights</div>", "₹ 4,999") is False
