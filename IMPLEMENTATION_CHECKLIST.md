# Jobs Pipeline - Implementation Checklist

## Phase 1: Verify Current System (TODAY - 5 minutes)

### Test 1: Verify Python Environment
- [ ] Open PowerShell
- [ ] Navigate to: `cd c:\Users\richa\awfs`
- [ ] Run: `python --version` (should be 3.10+)
- [ ] Run: `pip list | grep browser-use` (should exist)
- **Status**: ✅ READY

### Test 2: Verify Existing Jobs
- [ ] Run: `python prepare_jobs_export.py`
- [ ] Expected output: Table with 2 jobs
- [ ] Jobs should be: "Backend Developer" and "Community Colorectal Clinical Nurse"
- **Status**: ✅ READY

### Test 3: Test Preview Features
- [ ] Run: `python prepare_jobs_export.py --stats`
- [ ] Expected: Statistics showing 2 jobs from indeed
- [ ] Run: `python prepare_jobs_export.py --detailed`
- [ ] Expected: Full details for both jobs
- **Status**: ✅ READY

---

## Phase 2: Local Export Testing (TODAY - 5 minutes)

### Test 4: CSV Export
- [ ] Run: `python prepare_jobs_export.py --export-csv`
- [ ] Check that `jobs_export.csv` was created
- [ ] Open CSV file with Excel/Notepad to verify data
- **Status**: ✅ READY

### Test 5: All Options Combined
- [ ] Run: `python prepare_jobs_export.py --stats --detailed --export-csv`
- [ ] Verify: Stats displayed, detailed jobs shown, CSV created
- [ ] **All should complete without errors**
- **Status**: ✅ READY

---

## Phase 3: Google Sheets Setup (15-20 minutes)

### Step 1: Create Google Sheet
- [ ] Go to https://sheets.google.com
- [ ] Click "Create new spreadsheet"
- [ ] Name it "Job Applications" (or your preferred name)
- [ ] Copy the Spreadsheet ID from the URL: `https://docs.google.com/spreadsheets/d/{ID}/edit`
- [ ] Save the ID somewhere (you'll need it)
- **Example ID**: `1aB2cD3eF4gH5iJ6kL7mN8oP9qR0sT1uV2wX3yZ`

### Step 2: Create Google Cloud Project
- [ ] Go to https://console.cloud.google.com
- [ ] Create new project (name: "Job Pipeline" or similar)
- [ ] Wait for project to be created
- [ ] Select the project

### Step 3: Enable Google Sheets API
- [ ] In Google Cloud Console, go to "APIs & Services" → "Library"
- [ ] Search for "Google Sheets API"
- [ ] Click on it
- [ ] Click "Enable"
- [ ] Wait for it to be enabled

### Step 4: Create Service Account
- [ ] Go to "APIs & Services" → "Credentials"
- [ ] Click "Create Credentials" → "Service Account"
- [ ] **On the form, you'll see these fields:**
  - **Service account name**: Enter `job-pipeline` (this is just a label)
  - **Service account ID**: Leave as auto-generated (looks like: `job-pipeline-12345@...`)
  - **Description** (optional): Enter `Service account for job pipeline export`
- [ ] Click "Create and Continue"
- [ ] **On "Grant this service account access to project" page:**
  - [ ] Skip this (leave blank)
  - [ ] Click "Continue"
- [ ] **On "Grant users access to this service account" page:**
  - [ ] Skip this (leave blank)
  - [ ] Click "Done"
- [ ] You'll be back at the Credentials page - **Note the email shown** (you'll need it in Step 6)

### Step 5: Create and Download JSON Key
- [ ] Click on the service account email you just created
- [ ] Go to "Keys" tab
- [ ] Click "Add Key" → "Create new key"
- [ ] Choose "JSON"
- [ ] JSON file automatically downloads
- [ ] **SAVE THIS FILE**: Move to `c:\Users\richa\awfs\credentials.json`
- [ ] **DO NOT SHARE THIS FILE** - it's sensitive

### Step 6: Share Google Sheet with Service Account
- [ ] In your Google Sheet, click "Share"
- [ ] Email: `job-pipeline@your-project-id.iam.gserviceaccount.com`
- [ ] Select "Editor" access
- [ ] Click "Share"
- [ ] **IMPORTANT**: Don't send notification email

### Step 7: Configure Environment Variable
- [ ] Open `c:\Users\richa\awfs\.env` file (or create if it doesn't exist)
- [ ] Add this line: `GOOGLE_SHEET_ID=YOUR_SPREADSHEET_ID_HERE`
- [ ] Replace `YOUR_SPREADSHEET_ID_HERE` with the ID from Step 1
- [ ] Save the file

**Example .env file**:
```
GOOGLE_SHEET_ID=1aB2cD3eF4gH5iJ6kL7mN8oP9qR0sT1uV2wX3yZ
```

- [ ] Verify credentials.json exists in c:\Users\richa\awfs\
- [ ] Verify .env file contains GOOGLE_SHEET_ID

---

## Phase 4: Install Google Libraries (2 minutes)

### Step 8: Update Python Dependencies
- [ ] Run: `pip install -r requirements.txt`
- [ ] Wait for installation to complete
- [ ] Expected: google-auth-oauthlib, google-auth-httplib2, google-api-python-client installed
- [ ] Run: `pip show google-api-python-client` (verify it's installed)

---

## Phase 5: First Google Sheets Export (5 minutes)

### Step 9: Test Google Sheets Pipeline
- [ ] Run: `python google_sheets_pipeline.py`
- [ ] Expected output:
  ```
  [INFO] Authenticated with Google Sheets API
  [INFO] Loaded 2 job files
  [INFO] Formatted 2 jobs for Google Sheets
  [INFO] Updated Google Sheet successfully
  [INFO] Google Sheet URL: https://docs.google.com/spreadsheets/d/{ID}/edit
  ```
- [ ] Check for errors (if any, see troubleshooting below)
- [ ] **If successful**: Open the Google Sheet URL

### Step 10: Verify Google Sheet Updated
- [ ] Open the Google Sheet URL from the output
- [ ] Expected: Table with header row and 2 data rows
- [ ] Columns: Source, Title, Company, Location, Salary, Job Type, Posted Date, URL, Description, Scraped At
- [ ] Row 1: Backend Developer, High Output Ventures, Remote, ...
- [ ] Row 2: Community Colorectal Nurse, Ceannaire Medical Ltd, Dublin, €50-80k, ...

---

## Phase 6: Expand Your Job Database (Optional - 10 minutes)

### Step 11: Scrape Additional Jobs
- [ ] Run: `python scrape_single_job.py --query "Python Developer" --source indeed --save`
- [ ] Wait for scraping to complete (~2 min)
- [ ] Run: `python scrape_single_job.py --query "Data Engineer" --source linkedin --save`
- [ ] Wait for scraping to complete
- [ ] Run: `python scrape_single_job.py --query "DevOps Engineer" --source glassdoor --save`
- [ ] Wait for scraping to complete

### Step 12: Export New Jobs
- [ ] Run: `python prepare_jobs_export.py --stats`
- [ ] Expected: "Total Jobs: 5" (or more)
- [ ] Run: `python google_sheets_pipeline.py`
- [ ] Expected: "Updated Google Sheet with X jobs"
- [ ] Check Google Sheet - should now have 5 rows of data

---

## Phase 7: Automate Daily Scraping (Optional - 10 minutes)

### Step 13: Create PowerShell Script
- [ ] Create file: `c:\Users\richa\awfs\daily_pipeline.ps1`
- [ ] Add this content:
```powershell
# Daily Jobs Pipeline Script
cd c:\Users\richa\awfs

# Scrape jobs
python scrape_single_job.py --query "Backend Developer" --source indeed --save
python scrape_single_job.py --query "Data Engineer" --source linkedin --save
python scrape_single_job.py --query "DevOps Engineer" --source glassdoor --save

# Export to Google Sheets
python google_sheets_pipeline.py

# Log completion
Add-Content -Path "pipeline_log.txt" -Value "$(Get-Date): Pipeline completed successfully"
```
- [ ] Save the file

### Step 14: Schedule in Windows Task Scheduler
- [ ] Open Windows Task Scheduler
- [ ] Click "Create Basic Task"
- [ ] Name: "Daily Jobs Pipeline"
- [ ] Trigger: Daily, 9:00 AM
- [ ] Action: Start a program
- [ ] Program: `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe`
- [ ] Arguments: `-ExecutionPolicy Bypass -File "c:\Users\richa\awfs\daily_pipeline.ps1"`
- [ ] Finish task
- [ ] Test by running the task manually

---

## Troubleshooting Checklist

### If Preview Tool Fails
- [ ] Python version: `python --version` (should be 3.10+)
- [ ] Dependencies: `pip install -r requirements.txt`
- [ ] Job files exist: `Get-ChildItem *_*.json` (should show 2 files)
- [ ] Working directory: `pwd` should show `c:\Users\richa\awfs`

### If Google Sheets Pipeline Fails

#### Error: "No such file or directory: 'credentials.json'"
- [ ] Check file exists: `ls credentials.json`
- [ ] File should be in: `c:\Users\richa\awfs\credentials.json`
- [ ] If not, download again from Google Cloud Console
- [ ] Follow Phase 3 Step 5

#### Error: "GOOGLE_SHEET_ID environment variable not found"
- [ ] Check .env file exists: `ls .env`
- [ ] Edit .env and add: `GOOGLE_SHEET_ID=YOUR_ID`
- [ ] Restart PowerShell or run: `$env:GOOGLE_SHEET_ID="YOUR_ID"`

#### Error: "The caller does not have permission to access the file with ID..."
- [ ] Google Sheet not shared with service account
- [ ] Follow Phase 3 Step 6
- [ ] Email should match service account from credentials.json
- [ ] Try again in 1-2 minutes

#### Error: "Could not authenticate with Google Sheets API"
- [ ] credentials.json is corrupted or invalid
- [ ] Download new credentials.json from Google Cloud Console
- [ ] Delete old credentials.json first
- [ ] Save new one to `c:\Users\richa\awfs\credentials.json`

#### Error: "API has not been used in project before"
- [ ] Enable Google Sheets API in Google Cloud Console
- [ ] Follow Phase 3 Step 3
- [ ] Wait 1-2 minutes for activation
- [ ] Try again

### If Jobs Don't Upload to Google Sheet
- [ ] Check jobs exist: `python prepare_jobs_export.py` (should show jobs)
- [ ] Check sheet was shared: Look at Google Sheet's Share button
- [ ] Check sheet ID is correct: Verify GOOGLE_SHEET_ID in .env matches URL
- [ ] Try creating new sheet: `python google_sheets_pipeline.py --create-sheet`

---

## Success Metrics

### Phase 1 Successful When
- ✅ `python prepare_jobs_export.py` shows 2 jobs
- ✅ `python prepare_jobs_export.py --stats` calculates correctly
- ✅ No Python errors

### Phase 2 Successful When
- ✅ CSV file created and contains data
- ✅ All command combinations work

### Phase 3-5 Successful When
- ✅ credentials.json downloaded and saved
- ✅ GOOGLE_SHEET_ID added to .env
- ✅ `python google_sheets_pipeline.py` completes without errors
- ✅ Google Sheet contains 2 rows of job data
- ✅ URL is shareable and accessible

### Phase 6 Successful When
- ✅ Can scrape new jobs without errors
- ✅ Preview shows increased job count
- ✅ Google Sheet auto-updates with new jobs

### Phase 7 Successful When
- ✅ PowerShell script runs manually without errors
- ✅ Task Scheduler runs script daily at 9:00 AM
- ✅ Google Sheet updates automatically each day

---

## Quick Status Dashboard

Fill this in as you complete each phase:

```
PHASE 1: System Verification
├─ Python environment: [  ] DONE
├─ Existing jobs verified: [  ] DONE
├─ Preview features tested: [  ] DONE
└─ Status: [ ] NOT STARTED [ ] IN PROGRESS [✅] COMPLETE

PHASE 2: Local Export
├─ CSV export tested: [  ] DONE
├─ All options working: [  ] DONE
└─ Status: [ ] NOT STARTED [ ] IN PROGRESS [ ] COMPLETE

PHASE 3: Google Setup
├─ Google Sheet created: [  ] DONE
├─ GCP project setup: [  ] DONE
├─ API enabled: [  ] DONE
├─ Service account created: [  ] DONE
├─ JSON key downloaded: [  ] DONE
├─ Sheet shared: [  ] DONE
├─ .env configured: [  ] DONE
└─ Status: [ ] NOT STARTED [ ] IN PROGRESS [ ] COMPLETE

PHASE 4: Dependencies
├─ Libraries installed: [  ] DONE
└─ Status: [ ] NOT STARTED [ ] IN PROGRESS [ ] COMPLETE

PHASE 5: First Export
├─ Pipeline executed: [  ] DONE
├─ Sheet updated: [  ] DONE
├─ Data verified: [  ] DONE
└─ Status: [ ] NOT STARTED [ ] IN PROGRESS [ ] COMPLETE

PHASE 6: Expansion
├─ Additional jobs scraped: [  ] DONE
├─ Jobs exported: [  ] DONE
└─ Status: [ ] NOT STARTED [ ] IN PROGRESS [ ] COMPLETE

PHASE 7: Automation
├─ PowerShell script created: [  ] DONE
├─ Task Scheduler setup: [  ] DONE
├─ Tested: [  ] DONE
└─ Status: [ ] NOT STARTED [ ] IN PROGRESS [ ] COMPLETE

OVERALL PROJECT STATUS: [ ] NOT STARTED [ ] IN PROGRESS [ ] COMPLETE ✅
```

---

## Timeline

| Phase | Task | Estimated Time | Cumulative |
|-------|------|-----------------|-----------|
| 1 | Verify System | 5 min | 5 min |
| 2 | Local Export | 5 min | 10 min |
| 3 | Google Setup | 15 min | 25 min |
| 4 | Install Libraries | 2 min | 27 min |
| 5 | First Export | 5 min | 32 min |
| 6 | Expand Jobs (optional) | 10 min | 42 min |
| 7 | Automation (optional) | 10 min | 52 min |

**Minimum to Working System**: ~30 minutes (Phases 1-5)

---

## What to Do If You Get Stuck

1. **Check the documentation**
   - QUICK_START.md (5-min overview)
   - GOOGLE_SHEETS_SETUP.md (detailed setup)
   - JOBS_PIPELINE_GUIDE.md (command reference)
   - ARCHITECTURE.md (system design)

2. **Test individual components**
   - `python prepare_jobs_export.py` (test preview)
   - `python scrape_single_job.py --query "Test" --source indeed` (test scraper)
   - `python google_sheets_pipeline.py` (test pipeline)

3. **Check file permissions**
   - Are you in the right directory? `pwd` → `c:\Users\richa\awfs`
   - Can Python access the files? `ls *.py` should show scripts
   - Is credentials.json readable? `ls credentials.json`

4. **Verify configuration**
   - Is .env file valid? `cat .env` should show GOOGLE_SHEET_ID
   - Is credentials.json valid JSON? `python -m json.tool credentials.json`
   - Is sheet ID correct? Should be 44 alphanumeric characters

5. **Review Google Cloud Setup**
   - Is API enabled? Check Google Cloud Console
   - Is service account created? Check APIs & Services → Credentials
   - Is sheet shared? Check Google Sheet's Share button

---

**Start with Phase 1 now!** 🚀

Next command:
```bash
cd c:\Users\richa\awfs
python prepare_jobs_export.py --stats
```

Then follow the checklist in order.

**Estimated time to fully working system: 30 minutes** ⏱️
