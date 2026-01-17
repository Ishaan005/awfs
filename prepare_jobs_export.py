"""
Demo: Prepare job data for Google Sheets export
Shows what data will be exported without needing API setup
"""

import json
import os
import glob
from datetime import datetime
from typing import List, Dict, Any


def load_job_files(directory: str = ".") -> List[Dict[str, Any]]:
    """Load all job JSON files from directory."""
    jobs = []
    
    # Look for job files matching pattern: {source}_{title}_{timestamp}.json
    patterns = [
        os.path.join(directory, "indeed_*.json"),
        os.path.join(directory, "linkedin_*.json"),
        os.path.join(directory, "glassdoor_*.json"),
    ]
    
    for pattern in patterns:
        for filepath in glob.glob(pattern):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    job = json.load(f)
                    job['_source_file'] = os.path.basename(filepath)
                    jobs.append(job)
                    print(f"[OK] Loaded: {os.path.basename(filepath)}")
            except Exception as e:
                print(f"[ERROR] Failed to load {filepath}: {e}")
    
    return jobs


def display_jobs_table(jobs: List[Dict[str, Any]]):
    """Display jobs in a formatted table."""
    if not jobs:
        print("[WARNING] No jobs found")
        return
    
    print("\n" + "="*120)
    print("JOBS READY FOR GOOGLE SHEETS EXPORT")
    print("="*120)
    
    # Header
    print(f"{'#':<3} {'Source':<10} {'Title':<30} {'Company':<25} {'Location':<30}")
    print("-"*120)
    
    # Data rows
    for i, job in enumerate(jobs, 1):
        title = (job.get('title', '')[:27] + '...') if len(job.get('title', '')) > 30 else job.get('title', '')
        company = (job.get('company', '')[:22] + '...') if len(job.get('company', '')) > 25 else job.get('company', '')
        location = (job.get('location', '')[:27] + '...') if len(job.get('location', '')) > 30 else job.get('location', '')
        
        print(f"{i:<3} {job.get('source', ''):<10} {title:<30} {company:<25} {location:<30}")
    
    print("="*120 + "\n")


def display_detailed_jobs(jobs: List[Dict[str, Any]]):
    """Display full job details."""
    for i, job in enumerate(jobs, 1):
        print(f"\n[JOB {i}] {job.get('title', 'Unknown')}")
        print("-" * 80)
        print(f"Company:     {job.get('company', 'N/A')}")
        print(f"Location:    {job.get('location', 'N/A')}")
        print(f"Job Type:    {job.get('job_type', 'N/A')}")
        print(f"Salary:      {job.get('salary', 'Not specified')}")
        print(f"Posted:      {job.get('posted_date', 'N/A')}")
        print(f"URL:         {job.get('url', 'N/A')}")
        print(f"Source:      {job.get('source', 'N/A')}")
        print(f"Scraped:     {job.get('scraped_at', 'N/A')}")
        print(f"File:        {job.get('_source_file', 'N/A')}")
        
        # Show description preview
        desc = job.get('description', '')
        if desc:
            preview = (desc[:150] + '...') if len(desc) > 150 else desc
            print(f"\nDescription Preview:")
            print(f"{preview}\n")


def create_csv_export(jobs: List[Dict[str, Any]], filename: str = "jobs_export.csv"):
    """Export jobs to CSV format."""
    import csv
    
    if not jobs:
        print("[WARNING] No jobs to export")
        return
    
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'source', 'title', 'company', 'location', 'salary',
                'job_type', 'posted_date', 'url', 'description',
                'scraped_at', 'file'
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            
            writer.writeheader()
            for job in jobs:
                row = {
                    'source': job.get('source', ''),
                    'title': job.get('title', ''),
                    'company': job.get('company', ''),
                    'location': job.get('location', ''),
                    'salary': job.get('salary', ''),
                    'job_type': job.get('job_type', ''),
                    'posted_date': job.get('posted_date', ''),
                    'url': job.get('url', ''),
                    'description': job.get('description', '')[:200],  # First 200 chars
                    'scraped_at': job.get('scraped_at', ''),
                    'file': job.get('_source_file', '')
                }
                writer.writerow(row)
        
        print(f"[OK] Exported to: {filename}")
    except Exception as e:
        print(f"[ERROR] Failed to export CSV: {e}")


def print_stats(jobs: List[Dict[str, Any]]):
    """Print statistics about loaded jobs."""
    print("\n" + "="*80)
    print("JOB STATISTICS")
    print("="*80)
    print(f"Total Jobs: {len(jobs)}")
    
    # Group by source
    sources = {}
    for job in jobs:
        source = job.get('source', 'unknown')
        sources[source] = sources.get(source, 0) + 1
    
    print("\nJobs by Source:")
    for source, count in sorted(sources.items()):
        print(f"  {source}: {count}")
    
    # Group by job type
    job_types = {}
    for job in jobs:
        jt = job.get('job_type', 'unknown') or 'Not specified'
        job_types[jt] = job_types.get(jt, 0) + 1
    
    print("\nJobs by Type:")
    for jt, count in sorted(job_types.items(), key=lambda x: x[1], reverse=True):
        print(f"  {jt}: {count}")
    
    # Group by company (top 5)
    companies = {}
    for job in jobs:
        co = job.get('company', 'unknown')
        companies[co] = companies.get(co, 0) + 1
    
    print("\nTop 5 Companies:")
    for company, count in sorted(companies.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"  {company}: {count} jobs")
    
    print("="*80 + "\n")


def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Prepare jobs for Google Sheets export")
    parser.add_argument("--directory", default=".", help="Directory with job files")
    parser.add_argument("--detailed", action="store_true", help="Show full job details")
    parser.add_argument("--export-csv", action="store_true", help="Export to CSV file")
    parser.add_argument("--stats", action="store_true", help="Show job statistics")
    
    args = parser.parse_args()
    
    # Load jobs
    print(f"\n[START] Loading job files from: {args.directory}\n")
    jobs = load_job_files(args.directory)
    
    if not jobs:
        print("[WARNING] No job files found")
        print("\nTry running:")
        print("  python scrape_single_job.py --query 'Software Engineer' --source indeed --save")
        return
    
    # Display summary table
    display_jobs_table(jobs)
    
    # Show statistics if requested
    if args.stats:
        print_stats(jobs)
    
    # Show detailed information if requested
    if args.detailed:
        display_detailed_jobs(jobs)
    
    # Export to CSV if requested
    if args.export_csv:
        create_csv_export(jobs)
    
    # Show Google Sheets info
    print("[INFO] To export to Google Sheets:")
    print("  1. Follow setup guide: GOOGLE_SHEETS_SETUP.md")
    print("  2. Run: python google_sheets_pipeline.py")
    print("  3. Your jobs will appear in the Google Sheet automatically\n")


if __name__ == "__main__":
    main()
