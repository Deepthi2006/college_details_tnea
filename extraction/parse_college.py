import re
import sys

def parse_college_page(page_data, directory_map, branch_map):
    """
    Parses a single college page JSON and returns structured raw data.
    If the page is empty/template, returns None.
    """
    text = page_data.get("text", "")
    tables = page_data.get("tables", [])
    physical_page_num = page_data.get("physical_page_num")
    
    # 1. Determine college code from the page text
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if not lines:
        return None, "Empty text on page"
        
    # Search for college code
    college_code = None
    first_line = lines[0]
    
    # Standard check: "XXXX College Name"
    match = re.match(r'^(\d{4})\b', first_line)
    if match:
        college_code = match.group(1)
    else:
        # Check first 3 lines
        for line in lines[:3]:
            m = re.match(r'^(\d{4})\b', line)
            if m:
                college_code = m.group(1)
                break
                
        # If still not found, check for any 4-digit code that is in our directory_map in first 2 lines
        if not college_code:
            for line in lines[:2]:
                for word in re.findall(r'\b\d{4}\b', line):
                    if word in directory_map:
                        college_code = word
                        break
                if college_code:
                    break
                    
    if not college_code:
        return None, f"Could not determine college code from lines: {lines[:3]}"
        
    # Check if the page is an empty template
    # Empty templates usually have tables with empty values
    is_empty_template = True
    if tables and len(tables) >= 2:
        # Table 1: Principal/Dean row. Check if Name of Principal is empty
        t1 = tables[0]
        for row in t1:
            if len(row) >= 2 and "principal" in str(row[0]).lower():
                val = str(row[1] or "").strip()
                if val:
                    is_empty_template = False
                    break
                    
    if is_empty_template:
        return None, f"Empty template page for college code {college_code}"
        
    # 2. Extract Table 1 (Contact details)
    t1_data = {}
    if len(tables) >= 1:
        t1 = tables[0]
        for row in t1:
            if len(row) < 2:
                continue
            key = str(row[0] or "").replace('\n', ' ').strip()
            val = str(row[1] or "").strip()
            t1_data[key] = val
            
    # 3. Extract Table 2 (Bank / Connectivity details)
    t2_data = {}
    if len(tables) >= 2:
        t2 = tables[1]
        for row in t2:
            if len(row) < 2:
                continue
            key = str(row[0] or "").replace('\n', ' ').strip()
            val = str(row[1] or "").strip()
            t2_data[key] = val
            
    # 4. Extract Table 3 (Courses List)
    # We find Table 3. In standard pages, Table 3 has course details, e.g. S.No, Branch Code, Intake, etc.
    # We look for a table that has branch codes in its rows
    t3 = []
    if len(tables) >= 3:
        # Table 3 is typically the 3rd table (index 2)
        # Note: on architectural pages or pages with very few courses, Table 3 dimensions might be smaller.
        # Let's inspect rows
        candidate_table = tables[2]
        # In some pages, if Table 3 and Table 4 are merged, candidate_table might be different.
        # But we assume the 3rd table in the page tables list is the Course table.
        # Let's verify and parse rows
        for row in candidate_table[1:]: # Skip header
            cleaned_row = [str(cell or "").strip() for cell in row]
            # Ensure row has at least 3 elements: S.No, Branch Code, Approved Intake
            if len(cleaned_row) >= 3:
                # S.No is cleaned_row[0], Code is cleaned_row[1], Intake is cleaned_row[2]
                branch_code = cleaned_row[1].upper()
                approved_intake = cleaned_row[2]
                
                # Check if branch code is valid 2-letter alphabetic string
                # Some rows might be headers or empty, we skip them
                if len(branch_code) == 2 and branch_code.isalpha():
                    # Year of starting, accredited status, valid upto
                    year_started = cleaned_row[3] if len(cleaned_row) > 3 else ""
                    accredited = cleaned_row[4] if len(cleaned_row) > 4 else ""
                    valid_upto = cleaned_row[5] if len(cleaned_row) > 5 else ""
                    
                    t3.append({
                        "branch_code": branch_code,
                        "branch_name": branch_map.get(branch_code, "UNKNOWN BRANCH"),
                        "approved_intake": approved_intake,
                        "year_started": year_started,
                        "accredited": accredited,
                        "accredited_valid_upto": valid_upto
                    })
                    
    # 5. Extract Table 4 (Hostel and Transport details)
    t4_data = {}
    if len(tables) >= 4:
        # Standard Table 4 is the 4th table (index 3)
        t4 = tables[3]
        
        # We parse the hostel fields based on their labels (typically rows 1 to 12)
        # Row 0: Headers (Hostel Facilities, Boys, Girls)
        # Row 1: Accommodation available for UG
        # Row 2: Permanent or Rental (P/R)
        # Row 3: Type of Mess (Veg/NV)
        # Row 4: Mess Bill
        # Row 5: Room Rent
        # Row 6: Electricity Charges
        # Row 7: Caution Deposit
        # Row 8: Establishment Charges
        # Row 9: Admission Fee
        # Row 10: Transport Facilities (Y/N)
        # Row 11: Min Transport Charges
        # Row 12: Max Transport Charges
        
        # We index Table 4 rows by their label (column 0) to handle layout shifts
        t4_rows = {}
        for row in t4:
            if not row:
                continue
            label = str(row[0] or "").replace('\n', ' ').strip()
            # Values are in index 1 and index 2
            val_boys = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
            val_girls = str(row[2]).strip() if len(row) > 2 and row[2] is not None else ""
            t4_rows[label] = (val_boys, val_girls)
            
        t4_data = t4_rows
        
    # Cross reference name from directory
    college_name = directory_map.get(college_code, {}).get("college_name_from_list", first_line)
    # If the first line starts with code, name is the rest of the line
    if college_name == first_line and match:
        college_name = first_line[len(college_code):].strip().lstrip(",").strip()
        
    # Compile raw data
    college_raw = {
        "physical_page": physical_page_num,
        "college_code": college_code,
        "college_name": college_name,
        "table1_raw": t1_data,
        "table2_raw": t2_data,
        "courses_raw": t3,
        "table4_raw": t4_data
    }
    
    return college_raw, None
