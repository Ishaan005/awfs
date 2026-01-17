# Google Sheets Pipeline Setup Guide

## What This Does
The `google_sheets_pipeline.py` script reads all your saved job JSON files and exports them to a Google Sheet, creating a live dashboard of job postings.

## Setup Steps

### Step 1: Create a Google Sheet
1. Go to https://sheets.google.com
2. Click the "+" icon to create a new spreadsheet
3. Name it: "Job Postings Dashboard" (or your preferred name)
4. Keep it open in your browser

### Step 2: Get Your Spreadsheet ID
The Spreadsheet ID is visible in the URL:
```
https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit#gid=0
```
Copy the long string between `/d/` and `/edit`

Example: `1a2B3c4D5e6F7g8H9i0J1k2L3m4N5o6P7q8R9s0T`

### Step 3: Create Google Service Account

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Click the project dropdown and select "New Project"
3. Name it "Job Dashboard" and click Create
4. Once created, select the new project
5. Go to "APIs & Services" > "Enable APIs and Services"
6. Search for "Google Sheets API" and click Enable
7. Go to "Service Accounts" from the left menu
8. Click "Create Service Account"
9. Fill in the details:
   - Service account name: `job-dashboard-service`
   - Click "Create and Continue"
10. Click "Create Key" > "JSON"
11. This downloads `credentials.json` - **Move this to your `c:\Users\richa\awfs` folder**

### Step 4: Share the Google Sheet with Service Account

1. Open `credentials.json` in a text editor (from your awfs folder)
2. Find the value of `"client_email"` (looks like `xyz@project.iam.gserviceaccount.com`)
3. Copy this email address
4. Go back to your Google Sheet
5. Click "Share" button
6. Paste the email address
7. Select "Editor" permissions
8. Click "Share" (no need to notify)

### Step 5: Configure Environment

Add your Spreadsheet ID to `.env` file in `c:\Users\richa\awfs`:

```bash
# Add this line to .env
GOOGLE_SHEET_ID=YOUR_SPREADSHEET_ID_HERE
```

Replace `YOUR_SPREADSHEET_ID_HERE` with the ID you copied in Step 2.

### Step 6: Install Dependencies

```bash
cd c:\Users\richa\awfs
pip install -r requirements.txt
```

Or specifically:
```bash
pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client
```

## Usage

### First Time - Full Setup
```bash
python google_sheets_pipeline.py --setup
```
This shows you the setup instructions.

### Upload All Jobs to Google Sheet
```bash
python google_sheets_pipeline.py
```

### Create a New Google Sheet (Script Creates It)
```bash
python google_sheets_pipeline.py --create-sheet --credentials credentials.json
```

### Upload Jobs to Specific Sheet
```bash
python google_sheets_pipeline.py --spreadsheet-id "YOUR_SHEET_ID" --directory "."
```

## What Gets Uploaded

Each job row includes:
- **Source**: indeed, linkedin, or glassdoor
- **Job Title**: The position title
- **Company**: Company name
- **Location**: Job location with work type
- **Salary**: Salary if available
- **Job Type**: Full-time, Contract, etc.
- **Posted Date**: When the job was posted
- **URL**: Direct link to job posting
- **Description**: First 200 characters of job description
- **Scraped At**: When the job was scraped
- **File**: Name of the source JSON file

## Troubleshooting

### "credentials.json not found"
Make sure you downloaded the JSON file from Google Cloud Console and placed it in `c:\Users\richa\awfs`

### "Invalid service account credentials"
- Check that `credentials.json` is valid JSON (open in VS Code)
- Verify the service account email has Editor access to your Google Sheet
- Try re-downloading the credentials file

### "Spreadsheet ID not found"
- Make sure you set `GOOGLE_SHEET_ID` in your `.env` file
- Or pass `--spreadsheet-id` when running the script

### "Permission denied" when updating sheet
- Make sure the service account email has been shared with the Google Sheet
- Check that it has "Editor" permissions (not "Viewer")

## Automating Updates

### Option 1: Batch Job and Pipeline Script

Create a file `run_full_pipeline.ps1`:
```powershell
# Run scraper to collect new jobs
python scrape_single_job.py --query "Backend Developer" --source indeed --save
python scrape_single_job.py --query "Full Stack Engineer" --source linkedin --save

# Upload all jobs to Google Sheet
python google_sheets_pipeline.py
```

Then run:
```bash
powershell .\run_full_pipeline.ps1
```

### Option 2: Scheduled Task (Windows Task Scheduler)
1. Open Task Scheduler
2. Create Basic Task
3. Set trigger: Daily at 9:00 AM
4. Set action: Run PowerShell script above
5. Click OK

## What's Next

Once you have your Google Sheet set up:

1. **Add Filtering**: Use Google Sheets' filter feature to sort by:
   - Job source
   - Location
   - Company
   - Job type

2. **Add Formatting**: 
   - Use conditional formatting to highlight new jobs
   - Color-code by source (Indeed, LinkedIn, Glassdoor)

3. **Expand Scraper**: 
   - Add more job sources
   - Search different keywords/locations
   - Schedule automatic scraping

4. **Build Dashboard**: 
   - Create a second sheet with pivot tables
   - Show jobs by location, company, or source
   - Track salary ranges

## Example: Complete Workflow

```bash
# 1. Scrape jobs from multiple sources
python scrape_single_job.py --query "Software Engineer" --source indeed --save
python scrape_single_job.py --query "Software Engineer" --source linkedin --save
python scrape_single_job.py --query "Software Engineer" --source glassdoor --save

# 2. Upload all jobs to Google Sheet
python google_sheets_pipeline.py

# 3. Go to your Google Sheet URL
# View/analyze all jobs in one place
# Share with team members
# Apply filters and create reports
```

## Questions?

If you encounter any issues:
1. Check the console output for error messages
2. Verify `credentials.json` exists and is valid
3. Confirm service account has Sheet Editor access
4. Make sure your Spreadsheet ID is correct in `.env`
