import os
import json
import re
import sys

def parse_college_directory(raw_pages_dir):
    """
    Parses physical pages 6 to 44 to extract the college directory mapping.
    Returns a dictionary of college_code -> directory details.
    """
    college_directory = {}
    
    # physical pages 6 to 44 correspond to filenames page_006.json to page_044.json
    for page_num in range(6, 45):
        page_file = os.path.join(raw_pages_dir, f"page_{page_num:03d}.json")
        if not os.path.exists(page_file):
            print(f"Warning: Cached file '{page_file}' not found. Cannot parse directory Part.", file=sys.stderr)
            continue
            
        with open(page_file, "r", encoding="utf-8") as f:
            page_data = json.load(f)
            
        tables = page_data.get("tables", [])
        for table in tables:
            if not table:
                continue
            for row in table:
                # We expect rows like: [S.No, Code, Name, BookletPage]
                cleaned_row = []
                for cell in row:
                    if cell is None:
                        cleaned_row.append("")
                    else:
                        cleaned_row.append(str(cell).strip())
                        
                # Ensure the row has at least 4 elements
                if len(cleaned_row) >= 4:
                    s_no = cleaned_row[0]
                    code = cleaned_row[1]
                    name = cleaned_row[2]
                    booklet_page = cleaned_row[3]
                else:
                    continue
                    
                # Clean code from whitespace
                code_clean = re.sub(r'\s+', '', code)
                
                # Check if code is exactly 4 digits
                if re.match(r'^\d{4}$', code_clean):
                    name_clean = re.sub(r'\s+', ' ', name).strip()
                    booklet_page_clean = re.sub(r'\s+', '', booklet_page).strip()
                    
                    # Store details, using the code number-wise list (Part 1, pages 6 to 25) as primary
                    # since Part 2 is just the same list sorted differently
                    if code_clean not in college_directory or page_num <= 25:
                        college_directory[code_clean] = {
                            "list_page_num": page_num,
                            "s_no": s_no,
                            "college_code": code_clean,
                            "college_name_from_list": name_clean,
                            "booklet_page_no": booklet_page_clean
                        }
                        
    return college_directory

def parse_branch_master(raw_pages_dir):
    """
    Parses physical pages 45 to 47 to extract the course branch codes and names.
    Returns a dictionary of branch_code -> branch_name.
    """
    branch_master = {}
    
    # physical pages 45 to 47 correspond to filenames page_045.json to page_047.json
    for page_num in range(45, 48):
        page_file = os.path.join(raw_pages_dir, f"page_{page_num:03d}.json")
        if not os.path.exists(page_file):
            print(f"Warning: Cached file '{page_file}' not found. Cannot parse branch codes.", file=sys.stderr)
            continue
            
        with open(page_file, "r", encoding="utf-8") as f:
            page_data = json.load(f)
            
        tables = page_data.get("tables", [])
        for table in tables:
            if not table:
                continue
            for row in table:
                if len(row) < 2:
                    continue
                code = str(row[0] or "").strip()
                name = str(row[1] or "").strip()
                
                # Skip header rows
                if "branch code" in code.lower() or "branch name" in name.lower() or not code:
                    continue
                    
                # Clean values
                code_clean = re.sub(r'\s+', '', code).upper()
                name_clean = re.sub(r'\s+', ' ', name).strip()
                
                # Code must be 2 characters (e.g. AD, CE, CS)
                if len(code_clean) == 2 and code_clean.isalpha():
                    branch_master[code_clean] = name_clean
                    
    return branch_master

def run_references_pipeline(raw_pages_dir, processed_dir):
    """
    Orchestrates reference data parsing and saves outputs to data/processed/.
    """
    os.makedirs(processed_dir, exist_ok=True)
    
    print("Parsing college directory list (Pages 6-44)...")
    directory = parse_college_directory(raw_pages_dir)
    print(f"Found {len(directory)} unique colleges in directory.")
    
    print("Parsing course branch codes list (Pages 45-47)...")
    branches = parse_branch_master(raw_pages_dir)
    print(f"Found {len(branches)} course branches in branch list.")
    
    # Write to files
    dir_path = os.path.join(processed_dir, "college_directory.json")
    with open(dir_path, "w", encoding="utf-8") as f:
        json.dump(directory, f, indent=2, ensure_ascii=False)
        
    branch_path = os.path.join(processed_dir, "branch_master.json")
    with open(branch_path, "w", encoding="utf-8") as f:
        json.dump(branches, f, indent=2, ensure_ascii=False)
        
    print(f"Reference parsing phase complete. Data saved to '{processed_dir}'.")
    return True

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Parse references (college directory and branches) from raw cached JSONs.")
    parser.add_argument("--rawdir", default="data/raw/pages", help="Directory containing raw JSON pages")
    parser.add_argument("--procdir", default="data/processed", help="Directory to save processed maps")
    args = parser.parse_args()
    
    success = run_references_pipeline(args.rawdir, args.procdir)
    sys.exit(0 if success else 1)
