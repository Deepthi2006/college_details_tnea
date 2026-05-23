import os
import json
import pdfplumber
import sys

def extract_page_raw(pdf_path, page_idx, output_path):
    """
    Extracts text and tables from a single page of a PDF and saves to JSON.
    """
    try:
        with pdfplumber.open(pdf_path) as pdf:
            if page_idx < 0 or page_idx >= len(pdf.pages):
                return False, f"Page index {page_idx} out of range"
                
            page = pdf.pages[page_idx]
            text = page.extract_text() or ""
            tables = page.extract_tables() or []
            
            # Format output
            page_data = {
                "physical_page_num": page_idx + 1,
                "text": text,
                "tables": tables
            }
            
            # Write to output file
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(page_data, f, indent=2, ensure_ascii=False)
                
            return True, None
    except Exception as e:
        return False, str(e)

def extract_pdf_pipeline(pdf_path, output_dir, force=False):
    """
    Extracts all pages from the PDF and writes them to page JSON caches.
    """
    if not os.path.exists(pdf_path):
        print(f"Error: PDF file '{pdf_path}' not found.", file=sys.stderr)
        return False
        
    print(f"Opening PDF: {pdf_path}")
    try:
        with pdfplumber.open(pdf_path) as pdf:
            total_pages = len(pdf.pages)
            print(f"Total pages to extract: {total_pages}")
    except Exception as e:
        print(f"Error opening PDF: {e}", file=sys.stderr)
        return False
        
    os.makedirs(output_dir, exist_ok=True)
    
    success_count = 0
    skipped_count = 0
    fail_count = 0
    
    for idx in range(total_pages):
        page_num = idx + 1
        page_file_name = f"page_{page_num:03d}.json"
        page_file_path = os.path.join(output_dir, page_file_name)
        
        # Skip if already exists and force is False
        if os.path.exists(page_file_path) and not force:
            skipped_count += 1
            if page_num % 50 == 0 or page_num == total_pages:
                print(f"Progress: Processed {page_num}/{total_pages} pages (Skipped existing)...")
            continue
            
        # Extract page
        success, err = extract_page_raw(pdf_path, idx, page_file_path)
        if success:
            success_count += 1
        else:
            fail_count += 1
            print(f"Error on Page {page_num}: {err}", file=sys.stderr)
            
        if page_num % 20 == 0 or page_num == total_pages:
            print(f"Progress: Processed {page_num}/{total_pages} pages...")
            
    print("\nExtraction Phase Complete:")
    print(f"  Successfully extracted: {success_count} pages")
    print(f"  Skipped (already cached): {skipped_count} pages")
    print(f"  Failed: {fail_count} pages")
    
    return fail_count == 0

if __name__ == "__main__":
    # Standard paths for local running
    import argparse
    parser = argparse.ArgumentParser(description="Extract pages of PDF to raw JSON files.")
    parser.add_argument("--pdf", default="data/raw/Information_About_Colleges.pdf", help="Path to raw PDF")
    parser.add_argument("--outdir", default="data/raw/pages", help="Directory to save page JSONs")
    parser.add_argument("--force", action="store_true", help="Force overwrite of existing caches")
    args = parser.parse_args()
    
    # Map paths
    pdf_path = os.path.abspath(args.pdf)
    output_dir = os.path.abspath(args.outdir)
    
    success = extract_pdf_pipeline(pdf_path, output_dir, force=args.force)
    sys.exit(0 if success else 1)
