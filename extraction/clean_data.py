import re

def clean_string(s):
    """
    Cleans up whitespace, removes line breaks, and returns a sanitized string.
    """
    if s is None:
        return ""
    # Replace non-breaking spaces and linebreaks with spaces
    s_clean = str(s).replace('\xa0', ' ').replace('\n', ' ').replace('\r', ' ')
    # Replace multiple spaces with a single space
    s_clean = re.sub(r'\s+', ' ', s_clean)
    return s_clean.strip()

def clean_integer(s):
    """
    Extracts all digits from a string and returns it as an integer.
    Returns None if no digits are found.
    """
    if s is None:
        return None
    s_str = str(s).strip()
    # Extract only digits (ignoring commas, currency, spaces)
    digits = re.sub(r'[^\d]', '', s_str)
    if digits:
        return int(digits)
    return None

def clean_boolean(s):
    """
    Normalizes boolean values. Maps 'yes', 'y', 'true' (case-insensitive) to True,
    and others to False. Returns False for empty/None values.
    """
    if s is None:
        return False
    s_lower = str(s).strip().lower()
    if s_lower in ('yes', 'y', 'true', '1'):
        return True
    return False

def clean_url(s):
    """
    Validates and formats a website URL.
    Ensures http:// or https:// prefix.
    """
    if not s:
        return ""
    s_clean = clean_string(s).lower()
    if s_clean in ('nil', 'none', '-', '---', 'n.a', 'na'):
        return ""
        
    # Remove spacing in URLs (OCR issues)
    s_clean = s_clean.replace(" ", "")
    
    # Check if url has a domain format (contains at least one dot)
    if "." not in s_clean:
        return ""
        
    # Standard prefix check
    if not (s_clean.startswith("http://") or s_clean.startswith("https://")):
        # If it doesn't start with www., but doesn't have http, we just add http://
        s_clean = "http://" + s_clean
        
    return s_clean

def clean_email(s):
    """
    Standardizes email addresses to lowercase and removes spaces.
    """
    if not s:
        return ""
    s_clean = clean_string(s).lower().replace(" ", "")
    if s_clean in ('nil', 'none', '-', '---', 'n.a', 'na'):
        return ""
    # Clean email format verification
    if "@" not in s_clean or "." not in s_clean:
        return ""
    return s_clean

def clean_phone(s):
    """
    Cleans up phone number spacing, slashes, and OCR artifacts.
    """
    if not s:
        return ""
    s_clean = clean_string(s)
    if s_clean.lower() in ('nil', 'none', '-', '---'):
        return ""
    # Normalize slashes and spaces
    s_clean = re.sub(r'\s+', ' ', s_clean)
    return s_clean

def clean_district(s):
    """
    Cleans up district names, removing OCR errors or 'District' suffix.
    """
    if not s:
        return ""
    s_clean = clean_string(s)
    # Remove 'District' or 'Dt' suffix if present
    s_clean = re.sub(r'(?i)\bdistrict\b', '', s_clean)
    s_clean = re.sub(r'(?i)\bdt\b', '', s_clean)
    # Remove any non-alphabetic characters except spaces
    s_clean = re.sub(r'[^a-zA-Z\s]', '', s_clean)
    return clean_string(s_clean)

def clean_raw_college_data(raw_college):
    """
    Cleans and normalizes the parsed dictionary structure from parse_college.py.
    """
    if not raw_college:
        return {}
        
    t1 = raw_college.get("table1_raw", {})
    t2 = raw_college.get("table2_raw", {})
    courses = raw_college.get("courses_raw", [])
    t4 = raw_college.get("table4_raw", {})
    
    # 1. Clean Table 1 (Contact info)
    principal = ""
    address = ""
    taluk = ""
    district = ""
    pincode = ""
    phone = ""
    email = ""
    website = ""
    anti_ragging_phone = ""
    
    # We search keys flexibly to handle OCR label variations
    for k, v in t1.items():
        k_lower = k.lower()
        if "principal" in k_lower or "dean" in k_lower:
            principal = clean_string(v)
        elif "address" in k_lower:
            address = clean_string(v)
        elif "taluk" in k_lower:
            taluk = clean_string(v)
        elif "district" in k_lower:
            district = clean_district(v)
        elif "pincode" in k_lower or "pin code" in k_lower:
            pincode = str(clean_integer(v) or "")
        elif "phone" in k_lower or "fax" in k_lower:
            phone = clean_phone(v)
        elif "email" in k_lower:
            email = clean_email(v)
        elif "website" in k_lower:
            website = clean_url(v)
        elif "anti" in k_lower or "antiphone" in k_lower:
            anti_ragging_phone = clean_phone(v)
            
    # 2. Clean Table 2 (Bank / Connectivity info)
    bank_ac_no = ""
    bank_name = ""
    dist_hq_distance = None
    railway_station = ""
    railway_distance = None
    minority_status = False
    autonomous_status = False
    
    for k, v in t2.items():
        k_lower = k.lower()
        if "ac no" in k_lower or "a/c" in k_lower or "acno" in k_lower:
            bank_ac_no = clean_string(v)
        elif "bank name" in k_lower or "bankname" in k_lower:
            bank_name = clean_string(v)
        elif "dist" in k_lower and "hq" in k_lower:
            dist_hq_distance = clean_integer(v)
        elif "distance" in k_lower and "railway" in k_lower:
            val_str = clean_string(v)
            if not val_str:
                railway_distance = None
            else:
                try:
                    railway_distance = int(round(float(val_str)))
                except ValueError:
                    railway_distance = val_str
        elif "railway" in k_lower:
            railway_station = clean_string(v)
        elif "minority" in k_lower:
            minority_status = clean_boolean(v)
        elif "autonomous" in k_lower:
            autonomous_status = clean_boolean(v)
            
    # 3. Clean Courses list
    cleaned_courses = []
    for c in courses:
        cleaned_courses.append({
            "branch_code": clean_string(c.get("branch_code")).upper(),
            "branch_name": clean_string(c.get("branch_name")),
            "approved_intake": clean_integer(c.get("approved_intake")) or 0,
            "year_started": clean_integer(c.get("year_started")),
            "accredited": clean_boolean(c.get("accredited")),
            "accredited_valid_upto": clean_string(c.get("accredited_valid_upto"))
        })
        
    # 4. Clean Table 4 (Hostel and Transport details)
    # Helper to clean hostel columns
    def get_hostel_field(label_keys, idx):
        # idx: 0 = Boys, 1 = Girls
        for k, vals in t4.items():
            k_lower = k.lower()
            if any(key in k_lower for key in label_keys):
                return vals[idx] if len(vals) > idx else ""
        return ""
        
    def get_hostel_common_field(label_keys):
        # General fields that span columns
        for k, vals in t4.items():
            k_lower = k.lower()
            if any(key in k_lower for key in label_keys):
                # Return the first non-empty value
                val = vals[0] if len(vals) > 0 and vals[0] is not None else ""
                if not val and len(vals) > 1:
                    val = vals[1]
                return val
        return ""

    boys_hostel = {
        "accommodation_available": clean_boolean(get_hostel_field(["accommodation"], 0)),
        "permanent_or_rental": clean_string(get_hostel_field(["permanent"], 0)),
        "mess_type": clean_string(get_hostel_field(["mess(veg/nv)", "type of mess"], 0)),
        "mess_bill": clean_integer(get_hostel_field(["mess bill"], 0)),
        "room_rent": clean_integer(get_hostel_field(["room rent"], 0)),
        "electricity_charges": clean_integer(get_hostel_field(["electricity"], 0))
    }
    
    girls_hostel = {
        "accommodation_available": clean_boolean(get_hostel_field(["accommodation"], 1)),
        "permanent_or_rental": clean_string(get_hostel_field(["permanent"], 1)),
        "mess_type": clean_string(get_hostel_field(["mess(veg/nv)", "type of mess"], 1)),
        "mess_bill": clean_integer(get_hostel_field(["mess bill"], 1)),
        "room_rent": clean_integer(get_hostel_field(["room rent"], 1)),
        "electricity_charges": clean_integer(get_hostel_field(["electricity"], 1))
    }
    
    caution_deposit = clean_integer(get_hostel_common_field(["caution deposit"]))
    establishment_charges = clean_integer(get_hostel_common_field(["establishment"]))
    admission_fee = clean_integer(get_hostel_common_field(["admission fee"]))
    
    transport_available = clean_boolean(get_hostel_common_field(["transport facilities"]))
    min_transport_charges = clean_integer(get_hostel_common_field(["min transport"]))
    max_transport_charges = clean_integer(get_hostel_common_field(["max transport"]))
    
    # 5. Build cleaned structure
    cleaned_college = {
        "physical_page": raw_college.get("physical_page"),
        "college_code": clean_string(raw_college.get("college_code")),
        "college_name": clean_string(raw_college.get("college_name")),
        "principal_name": principal,
        "address": address,
        "taluk": taluk,
        "district": district,
        "pincode": pincode,
        "contact": {
            "phone": phone,
            "email": email,
            "website": website,
            "anti_ragging_phone": anti_ragging_phone
        },
        "bank_details": {
            "bank_ac_no": bank_ac_no,
            "bank_name": bank_name,
            "dist_hq_distance_km": dist_hq_distance,
            "nearest_railway_station": railway_station,
            "railway_distance_km": railway_distance
        },
        "minority_status": minority_status,
        "autonomous_status": autonomous_status,
        "courses": cleaned_courses,
        "hostel": {
            "boys_hostel": boys_hostel,
            "girls_hostel": girls_hostel,
            "caution_deposit": caution_deposit,
            "establishment_charges": establishment_charges,
            "admission_fee": admission_fee
        },
        "transport": {
            "facilities_available": transport_available,
            "min_transport_charges": min_transport_charges,
            "max_transport_charges": max_transport_charges
        }
    }
    
    return cleaned_college
