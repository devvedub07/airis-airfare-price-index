from backend.sources.live_akasa import fare_sheet_url_from_html, parse_fare_sheet_pair


SAMPLE = """
Updated on: 1-Sep-26
New Delhi - Mumbai Minimum 0 0 1,593 1,792 2,281
New Delhi - Mumbai Maximum 0 0 1,991 2,240 2,851
Mumbai - Goa Minimum 0 0 900 1,100
"""


def test_parse_delhi_mumbai_level1_bands():
    fares = parse_fare_sheet_pair(SAMPLE, "Delhi", "Mumbai")
    assert fares[0] == 1593
    assert fares[1] == 1991


def test_fare_sheet_url_from_homepage_html():
    html = (
        '<a href="https://assets.akasaair.com/f/159922/x/c1ce86c83e/fare-sheet-akasa-air.pdf">'
        "Fare sheet</a>"
    )
    assert fare_sheet_url_from_html(html).endswith("fare-sheet-akasa-air.pdf")
