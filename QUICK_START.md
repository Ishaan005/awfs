# QUICK START - Google Sheets Pipeline

## What You Now Have ✅

### 1. Job Scraper (`scrape_single_job.py`)
- ✅ Scrapes Indeed, LinkedIn, Glassdoor
- ✅ Saves jobs to JSON automatically
- ✅ Extracts: title, company, location, salary, description, URL, job type, etc.
- ✅ Currently has 2 saved jobs ready

### 2. Preview Tool (`prepare_jobs_export.py`)
- ✅ View all saved jobs
- ✅ Show statistics (by source, company, type)
- ✅ Export to CSV

### 3. Google Sheets Pipeline (`google_sheets_pipeline.py`)
- ✅ Uploads jobs to Google Sheet
- ✅ Formats data nicely
- ✅ Support for creating new sheets

## Setup (2 Steps)

### Step 1: Get Google Credentials (10 minutes)

Follow the detailed guide: `GOOGLE_SHEETS_SETUP.md`

Key steps:
1. Create Google Sheet at sheets.google.com
2. Create Service Account at console.cloud.google.com
3. Download credentials.json
4. Share Google Sheet with service account
5. Add GOOGLE_SHEET_ID to .env

**Copy this command to get started:**
```bash
python google_sheets_pipeline.py --setup
```

### Step 2: Install Google Libraries

```bash
pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client
```

Or use requirements.txt:
```bash
pip install -r requirements.txt
```

## Immediate Next Actions

### To See Your Current Jobs:
```bash
python prepare_jobs_export.py
```

### To Export to Google Sheets (once setup is done):
```bash
python google_sheets_pipeline.py
```

### To Scrape More Jobs:
```bash
python scrape_single_job.py --query "Your Job Title" --source indeed --save
```

## Current Status

```
📊 JOBS IN SYSTEM: 2
   - Backend Developer (Remote)
   - Community Colorectal clinical nurse (Dublin)

📁 FILES SAVED: 
   - indeed_Backend_Developer_20260117_143849.json
   - indeed_Community_Colorectal_clinical__20260117_144047.json

✅ SCRAPER: Ready & Working
✅ PREVIEW: Ready & Working
⏳ GOOGLE SHEETS: Ready (needs credentials)
```

## Visual Overview

```
Step 1: Scrape Jobs          Step 2: Preview Jobs          Step 3: Export to Google Sheets
┌─────────────────┐          ┌─────────────────┐           ┌──────────────────────┐
│ Indeed          │          │ Backend Dev     │           │ Google Sheet         │
│ LinkedIn  ────→ │ ────────→ │ Nurse Role      │ ────────→ │ Backend Dev  ...    │
│ Glassdoor       │ JSON      │ etc.            │           │ Nurse Role   ...    │
└─────────────────┘ Files    └─────────────────┘ Preview   └──────────────────────┘
                    (saved)
```

## Files Created

```
✅ scrape_single_job.py           - Job scraper (350 lines)
✅ prepare_jobs_export.py         - Preview/demo tool (210 lines)
✅ google_sheets_pipeline.py      - Google Sheets exporter (280 lines)
✅ GOOGLE_SHEETS_SETUP.md         - Setup instructions
✅ JOBS_PIPELINE_GUIDE.md         - Complete guide
✅ QUICK_START.md                 - This file
✅ requirements.txt               - Updated with Google libs
```

## Key Commands Reference

```bash
# Preview current jobs
python prepare_jobs_export.py

# Show detailed jobs with stats
python prepare_jobs_export.py --stats --detailed

# Export jobs to CSV
python prepare_jobs_export.py --export-csv

# Scrape and save a new job
python scrape_single_job.py --query "Software Engineer" --source indeed --save

# Upload all jobs to Google Sheets
python google_sheets_pipeline.py

# Show Google Sheets setup instructions
python google_sheets_pipeline.py --setup
```

## Success Checklist

After following the setup guide, you should be able to:

- [ ] Create Google Sheet at sheets.google.com
- [ ] Create Service Account credentials
- [ ] Download credentials.json
- [ ] Place credentials.json in c:\Users\richa\awfs\
- [ ] Share Google Sheet with service account
- [ ] Add GOOGLE_SHEET_ID to .env file
- [ ] Run `python google_sheets_pipeline.py`
- [ ] See your 2 jobs appear in the Google Sheet
- [ ] Scrape new jobs and see them appear automatically

## What Happens Next

After setup is complete:

1. Your jobs appear in Google Sheet
2. Sheet is automatically formatted
3. Data is ready for analysis/sharing
4. Can add filters in Google Sheets
5. Can create dashboard with charts

## Example Google Sheet Structure

Your Google Sheet will have these columns:

| Source | Job Title | Company | Location | Salary | Job Type | Posted Date | URL | Description | Scraped At |
|--------|-----------|---------|----------|--------|----------|------------|-----|-------------|-----------|
| indeed | Backend Developer | ... | Remote | N/A | N/A | N/A | https://... | Job desc... | 2026-01-17... |
| indeed | Community Colorectal ... | ... | Dublin | €50-80k | Permanent | N/A | https://... | Job desc... | 2026-01-17... |

## Estimated Time to Complete

- Setup Google Sheets: **10-15 minutes**
- Install Google libraries: **2 minutes**
- First export to Sheet: **2 minutes**
- **Total: ~15-20 minutes to have working pipeline**

## Support Resources

📖 **Detailed Setup Guide**: GOOGLE_SHEETS_SETUP.md
📖 **Complete Guide**: JOBS_PIPELINE_GUIDE.md
📖 **Copilot Instructions**: .github/copilot-instructions.md

## Next After Setup

Once Google Sheets pipeline works:

1. **Expand scraping**: Scrape more jobs from different platforms
2. **Create dashboard**: Add charts and filters in Google Sheet
3. **Automate scraping**: Set up Windows Task Scheduler to run daily
4. **Share with team**: Give access to Google Sheet
5. **Add notifications**: Email alerts for matching jobs

---

**TL;DR**: You have 2 jobs saved, ready to export to Google Sheets. Follow GOOGLE_SHEETS_SETUP.md, then run `python google_sheets_pipeline.py` ✅
