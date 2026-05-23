import json
import re
from typing import List, Optional
from pydantic import BaseModel, Field, EmailStr, HttpUrl, field_validator

# =====================================================================
# Pydantic Schemas
# =====================================================================

class ContactSchema(BaseModel):
    phone: str = Field(default="")
    email: str = Field(default="")
    website: str = Field(default="")
    anti_ragging_phone: str = Field(default="")

class BankSchema(BaseModel):
    bank_ac_no: str = Field(default="")
    bank_name: str = Field(default="")
    dist_hq_distance_km: Optional[int] = Field(default=None)
    nearest_railway_station: str = Field(default="")
    railway_distance_km: Optional[int] = Field(default=None)

class CourseSchema(BaseModel):
    branch_code: str = Field(..., min_length=2, max_length=2)
    branch_name: str = Field(default="")
    approved_intake: int = Field(default=0)
    year_started: Optional[int] = Field(default=None)
    accredited: bool = Field(default=False)
    accredited_valid_upto: str = Field(default="")

    @field_validator("branch_code")
    @classmethod
    def validate_branch_code(cls, v):
        if not v.isalpha():
            raise ValueError("Branch code must be alphabetical")
        return v.upper()

class HostelDetailsSchema(BaseModel):
    accommodation_available: bool = Field(default=False)
    permanent_or_rental: str = Field(default="")
    mess_type: str = Field(default="")
    mess_bill: Optional[int] = Field(default=None)
    room_rent: Optional[int] = Field(default=None)
    electricity_charges: Optional[int] = Field(default=None)

class HostelSchema(BaseModel):
    boys_hostel: HostelDetailsSchema
    girls_hostel: HostelDetailsSchema
    caution_deposit: Optional[int] = Field(default=None)
    establishment_charges: Optional[int] = Field(default=None)
    admission_fee: Optional[int] = Field(default=None)

class TransportSchema(BaseModel):
    facilities_available: bool = Field(default=False)
    min_transport_charges: Optional[int] = Field(default=None)
    max_transport_charges: Optional[int] = Field(default=None)

class CollegeSchema(BaseModel):
    physical_page: int
    college_code: str = Field(..., min_length=4, max_length=4)
    college_name: str = Field(..., min_length=1)
    principal_name: str = Field(default="")
    address: str = Field(default="")
    taluk: str = Field(default="")
    district: str = Field(default="")
    pincode: str = Field(default="")
    contact: ContactSchema
    bank_details: BankSchema
    minority_status: bool = Field(default=False)
    autonomous_status: bool = Field(default=False)
    courses: List[CourseSchema] = Field(default_factory=list)
    hostel: HostelSchema
    transport: TransportSchema
    parse_confidence: float = Field(default=1.00, ge=0.0, le=1.0)

    @field_validator("college_code")
    @classmethod
    def validate_college_code(cls, v):
        if not re.match(r'^\d{4}$', v):
            raise ValueError("College code must be exactly 4 digits")
        return v

    @field_validator("pincode")
    @classmethod
    def validate_pincode(cls, v):
        if v and not re.match(r'^\d{6}$', v):
            raise ValueError("Pincode must be exactly 6 digits if provided")
        return v

# =====================================================================
# Confidence Scoring Logic
# =====================================================================

def calculate_confidence(cleaned_college: dict) -> float:
    """
    Calculates parse confidence for a cleaned college record.
    Rule-based and deterministic scoring from 0.00 to 1.00.
    """
    score = 0.0
    
    # 1. Required Fields (Code, Name, District, Pincode) - Base score max 0.50
    has_code = bool(cleaned_college.get("college_code"))
    has_name = bool(cleaned_college.get("college_name"))
    has_district = bool(cleaned_college.get("district"))
    has_pincode = bool(cleaned_college.get("pincode"))
    
    if has_code: score += 0.20
    if has_name: score += 0.15
    if has_district: score += 0.10
    if has_pincode: score += 0.05
    
    # If the college code is missing, confidence is extremely low
    if not has_code:
        return 0.0
        
    # 2. Table 1: Principal Details parsed (+0.10)
    if cleaned_college.get("principal_name"):
        score += 0.10
        
    # 3. Table 2: Bank details parsed (+0.10)
    bank = cleaned_college.get("bank_details", {})
    if bank.get("bank_ac_no") and bank.get("bank_name"):
        score += 0.10
        
    # 4. Table 3: Courses parsed (+0.15)
    courses = cleaned_college.get("courses", [])
    if courses:
        score += 0.15
        
    # 5. Table 4: Hostel and Transport parsed (+0.15)
    hostel = cleaned_college.get("hostel", {})
    transport = cleaned_college.get("transport", {})
    
    # If caution deposit or boys/girls accommodation exists
    has_hostel_details = (
        hostel.get("caution_deposit") is not None or
        hostel.get("boys_hostel", {}).get("accommodation_available") or
        hostel.get("girls_hostel", {}).get("accommodation_available")
    )
    if has_hostel_details:
        score += 0.10
        
    if transport.get("facilities_available") is not None:
        score += 0.05
        
    # Deductions for optional but missing contact fields (up to 0.10)
    contact = cleaned_college.get("contact", {})
    deductions = 0.0
    if not contact.get("email"): deductions += 0.03
    if not contact.get("website"): deductions += 0.03
    if not contact.get("phone"): deductions += 0.04
    
    score = max(0.0, score - deductions)
    
    # Deductions for invalid railway station/distance validations
    station = bank.get("nearest_railway_station", "")
    distance = bank.get("railway_distance_km")
    if station and (station.isdigit() or not any(c.isalpha() for c in station)):
        score = max(0.0, score - 0.15)
    if distance is not None and isinstance(distance, str) and any(c.isalpha() for c in distance):
        score = max(0.0, score - 0.15)
    return round(score, 2)

# =====================================================================
# Integrity & Duplicate Detection Validation
# =====================================================================

def validate_and_deduplicate(cleaned_colleges: List[dict]) -> tuple:
    """
    Validates all colleges against Pydantic schemas, performs duplicate detection,
    and returns: (validated_colleges, validation_summary, warnings, critical_errors).
    """
    validated_colleges = []
    warnings = []
    critical_errors = []
    
    # Duplicate trackers
    seen_codes = {}  # code -> physical page
    seen_names = {}  # name -> physical page
    
    # Stats counter
    duplicate_college_codes_count = 0
    duplicate_college_names_count = 0
    duplicate_course_rows_count = 0
    
    confidence_brackets = {
        "excellent": 0,    # 0.90 - 1.00
        "good": 0,         # 0.75 - 0.89
        "needs_review": 0, # 0.50 - 0.74
        "low": 0           # < 0.50
    }
    
    low_confidence_records = []
    
    for idx, college_data in enumerate(cleaned_colleges):
        code = college_data.get("college_code")
        name = college_data.get("college_name")
        page = college_data.get("physical_page")
        
        # 1. College Code Duplicate Check (CRITICAL)
        if code in seen_codes:
            duplicate_college_codes_count += 1
            err_msg = f"CRITICAL DUPLICATE CODE: College code '{code}' on Physical Page {page} already exists on Physical Page {seen_codes[code]}!"
            critical_errors.append(err_msg)
            # Skip this duplicate college to preserve integrity
            continue
        seen_codes[code] = page
        
        # 2. College Name Duplicate Check (WARNING)
        if name in seen_names:
            duplicate_college_names_count += 1
            warn_msg = f"WARNING DUPLICATE NAME: College name '{name}' on Physical Page {page} matches college '{seen_names[name]}'!"
            warnings.append(warn_msg)
        seen_names[name] = page
        
        # 3. Course-level Duplicate Check inside this college (WARNING)
        courses = college_data.get("courses", [])
        seen_branch_codes = set()
        unique_courses = []
        
        for c in courses:
            branch = c.get("branch_code")
            if branch in seen_branch_codes:
                duplicate_course_rows_count += 1
                warn_msg = f"WARNING DUPLICATE COURSE: College {code} has duplicate course row '{branch}' on Physical Page {page}!"
                warnings.append(warn_msg)
                # Skip duplicate course rows
                continue
            seen_branch_codes.add(branch)
            unique_courses.append(c)
            
        college_data["courses"] = unique_courses
        
        # Check and log railway station warnings
        bank_details = college_data.get("bank_details", {})
        station = bank_details.get("nearest_railway_station", "")
        distance = bank_details.get("railway_distance_km")
        if station and (station.isdigit() or not any(c.isalpha() for c in station)):
            warn_msg = f"WARNING: College {code} on Physical Page {page} has invalid nearest_railway_station value '{station}' (must contain letters, not numeric-only)."
            warnings.append(warn_msg)
        if distance is not None and isinstance(distance, str) and any(c.isalpha() for c in distance):
            warn_msg = f"WARNING: College {code} on Physical Page {page} has invalid railway_distance_km value '{distance}' (must not contain text station names)."
            warnings.append(warn_msg)
            
        # 4. Parse Confidence Scoring
        conf_score = calculate_confidence(college_data)
        college_data["parse_confidence"] = conf_score
        
        # Coerce invalid distance to None so schema validation passes
        if distance is not None and isinstance(distance, str) and any(c.isalpha() for c in distance):
            bank_details["railway_distance_km"] = None
        
        # Categorize confidence
        if conf_score >= 0.90:
            confidence_brackets["excellent"] += 1
        elif conf_score >= 0.75:
            confidence_brackets["good"] += 1
        elif conf_score >= 0.50:
            confidence_brackets["needs_review"] += 1
        else:
            confidence_brackets["low"] += 1
            low_confidence_records.append({
                "college_code": code,
                "college_name": name,
                "physical_page": page,
                "confidence_score": conf_score
            })
            
        # 5. Schema Validation
        try:
            validated_obj = CollegeSchema(**college_data)
            validated_colleges.append(validated_obj.model_dump())
        except Exception as e:
            err_msg = f"SCHEMA VALIDATION ERROR: College {code} on Physical Page {page} failed schema validation: {e}"
            critical_errors.append(err_msg)
            
    # Compile validation stats
    validation_summary = {
        "total_colleges_input": len(cleaned_colleges),
        "total_colleges_output": len(validated_colleges),
        "duplicate_counts": {
            "duplicate_college_codes": duplicate_college_codes_count,
            "duplicate_college_names": duplicate_college_names_count,
            "duplicate_course_rows": duplicate_course_rows_count
        },
        "confidence_brackets": confidence_brackets,
        "critical_errors_count": len(critical_errors),
        "warnings_count": len(warnings)
    }
    
    return validated_colleges, validation_summary, warnings, critical_errors, low_confidence_records
