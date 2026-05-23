# TNEA College PDF to Structured JSON Extraction Pipeline

A production-grade, highly reliable ETL pipeline written in Python 3.10+ to parse TNEA (Tamil Nadu Engineering Admissions) college information booklet PDFs, extract structured metadata, clean/normalize fields, perform duplicate detection, calculate parse confidence scores, and validate output datasets against strict Pydantic schemas.

## Project Architecture & Workflow

The pipeline utilizes a modular, two-phase cached ETL design to separate slow raw PDF reading from fast data transformation and validation:

```
PDF (Information_About_Colleges.pdf)
 │
 ├── Phase 1: Raw Extraction (extract_pdf.py) -> data/raw/pages/*.json
 │
 ├── Phase 2: References Parsing (parse_references.py) -> data/processed/*.json
 │
 ├── Phase 3: College Block Parser (parse_college.py) -> In-Memory Raw Blocks
 │
 ├── Phase 4: Data Cleaning & Normalization (clean_data.py) -> Sanitized Structures
 │
 └── Phase 5: Pydantic Validation & Integrity Layer (validators.py) -> Canonical colleges.json + Logs
```

## Folder Structure

```
d:\tnea/
│
├── data/
│   ├── raw/                 # PDF and raw page-by-page JSON caches
│   │   └── pages/           # page_001.json ... page_533.json
│   ├── processed/           # Parsed directory lists & master reference data
│   └── output/              # Final validated canonical colleges.json
│
├── extraction/              # Modular pipeline logic
│   ├── __init__.py
│   ├── extract_pdf.py       # Phase 1: PDF to raw JSON pages
│   ├── parse_references.py  # Phase 2: Parse college directory & branch master
│   ├── parse_college.py     # Phase 3: Extract structured fields from college pages
│   ├── clean_data.py        # Phase 4: Clean and normalize data strings
│   └── validators.py        # Phase 5: Pydantic schemas, duplicate checks, confidence scoring
│
├── logs/                    # Execution logs, validation warnings, duplicate reports
│   ├── errors.txt           # Critical schema/parsing errors
│   ├── warnings.txt         # Duplicate course rows or college name warning logs
│   ├── validation_summary.json # Summary JSON metrics of execution run
│   └── low_confidence.json  # College records scoring < 0.50 in confidence
│
├── tests/                   # Pytest test suite for cleaning, validation, and duplicates
│
├── main.py                  # CLI Coordinator orchestrator
├── requirements.txt         # Project requirements
└── README.md                # This document
```

## Setup & Installation

1. **Prerequisites**: Python 3.10+ installed.
2. **Setup Virtual Environment**:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   ```
3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Pipeline

You can run individual phases or the entire workflow using `main.py`:

- **Run Full Pipeline** (Extracts raw PDF pages if not already cached, parses directory, parses college details, cleans, validates, and outputs):
  ```bash
  python main.py --all --pdf Information_About_Colleges.pdf
  ```
- **Force Raw Re-Extraction** (Overwrites cached page JSONs):
  ```bash
  python main.py --all --pdf Information_About_Colleges.pdf --force
  ```
- **Run Transformation/Validation Only** (Instantly parses and validates from cached raw pages; useful for testing parsing rule updates):
  ```bash
  python main.py --parse
  ```
- **Run Raw PDF Extraction Only**:
  ```bash
  python main.py --extract --pdf Information_About_Colleges.pdf
  ```

## Running Tests

Run the test suite using `pytest`:
```bash
python -m pytest
```

## Pipeline Execution Summary (Latest Run)

```
==================================================
TNEA PDF EXTRACTION PIPELINE EXECUTION SUMMARY
==================================================
Total physical pages processed:          480 (pages 48-527)
Successfully extracted active colleges:  467
Skipped blank college templates:          2
Skipped non-college/other pages:        11

Confidence Brackets:
  Excellent (0.90 - 1.00):               459
  Good (0.75 - 0.89):                    5
  Needs Review (0.50 - 0.74):            3
  Low Reliability (< 0.50):              0

Duplicate Detection Summary:
  Duplicate college codes (CRITICAL):     0
  Duplicate college names (WARNING):      0
  Duplicate course rows (WARNING):        3

Integrity & Error Summary:
  Critical validation errors raised:     0
  Warnings raised:                       3
==================================================
```

## JSON Schema Structure (`data/output/colleges.json`)

The output is a structured JSON array where each college has the following schema:
```json
{
  "physical_page": 48,
  "college_code": "0001",
  "college_name": "University Departments of Anna University, Chennai - CEG Campus, Sardar Patel Road, Guindy, Chennai 600 025",
  "principal_name": "Dr. L. SUGANTHI",
  "address": "SARDAR PATEL ROAD, GUINDY, CHENNAI - 600 025.",
  "taluk": "MAMBALAM / GUINDY",
  "district": "Chennai",
  "pincode": "600025",
  "contact": {
    "phone": "4422358491",
    "email": "deanceg@annauniv.edu",
    "website": "http://ceg.annauniv.edu",
    "anti_ragging_phone": ""
  },
  "bank_details": {
    "bank_ac_no": "0",
    "bank_name": "NIL",
    "dist_hq_distance_km": 10,
    "nearest_railway_station": "KASTHURIBAI NAGAR / GUINDY",
    "railway_distance_km": 3
  },
  "minority_status": false,
  "autonomous_status": true,
  "courses": [
    {
      "branch_code": "BY",
      "branch_name": "Bio- Medical Engineering (SS)",
      "approved_intake": 60,
      "year_started": 2008,
      "accredited": false,
      "accredited_valid_upto": "-"
    }
  ],
  "hostel": {
    "boys_hostel": {
      "accommodation_available": true,
      "permanent_or_rental": "Permanent",
      "mess_type": "Both",
      "mess_bill": 2500,
      "room_rent": 600,
      "electricity_charges": 1120
    },
    "girls_hostel": {
      "accommodation_available": true,
      "permanent_or_rental": "Permanent",
      "mess_type": "Both",
      "mess_bill": 2500,
      "room_rent": 600,
      "electricity_charges": 1120
    },
    "caution_deposit": 4500,
    "establishment_charges": 15500,
    "admission_fee": 600
  },
  "transport": {
    "facilities_available": false,
    "min_transport_charges": null,
    "max_transport_charges": null
  },
  "parse_confidence": 1.0
}
```
