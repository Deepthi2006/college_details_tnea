import pytest
from extraction.clean_data import (
    clean_string, clean_integer, clean_boolean, clean_url,
    clean_email, clean_phone, clean_district, clean_raw_college_data
)
from extraction.validators import (
    calculate_confidence, validate_and_deduplicate, CollegeSchema
)

def test_clean_string():
    assert clean_string("  Hello   World  \nNew   Line ") == "Hello World New Line"
    assert clean_string(None) == ""
    assert clean_string("NoChanges") == "NoChanges"

def test_clean_integer():
    assert clean_integer("123,456") == 123456
    assert clean_integer("  45  ") == 45
    assert clean_integer("NoDigits Here") is None
    assert clean_integer(None) is None

def test_clean_boolean():
    assert clean_boolean("Yes") is True
    assert clean_boolean("YES") is True
    assert clean_boolean("y") is True
    assert clean_boolean("No") is False
    assert clean_boolean("N") is False
    assert clean_boolean(None) is False

def test_clean_url():
    assert clean_url("www.annauniv.edu") == "http://www.annauniv.edu"
    assert clean_url("https://ceg.annauniv.edu") == "https://ceg.annauniv.edu"
    assert clean_url("nil") == ""
    assert clean_url("  ") == ""

def test_clean_email():
    assert clean_email("deanceg @ annauniv. edu") == "deanceg@annauniv.edu"
    assert clean_email("NIL") == ""

def test_clean_phone():
    assert clean_phone("044-2235 8491 / 90") == "044-2235 8491 / 90"

def test_clean_district():
    assert clean_district("Coimbatore District") == "Coimbatore"
    assert clean_district("Tiruppur Dt") == "Tiruppur"
    assert clean_district("Chennai-600 025") == "Chennai"

def test_calculate_confidence():
    # Record with all fields present
    good_record = {
        "college_code": "0001",
        "college_name": "Anna University CEG",
        "district": "Chennai",
        "pincode": "600025",
        "principal_name": "Dr. L. SUGANTHI",
        "bank_details": {
            "bank_ac_no": "12345",
            "bank_name": "SBI"
        },
        "courses": [{"branch_code": "CE", "approved_intake": 60}],
        "hostel": {
            "caution_deposit": 5000,
            "boys_hostel": {"accommodation_available": True},
            "girls_hostel": {"accommodation_available": True}
        },
        "transport": {
            "facilities_available": True
        },
        "contact": {
            "email": "dean@ceg.edu",
            "website": "http://ceg.edu",
            "phone": "12345"
        }
    }
    score = calculate_confidence(good_record)
    assert score >= 0.90  # Excellent
    
    # Missing required code
    bad_record = {
        "college_code": "",
        "college_name": "Some College"
    }
    assert calculate_confidence(bad_record) == 0.0

def test_duplicate_detection():
    # Input with duplicate college codes
    mock_cleaned = [
        {
            "physical_page": 48,
            "college_code": "0001",
            "college_name": "College A",
            "principal_name": "P A",
            "address": "Addr A",
            "taluk": "Tal A",
            "district": "Chennai",
            "pincode": "600025",
            "contact": {"phone": "123", "email": "a@a.com", "website": "http://a.com"},
            "bank_details": {"bank_ac_no": "1", "bank_name": "B1"},
            "courses": [{"branch_code": "CE", "branch_name": "Civil", "approved_intake": 60}],
            "hostel": {"boys_hostel": {"accommodation_available": True}, "girls_hostel": {"accommodation_available": True}},
            "transport": {"facilities_available": True}
        },
        # Duplicate college code
        {
            "physical_page": 49,
            "college_code": "0001",
            "college_name": "College A Duplicate Code",
            "principal_name": "P B",
            "address": "Addr B",
            "taluk": "Tal B",
            "district": "Chennai",
            "pincode": "600025",
            "contact": {"phone": "456", "email": "b@b.com", "website": "http://b.com"},
            "bank_details": {"bank_ac_no": "2", "bank_name": "B2"},
            "courses": [{"branch_code": "CE", "branch_name": "Civil", "approved_intake": 60}],
            "hostel": {"boys_hostel": {"accommodation_available": True}, "girls_hostel": {"accommodation_available": True}},
            "transport": {"facilities_available": True}
        },
        # Unique college code but duplicate name
        {
            "physical_page": 50,
            "college_code": "0002",
            "college_name": "College A",  # Duplicate name
            "principal_name": "P C",
            "address": "Addr C",
            "taluk": "Tal C",
            "district": "Coimbatore",
            "pincode": "641001",
            "contact": {"phone": "789", "email": "c@c.com", "website": "http://c.com"},
            "bank_details": {"bank_ac_no": "3", "bank_name": "B3"},
            "courses": [
                {"branch_code": "CE", "branch_name": "Civil", "approved_intake": 60},
                {"branch_code": "CE", "branch_name": "Civil Duplicate", "approved_intake": 30} # Duplicate branch code
            ],
            "hostel": {"boys_hostel": {"accommodation_available": True}, "girls_hostel": {"accommodation_available": True}},
            "transport": {"facilities_available": True}
        }
    ]
    
    validated, summary, warnings, errors, low_conf = validate_and_deduplicate(mock_cleaned)
    
    # 1 duplicate code (critical error, should drop it) -> len output is 2
    assert len(validated) == 2
    assert summary["duplicate_counts"]["duplicate_college_codes"] == 1
    assert summary["duplicate_counts"]["duplicate_college_names"] == 1
    assert summary["duplicate_counts"]["duplicate_course_rows"] == 1
    
    assert len(errors) == 1  # 1 critical duplicate code error
    assert len(warnings) == 2 # 1 duplicate name warning + 1 duplicate course warning

def test_railway_station_extraction():
    # 1. Test clean_raw_college_data handles Table 2 railway fields properly
    raw_college = {
        "physical_page": 48,
        "college_code": "0001",
        "college_name": "College A",
        "table1_raw": {},
        "table2_raw": {
            "Nearest Railway Station": "KASTHURIBAI NAGAR / GUINDY",
            "Distance in KM from Nearest Railway Station": "3"
        },
        "courses_raw": [],
        "table4_raw": {}
    }
    cleaned = clean_raw_college_data(raw_college)
    assert cleaned["bank_details"]["nearest_railway_station"] == "KASTHURIBAI NAGAR / GUINDY"
    assert cleaned["bank_details"]["railway_distance_km"] == 3

    # 1b. Test clean_raw_college_data handles decimal strings and space-insensitive keys properly
    raw_college_squashed = {
        "physical_page": 527,
        "college_code": "2684",
        "college_name": "College B",
        "table1_raw": {},
        "table2_raw": {
            "BankA/cNo.": "1034201001143",
            "BankName": "CANARA BANK",
            "Distancein KMfrom\nDist. HQ": "20",
            "NearestRailwayStation": "COIMBATORE",
            "Distancein KMfrom\nNearestRailwayStation": "0.5"  # float test
        },
        "courses_raw": [],
        "table4_raw": {}
    }
    cleaned_squashed = clean_raw_college_data(raw_college_squashed)
    assert cleaned_squashed["bank_details"]["bank_ac_no"] == "1034201001143"
    assert cleaned_squashed["bank_details"]["bank_name"] == "CANARA BANK"
    assert cleaned_squashed["bank_details"]["dist_hq_distance_km"] == 20
    assert cleaned_squashed["bank_details"]["nearest_railway_station"] == "COIMBATORE"
    # 0.5 rounded using Python banker's rounding is 0, or standard float parse
    assert cleaned_squashed["bank_details"]["railway_distance_km"] in (0, 1)

    # Test other floats
    raw_college_floats = {
        "physical_page": 48,
        "college_code": "0001",
        "college_name": "College A",
        "table1_raw": {},
        "table2_raw": {
            "Distance in KM from Nearest Railway Station": "1.5"
        },
        "courses_raw": [],
        "table4_raw": {}
    }
    cleaned_floats = clean_raw_college_data(raw_college_floats)
    assert cleaned_floats["bank_details"]["railway_distance_km"] == 2 # 1.5 rounded to 2

    cleaned_floats_high = clean_raw_college_data({
        "table2_raw": {"Distance in KM from Nearest Railway Station": "6.9000000000000004"}
    })
    assert cleaned_floats_high["bank_details"]["railway_distance_km"] == 7

    # 2. Test calculate_confidence and validate_and_deduplicate for invalid railway fields
    invalid_college = {
        "physical_page": 48,
        "college_code": "0001",
        "college_name": "College A",
        "principal_name": "P A",
        "address": "Addr A",
        "taluk": "Tal A",
        "district": "Chennai",
        "pincode": "600025",
        "contact": {"phone": "123", "email": "a@a.com", "website": "http://a.com"},
        "bank_details": {
            "bank_ac_no": "1", 
            "bank_name": "B1",
            "nearest_railway_station": "3",  # Numeric-only (invalid)
            "railway_distance_km": "KASTHURIBAI NAGAR" # Text instead of integer (invalid)
        },
        "courses": [{"branch_code": "CE", "branch_name": "Civil", "approved_intake": 60}],
        "hostel": {"boys_hostel": {"accommodation_available": True}, "girls_hostel": {"accommodation_available": True}},
        "transport": {"facilities_available": True}
    }

    # Verify calculate_confidence drops score
    good_version = dict(invalid_college)
    good_version["bank_details"] = {
        "bank_ac_no": "1",
        "bank_name": "B1",
        "nearest_railway_station": "GUINDY",
        "railway_distance_km": 3
    }
    
    score_good = calculate_confidence(good_version)
    score_bad = calculate_confidence(invalid_college)
    assert score_bad < score_good

    # Verify validate_and_deduplicate handles warning and coercion
    validated, summary, warnings, errors, low_conf = validate_and_deduplicate([invalid_college])
    assert len(validated) == 1
    assert validated[0]["bank_details"]["nearest_railway_station"] == "3"
    assert validated[0]["bank_details"]["railway_distance_km"] is None  # Coerced to None
    
    assert any("invalid nearest_railway_station" in w for w in warnings)
    assert any("invalid railway_distance_km" in w for w in warnings)
    assert len(errors) == 0  # Should not be critical validation errors

