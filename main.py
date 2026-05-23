import os
import json
import sys
import argparse
from extraction.extract_pdf import extract_pdf_pipeline
from extraction.parse_references import run_references_pipeline
from extraction.parse_college import parse_college_page
from extraction.clean_data import clean_raw_college_data
from extraction.validators import validate_and_deduplicate

def setup_directories():
    """
    Initializes data, processed, output, and logs directories.
    """
    directories = [
        "data/raw/pages",
        "data/processed",
        "data/output",
        "logs"
    ]
    for d in directories:
        os.makedirs(d, exist_ok=True)
    print("Directory structure verified/created successfully.")

def run_parsing_pipeline(raw_pages_dir, processed_dir, output_file, logs_dir):
    """
    Executes parsing, reference cross-linking, data cleaning,
    integrity checks, duplicate detection, confidence scoring, and schema validation.
    """
    print("\nStarting Parsing, Cleaning, and Validation Phase...")
    
    # 1. Load reference maps
    dir_path = os.path.join(processed_dir, "college_directory.json")
    branch_path = os.path.join(processed_dir, "branch_master.json")
    
    if not (os.path.exists(dir_path) and os.path.exists(branch_path)):
        print("Error: Reference data (college_directory or branch_master) not found in data/processed/. Please run the full pipeline or parse references first.", file=sys.stderr)
        return False
        
    with open(dir_path, "r", encoding="utf-8") as f:
        directory_map = json.load(f)
    with open(branch_path, "r", encoding="utf-8") as f:
        branch_map = json.load(f)
        
    raw_colleges = []
    skipped_blank_templates = []
    skipped_other_pages = []
    
    # 2. Iterate and parse physical page caches (Page 48 to 527)
    for page_num in range(48, 528):
        page_file = os.path.join(raw_pages_dir, f"page_{page_num:03d}.json")
        if not os.path.exists(page_file):
            print(f"Warning: Page cache {page_file} not found. Skipping...", file=sys.stderr)
            continue
            
        with open(page_file, "r", encoding="utf-8") as f:
            page_data = json.load(f)
            
        parsed_block, err = parse_college_page(page_data, directory_map, branch_map)
        if parsed_block:
            raw_colleges.append(parsed_block)
        else:
            if "empty template" in str(err).lower():
                skipped_blank_templates.append({"physical_page": page_num, "reason": err})
            else:
                skipped_other_pages.append({"physical_page": page_num, "reason": err})
                
    print(f"Raw parsing finished: {len(raw_colleges)} college blocks parsed, {len(skipped_blank_templates)} empty template pages skipped.")
    
    # 3. Clean and normalize data
    print("Normalizing and cleaning college fields...")
    cleaned_colleges = []
    for raw_col in raw_colleges:
        cleaned_colleges.append(clean_raw_college_data(raw_col))
        
    # 4. Dataset Integrity, Duplicate Detection, Confidence Scoring, and Schema Validation
    print("Running validation, duplicate detection, and confidence scoring...")
    validated_colleges, summary, warnings, critical_errors, low_confidence = validate_and_deduplicate(cleaned_colleges)
    
    # Enrich summary with skipped pages stats
    summary["skipped_blank_templates_count"] = len(skipped_blank_templates)
    summary["skipped_other_pages_count"] = len(skipped_other_pages)
    
    # 5. Save final JSON datasets and logs
    print(f"Saving final dataset to '{output_file}'...")
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(validated_colleges, f, indent=2, ensure_ascii=False)
        
    # Save validation summary
    summary_path = os.path.join(logs_dir, "validation_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        
    # Save low confidence records
    low_conf_path = os.path.join(logs_dir, "low_confidence.json")
    with open(low_conf_path, "w", encoding="utf-8") as f:
        json.dump(low_confidence, f, indent=2, ensure_ascii=False)
        
    # Save skipped templates log
    skipped_path = os.path.join(logs_dir, "skipped_blank_templates.json")
    with open(skipped_path, "w", encoding="utf-8") as f:
        json.dump(skipped_blank_templates, f, indent=2, ensure_ascii=False)
        
    # Save warnings
    warnings_path = os.path.join(logs_dir, "warnings.txt")
    with open(warnings_path, "w", encoding="utf-8") as f:
        f.write("\n".join(warnings) + "\n")
        
    # Save critical errors
    errors_path = os.path.join(logs_dir, "errors.txt")
    with open(errors_path, "w", encoding="utf-8") as f:
        f.write("\n".join(critical_errors) + "\n")
        
    # 6. Output Execution Statistics Summary
    print("\n" + "="*50)
    print("TNEA PDF EXTRACTION PIPELINE EXECUTION SUMMARY")
    print("="*50)
    print(f"Total physical pages processed:          {527-48+1} (pages 48-527)")
    print(f"Successfully extracted active colleges:  {summary['total_colleges_output']}")
    print(f"Skipped blank college templates:          {summary['skipped_blank_templates_count']}")
    print(f"Skipped non-college/other pages:        {summary['skipped_other_pages_count']}")
    print("\nConfidence Brackets:")
    print(f"  Excellent (0.90 - 1.00):               {summary['confidence_brackets']['excellent']}")
    print(f"  Good (0.75 - 0.89):                    {summary['confidence_brackets']['good']}")
    print(f"  Needs Review (0.50 - 0.74):            {summary['confidence_brackets']['needs_review']}")
    print(f"  Low Reliability (< 0.50):              {summary['confidence_brackets']['low']}")
    print(f"  (Low reliability details saved in 'logs/low_confidence.json')")
    
    print("\nDuplicate Detection Summary:")
    print(f"  Duplicate college codes (CRITICAL):     {summary['duplicate_counts']['duplicate_college_codes']}")
    print(f"  Duplicate college names (WARNING):      {summary['duplicate_counts']['duplicate_college_names']}")
    print(f"  Duplicate course rows (WARNING):        {summary['duplicate_counts']['duplicate_course_rows']}")
    
    print("\nIntegrity & Error Summary:")
    print(f"  Critical validation errors raised:     {summary['critical_errors_count']}")
    print(f"  Warnings raised:                       {summary['warnings_count']}")
    print("  (All warnings saved to 'logs/warnings.txt')")
    print("  (All critical errors saved to 'logs/errors.txt')")
    print("="*50)
    
    return len(critical_errors) == 0

def main():
    parser = argparse.ArgumentParser(description="Orchestrator script for TNEA College PDF extraction pipeline.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--extract", action="store_true", help="Run raw PDF extraction and caching only")
    group.add_argument("--parse", action="store_true", help="Run parsing, cleaning, and validation on cached JSONs only")
    group.add_argument("--all", action="store_true", default=True, help="Run full pipeline (extraction, reference parsing, college parsing, cleaning, validation)")
    parser.add_argument("--pdf", default="Information_About_Colleges.pdf", help="Path to TNEA PDF booklet")
    parser.add_argument("--force", action="store_true", help="Force overwrite of existing raw page JSON caches")
    args = parser.parse_args()
    
    setup_directories()
    
    # Resolve absolute paths
    pdf_path = os.path.abspath(args.pdf)
    raw_pages_dir = os.path.abspath("data/raw/pages")
    processed_dir = os.path.abspath("data/processed")
    output_file = os.path.abspath("data/output/colleges.json")
    logs_dir = os.path.abspath("logs")
    
    success = True
    
    # Mode 1: Extraction only
    if args.extract:
        success = extract_pdf_pipeline(pdf_path, raw_pages_dir, force=args.force)
        
    # Mode 2: Parsing only
    elif args.parse:
        success = run_parsing_pipeline(raw_pages_dir, processed_dir, output_file, logs_dir)
        
    # Mode 3: Full pipeline (Default)
    elif args.all:
        print("Executing Full PDF-to-JSON Pipeline...")
        # 1. Raw PDF pages extraction
        extract_success = extract_pdf_pipeline(pdf_path, raw_pages_dir, force=args.force)
        if not extract_success:
            print("Error: Raw PDF page extraction phase failed. Aborting pipeline.", file=sys.stderr)
            sys.exit(1)
            
        # 2. Reference maps parsing
        ref_success = run_references_pipeline(raw_pages_dir, processed_dir)
        if not ref_success:
            print("Error: Reference parsing phase failed. Aborting pipeline.", file=sys.stderr)
            sys.exit(1)
            
        # 3. Main college parsing, cleaning, validation, and duplicates checks
        success = run_parsing_pipeline(raw_pages_dir, processed_dir, output_file, logs_dir)
        
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
