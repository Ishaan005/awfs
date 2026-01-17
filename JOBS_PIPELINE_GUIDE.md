# Jobs Pipeline - Complete Guide

## Overview
You now have a complete job scraping and export pipeline:

1. **Scraper** (`scrape_single_job.py`) - Extracts jobs from Indeed, LinkedIn, Glassdoor
2. **Demo** (`prepare_jobs_export.py`) - Shows jobs ready for export
3. **Pipeline** (`google_sheets_pipeline.py`) - Exports jobs to Google Sheets
4. **Setup Guide** (`GOOGLE_SHEETS_SETUP.md`) - Instructions for Google integration

## Quick Start (3 Steps)

### Step 1: Scrape Some Jobs
```bash
python scrape_single_job.py --query "Software Engineer" --source indeed --save
python scrape_single_job.py --query "Backend Developer" --source indeed --save
python scrape_single_job.py --query "Full Stack Engineer" --source linkedin --save
```

### Step 2: Preview Jobs (Optional)
```bash
python prepare_jobs_export.py --stats --detailed
python prepare_jobs_export.py --export-csv  # Creates jobs_export.csv
```

### Step 3: Export to Google Sheets
```bash
# First time - follow setup guide
python google_sheets_pipeline.py --setup

# After setup - upload all jobs
python google_sheets_pipeline.py
```

## File Locations

Your saved jobs are stored in: `c:\Users\richa\awfs\`

Files created:
- `indeed_*.json` - Jobs from Indeed
- `linkedin_*.json` - Jobs from LinkedIn  
- `glassdoor_*.json` - Jobs from Glassdoor
- `jobs_export.csv` - CSV export (if you run export-csv)
- `credentials.json` - Google credentials (download from Google Cloud)

## Current Status

✅ **Scrapers Ready**: 2 jobs already scraped and saved
✅ **Data Format Valid**: Jobs loaded successfully
✅ **Export Ready**: Can be exported to Google Sheets anytime
⏳ **Google Setup Pending**: Needs Google Cloud credentials

### Existing Jobs
```
1. Backend Developer @ High Output Ventures (Remote)
   - Posted: 2026-01-17
   - Source: Indeed
   
2. Community Colorectal clinical nurse @ Ceannaire Medical Ltd (Dublin)
   - Salary: €50,000–€80,000 a year
   - Posted: 2026-01-17
   - Source: Indeed
```

## Command Reference

### Scraping Commands

**Scrape a single job:**
```bash
python scrape_single_job.py --query "JOB_TITLE" --source indeed
python scrape_single_job.py --query "JOB_TITLE" --source linkedin
python scrape_single_job.py --query "JOB_TITLE" --source glassdoor
```

**Scrape and save:**
```bash
python scrape_single_job.py --query "JOB_TITLE" --source indeed --save
```

**Scrape with location:**
```bash
python scrape_single_job.py --query "JOB_TITLE" --location "City, Country" --source indeed --save
```

### Preview Commands

**Show all jobs in table format:**
```bash
python prepare_jobs_export.py
```

**Show detailed information:**
```bash
python prepare_jobs_export.py --detailed
```

**Show statistics:**
```bash
python prepare_jobs_export.py --stats
```

**Export to CSV:**
```bash
python prepare_jobs_export.py --export-csv
```

**All options together:**
```bash
python prepare_jobs_export.py --stats --detailed --export-csv
```

### Google Sheets Commands

**Show setup instructions:**
```bash
python google_sheets_pipeline.py --setup
```

**Upload to Google Sheet:**
```bash
python google_sheets_pipeline.py
```

**Create a new Google Sheet (API creates it):**
```bash
python google_sheets_pipeline.py --create-sheet
```

**Upload to specific sheet ID:**
```bash
python google_sheets_pipeline.py --spreadsheet-id "YOUR_SHEET_ID"
```

**Use specific credentials file:**
```bash
python google_sheets_pipeline.py --credentials "path/to/credentials.json"
```

## Complete Workflow Example

```bash
# 1. Scrape multiple job postings
python scrape_single_job.py --query "Backend Developer" --source indeed --save
python scrape_single_job.py --query "Frontend Developer" --source indeed --save
python scrape_single_job.py --query "DevOps Engineer" --source linkedin --save

# 2. Preview all jobs
python prepare_jobs_export.py --stats --detailed

# 3. Export to CSV for local analysis
python prepare_jobs_export.py --export-csv

# 4. Upload to Google Sheet
python google_sheets_pipeline.py
```

## Features

### Scraper Features
- ✅ Search multiple job platforms (Indeed, LinkedIn, Glassdoor)
- ✅ Extract full job details (title, company, location, salary, description, etc.)
- ✅ Save jobs to JSON with automatic naming
- ✅ Display formatted job information
- ✅ Support location filtering
- ✅ Handle browser-based scraping with retries

### Pipeline Features
- ✅ Read all saved job JSON files automatically
- ✅ Format data for Google Sheets
- ✅ Upload to existing Google Sheet
- ✅ Create new Google Sheet if needed
- ✅ Auto-resize columns
- ✅ Support multiple data sources

### Preview Features
- ✅ Display jobs in formatted table
- ✅ Show detailed job information
- ✅ Generate statistics by source/type/company
- ✅ Export to CSV format

## Setup Prerequisites

### Required
- Python 3.10+ (you have 3.14 ✅)
- Chrome/Chromium browser (browser-use requirement)
- .env file with API keys (already have ✅)

### For Google Sheets Integration
- Google Account
- Google Cloud Project
- Service Account with JSON credentials
- Google Sheet created and shared

## Troubleshooting

### Jobs not saving?
Check that you're using the `--save` flag:
```bash
python scrape_single_job.py --query "Engineer" --source indeed --save
#                                                                    ^^^^
# Without --save, jobs only print to console
```

### Can't find saved jobs?
List all JSON files:
```bash
Get-ChildItem *.json
```

### Google Sheets errors?
1. Check credentials.json exists in `c:\Users\richa\awfs`
2. Verify Google Sheet is shared with service account email
3. Make sure GOOGLE_SHEET_ID is set in .env
4. See GOOGLE_SHEETS_SETUP.md for detailed troubleshooting

## Next Steps

### Immediate
- [ ] Set up Google Sheets API credentials
- [ ] Run `python google_sheets_pipeline.py --setup`
- [ ] Create Google Sheet and get ID
- [ ] Update .env with GOOGLE_SHEET_ID
- [ ] Run `python google_sheets_pipeline.py` to upload current jobs

### Short Term
- [ ] Scrape more jobs from different platforms
- [ ] Test filtering and searching in Google Sheet
- [ ] Export to CSV for analysis
- [ ] Share Google Sheet with team/others

### Long Term
- [ ] Automate daily scraping via Task Scheduler
- [ ] Create dashboard in Google Sheets with charts
- [ ] Add email notifications for matching jobs
- [ ] Build web dashboard with real-time updates
- [ ] Integrate with job tracking tools

## Tips & Best Practices

### Efficient Scraping
1. Use specific job titles to get relevant results
2. Scrape multiple locations/keywords for better coverage
3. Save jobs regularly with `--save` flag
4. Review scraped jobs before uploading

### Google Sheets Management
1. Use color-coding for different sources
2. Add filters for location, salary, company
3. Create separate sheets for different job types
4. Archive old jobs in separate sheet
5. Share with team members for feedback

### Data Quality
1. Jobs with null values are not a problem
2. Description is truncated to first 200 chars in Sheet
3. URL is a direct link to the actual job posting
4. Source indicates where job was scraped from
5. Scraped_at shows exact date and time

## File Structure
```
c:\Users\richa\awfs\
├── scrape_single_job.py           # Main scraper
├── prepare_jobs_export.py          # Preview tool
├── google_sheets_pipeline.py       # Google Sheets exporter
├── GOOGLE_SHEETS_SETUP.md          # Detailed setup guide
├── JOBS_PIPELINE_GUIDE.md          # This file
├── requirements.txt                # Python dependencies
├── credentials.json                # Google credentials (download)
├── .env                            # Configuration (GOOGLE_SHEET_ID)
├── indeed_*.json                   # Saved jobs from Indeed
├── linkedin_*.json                 # Saved jobs from LinkedIn
├── glassdoor_*.json                # Saved jobs from Glassdoor
└── jobs_export.csv                 # CSV export (generated)
```

## Support

If you encounter issues:
1. Check console output for error messages
2. Review the setup guide: GOOGLE_SHEETS_SETUP.md
3. Verify all files exist in correct locations
4. Make sure dependencies are installed: `pip install -r requirements.txt`
5. Check .env file has correct API keys

## Success Indicators

You'll know everything is working when:

✅ **Scraper**: Runs successfully and prints job details
✅ **Preview**: Shows your jobs in table format
✅ **Google Sheets**: Jobs appear in your Google Sheet automatically
✅ **Export**: CSV file is created with job data
✅ **Pipeline**: Can upload new jobs anytime

Once all these work, you have a complete job dashboard system!

---

**Last Updated**: January 17, 2026
**Status**: Production Ready (Google Sheets setup pending)
**Jobs in System**: 2
**Ready to Export**: YES ✅
