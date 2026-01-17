"""
Google Sheets Pipeline - Export scraped jobs to Google Sheets
Reads all saved job JSON files and syncs to a Google Sheet
"""

import json
import os
import glob
from datetime import datetime
from typing import List, Dict, Any, Optional

try:
    from google.auth.transport.requests import Request
    from google.oauth2.service_account import Credentials
    from google.sheets_api import build
    HAS_GOOGLE_SHEETS = True
except ImportError:
    HAS_GOOGLE_SHEETS = False
    print("Warning: Google Sheets API not installed")
    print("Install with: pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client")


class GoogleSheetsPipeline:
    """Export job data to Google Sheets."""
    
    def __init__(self, credentials_path: str = "credentials.json", 
                 spreadsheet_id: Optional[str] = None):
        """Initialize the pipeline.
        
        Args:
            credentials_path: Path to Google Service Account JSON credentials
            spreadsheet_id: ID of the Google Sheet (optional, will use env var if not provided)
        """
        self.credentials_path = credentials_path
        self.spreadsheet_id = spreadsheet_id or os.getenv('GOOGLE_SHEET_ID')
        self.service = None
        self.jobs_data = []
        
        if HAS_GOOGLE_SHEETS and os.path.exists(credentials_path):
            self._authenticate()
    
    def _authenticate(self):
        """Authenticate with Google Sheets API."""
        try:
            credentials = Credentials.from_service_account_file(
                self.credentials_path,
                scopes=['https://www.googleapis.com/auth/spreadsheets']
            )
            self.service = build('sheets', 'v4', credentials=credentials)
            print(f"[OK] Authenticated with Google Sheets API")
        except Exception as e:
            print(f"[ERROR] Failed to authenticate: {e}")
    
    def load_jobs_from_files(self, directory: str = ".") -> List[Dict[str, Any]]:
        """Load all job JSON files from directory.
        
        Args:
            directory: Directory to search for job files (default: current)
            
        Returns:
            List of job dictionaries
        """
        jobs = []
        pattern = os.path.join(directory, "indeed_*.json")
        
        for filepath in glob.glob(pattern):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    job = json.load(f)
                    job['_source_file'] = os.path.basename(filepath)
                    jobs.append(job)
                    print(f"[OK] Loaded: {os.path.basename(filepath)}")
            except Exception as e:
                print(f"[ERROR] Failed to load {filepath}: {e}")
        
        self.jobs_data = jobs
        return jobs
    
    def format_for_sheets(self) -> List[List[Any]]:
        """Format job data for Google Sheets rows.
        
        Returns:
            List of rows (each row is a list of values)
        """
        if not self.jobs_data:
            return []
        
        rows = []
        
        # Header row
        headers = [
            'Source', 'Job Title', 'Company', 'Location', 'Salary', 
            'Job Type', 'Posted Date', 'URL', 'Description', 
            'Scraped At', 'File'
        ]
        rows.append(headers)
        
        # Data rows
        for job in self.jobs_data:
            row = [
                job.get('source', ''),
                job.get('title', '')[:50],  # Truncate title
                job.get('company', ''),
                job.get('location', ''),
                job.get('salary', '') or 'Not specified',
                job.get('job_type', ''),
                job.get('posted_date', '') or 'Not specified',
                job.get('url', ''),
                job.get('description', '')[:200],  # First 200 chars
                job.get('scraped_at', ''),
                job.get('_source_file', '')
            ]
            rows.append(row)
        
        return rows
    
    def create_sheet(self, title: str = "Job Postings") -> str:
        """Create a new Google Sheet.
        
        Args:
            title: Name of the new spreadsheet
            
        Returns:
            Spreadsheet ID
        """
        if not self.service:
            print("[ERROR] Not authenticated with Google Sheets")
            return None
        
        try:
            request_body = {
                'properties': {
                    'title': f"{title} - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                }
            }
            response = self.service.spreadsheets().create(body=request_body).execute()
            sheet_id = response.get('spreadsheetId')
            print(f"[OK] Created spreadsheet: {sheet_id}")
            self.spreadsheet_id = sheet_id
            return sheet_id
        except Exception as e:
            print(f"[ERROR] Failed to create sheet: {e}")
            return None
    
    def update_sheet(self, sheet_name: str = "Jobs") -> bool:
        """Update (or create) sheet with job data.
        
        Args:
            sheet_name: Name of the sheet tab
            
        Returns:
            True if successful
        """
        if not self.service or not self.spreadsheet_id:
            print("[ERROR] Not authenticated or no spreadsheet ID")
            return False
        
        if not self.jobs_data:
            print("[WARNING] No job data to upload")
            return False
        
        try:
            # Format data for sheets
            values = self.format_for_sheets()
            
            # Update or create range
            range_name = f"'{sheet_name}'!A1"
            request_body = {
                'values': values
            }
            
            # First, try to clear existing data
            try:
                self.service.spreadsheets().values().clear(
                    spreadsheetId=self.spreadsheet_id,
                    range=range_name
                ).execute()
            except:
                pass  # Sheet might not exist yet
            
            # Update with new data
            response = self.service.spreadsheets().values().update(
                spreadsheetId=self.spreadsheet_id,
                range=range_name,
                valueInputOption='RAW',
                body=request_body
            ).execute()
            
            rows_updated = response.get('updatedRows', 0)
            print(f"[OK] Updated Google Sheet: {rows_updated} rows")
            
            # Auto-resize columns
            self._auto_resize_columns(sheet_name)
            
            return True
        except Exception as e:
            print(f"[ERROR] Failed to update sheet: {e}")
            return False
    
    def _auto_resize_columns(self, sheet_name: str):
        """Auto-resize columns to fit content."""
        try:
            # This requires getting the sheet ID, then using batchUpdate
            # For now, we'll skip this as it requires more complex API calls
            pass
        except Exception as e:
            print(f"[WARNING] Failed to auto-resize: {e}")
    
    def get_sheet_url(self) -> str:
        """Get the URL to access the Google Sheet."""
        if not self.spreadsheet_id:
            return None
        return f"https://docs.google.com/spreadsheets/d/{self.spreadsheet_id}"
    
    def print_summary(self):
        """Print pipeline summary."""
        print("\n" + "="*80)
        print("GOOGLE SHEETS PIPELINE SUMMARY")
        print("="*80)
        print(f"Jobs Loaded: {len(self.jobs_data)}")
        print(f"Spreadsheet ID: {self.spreadsheet_id}")
        print(f"Sheet URL: {self.get_sheet_url()}")
        print("="*80 + "\n")
        
        # Show job titles
        if self.jobs_data:
            print("Jobs to be uploaded:")
            for i, job in enumerate(self.jobs_data, 1):
                print(f"  {i}. {job.get('title', 'Unknown')} @ {job.get('company', 'Unknown')}")
            print()
    
    @staticmethod
    def create_manual_sheet():
        """Create a Google Sheet manually without API (returns info for user).
        
        Returns:
            Instructions for manual setup
        """
        instructions = """
MANUAL GOOGLE SHEETS SETUP:
==========================

1. Create a Google Sheet:
   - Go to https://sheets.google.com
   - Click "New" -> "Spreadsheet"
   - Name it: "Job Postings Dashboard"
   
2. Create Service Account (for API access):
   - Go to https://console.cloud.google.com
   - Create a new project or select existing
   - Enable "Google Sheets API"
   - Go to "Service Accounts" and create a new account
   - Create a JSON key and download it
   - Save as "credentials.json" in the awfs folder
   
3. Share the Sheet:
   - Open the Sheet you created
   - Get the Spreadsheet ID from the URL (long alphanumeric string)
   - Click "Share" and add the service account email (found in credentials.json)
   - Give "Editor" permissions
   
4. Set environment variable:
   - Open PowerShell
   - $env:GOOGLE_SHEET_ID = "YOUR_SHEET_ID_HERE"
   - Or add to .env file: GOOGLE_SHEET_ID=YOUR_SHEET_ID_HERE

5. Run the pipeline:
   - python google_sheets_pipeline.py --spreadsheet-id YOUR_SHEET_ID_HERE
"""
        print(instructions)


async def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Export jobs to Google Sheets")
    parser.add_argument("--directory", default=".", help="Directory with job files")
    parser.add_argument("--spreadsheet-id", default=None, help="Google Sheet ID")
    parser.add_argument("--credentials", default="credentials.json", help="Path to credentials.json")
    parser.add_argument("--create-sheet", action="store_true", help="Create a new Google Sheet")
    parser.add_argument("--setup", action="store_true", help="Show setup instructions")
    
    args = parser.parse_args()
    
    if args.setup:
        GoogleSheetsPipeline.create_manual_sheet()
        return
    
    # Initialize pipeline
    pipeline = GoogleSheetsPipeline(
        credentials_path=args.credentials,
        spreadsheet_id=args.spreadsheet_id
    )
    
    # Load jobs
    print(f"\n[START] Loading job files from: {args.directory}")
    jobs = pipeline.load_jobs_from_files(args.directory)
    
    if not jobs:
        print("[WARNING] No job files found")
        return
    
    # Create sheet if requested
    if args.create_sheet:
        pipeline.create_sheet()
    
    # Upload to Google Sheets
    if pipeline.service and pipeline.spreadsheet_id:
        print("\n[UPLOAD] Pushing to Google Sheets...")
        success = pipeline.update_sheet()
        
        if success:
            pipeline.print_summary()
            print(f"[SUCCESS] Jobs uploaded to: {pipeline.get_sheet_url()}")
        else:
            print("[ERROR] Failed to upload to Google Sheets")
    else:
        print("[INFO] Google Sheets API not configured")
        print("Run with --setup for instructions")
        GoogleSheetsPipeline.create_manual_sheet()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
