"""
Job Scraper - Scrapes job listings from multiple platforms
Supports: LinkedIn Jobs, Indeed, Glassdoor, and more
Stores results for dashboard display
"""

import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from dotenv import load_dotenv

from browser_use import Agent, Browser, ChatBrowserUse

load_dotenv()


class JobScraper:
    """Scrapes job listings from various platforms and stores them."""

    def __init__(self, output_dir: str = "./job_listings"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.jobs: List[Dict[str, Any]] = []

    def save_jobs(self, filename: Optional[str] = None) -> str:
        """Save scraped jobs to JSON file."""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"jobs_{timestamp}.json"
        
        filepath = self.output_dir / filename
        with open(filepath, "w") as f:
            json.dump(self.jobs, f, indent=2)
        
        print(f"✅ Saved {len(self.jobs)} jobs to {filepath}")
        return str(filepath)

    def load_jobs(self, filename: str) -> List[Dict[str, Any]]:
        """Load previously scraped jobs."""
        filepath = self.output_dir / filename
        if not filepath.exists():
            print(f"❌ File not found: {filepath}")
            return []
        
        with open(filepath) as f:
            self.jobs = json.load(f)
        
        print(f"✅ Loaded {len(self.jobs)} jobs from {filepath}")
        return self.jobs

    def filter_jobs(self, keyword: str = "", location: str = "", min_salary: int = 0) -> List[Dict[str, Any]]:
        """Filter jobs by keyword, location, or salary."""
        filtered = self.jobs
        
        if keyword:
            keyword_lower = keyword.lower()
            filtered = [
                j for j in filtered
                if keyword_lower in j.get("title", "").lower()
                or keyword_lower in j.get("description", "").lower()
                or keyword_lower in j.get("company", "").lower()
            ]
        
        if location:
            location_lower = location.lower()
            filtered = [j for j in filtered if location_lower in j.get("location", "").lower()]
        
        if min_salary > 0:
            filtered = [j for j in filtered if j.get("salary_min", 0) >= min_salary]
        
        return filtered

    async def scrape_indeed(self, search_query: str, location: str = "", pages: int = 1) -> int:
        """Scrape jobs from Indeed."""
        print(f"\n🔍 Scraping Indeed for: {search_query}")
        
        llm = ChatBrowserUse()
        browser = Browser()
        
        task = f"""
        You are a job scraping expert. Your task is to scrape job listings from Indeed.
        
        Search query: {search_query}
        Location: {location if location else 'Any location'}
        Pages to scrape: {pages}
        
        Instructions:
        1. Go to https://www.indeed.com
        2. Search for "{search_query}" jobs
        {f"3. Filter by location: {location}" if location else ""}
        4. Extract job details from each listing:
           - Job Title
           - Company Name
           - Location
           - Salary (if available)
           - Job Type (Full-time, Part-time, etc.)
           - Description/Summary
           - Job URL/Link
           - Posted Date (if available)
        5. Scrape {pages} page(s) of results
        6. Use the extract action to get structured data
        7. Return all jobs as a JSON array with the format:
           [
               {{
                   "source": "indeed",
                   "title": "Job Title",
                   "company": "Company Name",
                   "location": "City, State",
                   "salary": "Salary range or null",
                   "salary_min": 0,
                   "salary_max": 0,
                   "job_type": "Full-time",
                   "description": "Job description",
                   "url": "Indeed job URL",
                   "posted_date": "Date",
                   "scraped_at": "{datetime.now().isoformat()}"
               }}
           ]
        
        Make sure to extract EVERY job on the page and return complete data.
        """
        
        try:
            agent = Agent(task=task, llm=llm, browser=browser)
            history = await agent.run()
            result = history.final_result()
            
            # Parse and store jobs
            if result:
                jobs_data = json.loads(result) if isinstance(result, str) else result
                if isinstance(jobs_data, list):
                    self.jobs.extend(jobs_data)
                    print(f"✅ Scraped {len(jobs_data)} jobs from Indeed")
                    return len(jobs_data)
        except Exception as e:
            print(f"❌ Error scraping Indeed: {e}")
        
        return 0

    async def scrape_linkedin(self, search_query: str, location: str = "", pages: int = 1) -> int:
        """Scrape jobs from LinkedIn Jobs."""
        print(f"\n🔍 Scraping LinkedIn for: {search_query}")
        
        llm = ChatBrowserUse()
        browser = Browser()
        
        task = f"""
        You are a job scraping expert. Your task is to scrape job listings from LinkedIn Jobs.
        
        Search query: {search_query}
        Location: {location if location else 'Any location'}
        Pages to scrape: {pages}
        
        Instructions:
        1. Go to https://www.linkedin.com/jobs/search
        2. Search for "{search_query}" jobs
        {f"3. Filter by location: {location}" if location else ""}
        4. Extract job details from each listing:
           - Job Title
           - Company Name
           - Location
           - Salary (if available)
           - Employment Type (Full-time, Contract, etc.)
           - Seniority Level
           - Description/Summary
           - Job URL/Link
           - Posted Date
        5. Scrape {pages} page(s) of results
        6. Click on each job to get full details if needed
        7. Return all jobs as a JSON array with the format:
           [
               {{
                   "source": "linkedin",
                   "title": "Job Title",
                   "company": "Company Name",
                   "location": "City, Country",
                   "salary": "Salary range or null",
                   "salary_min": 0,
                   "salary_max": 0,
                   "employment_type": "Full-time",
                   "seniority_level": "Mid-Level",
                   "description": "Job description",
                   "url": "LinkedIn job URL",
                   "posted_date": "Date",
                   "scraped_at": "{datetime.now().isoformat()}"
               }}
           ]
        
        Extract EVERY job visible on the page and return complete data.
        """
        
        try:
            agent = Agent(task=task, llm=llm, browser=browser)
            history = await agent.run()
            result = history.final_result()
            
            if result:
                jobs_data = json.loads(result) if isinstance(result, str) else result
                if isinstance(jobs_data, list):
                    self.jobs.extend(jobs_data)
                    print(f"✅ Scraped {len(jobs_data)} jobs from LinkedIn")
                    return len(jobs_data)
        except Exception as e:
            print(f"❌ Error scraping LinkedIn: {e}")
        
        return 0

    async def scrape_glassdoor(self, search_query: str, location: str = "", pages: int = 1) -> int:
        """Scrape jobs from Glassdoor."""
        print(f"\n🔍 Scraping Glassdoor for: {search_query}")
        
        llm = ChatBrowserUse()
        browser = Browser()
        
        task = f"""
        You are a job scraping expert. Your task is to scrape job listings from Glassdoor.
        
        Search query: {search_query}
        Location: {location if location else 'Any location'}
        Pages to scrape: {pages}
        
        Instructions:
        1. Go to https://www.glassdoor.com/Job/index.htm
        2. Search for "{search_query}" jobs
        {f"3. Filter by location: {location}" if location else ""}
        4. Extract job details from each listing:
           - Job Title
           - Company Name
           - Location
           - Salary (if available)
           - Company Rating
           - Description/Summary
           - Job URL/Link
           - Posted Date
        5. Scrape {pages} page(s) of results
        6. Return all jobs as a JSON array with the format:
           [
               {{
                   "source": "glassdoor",
                   "title": "Job Title",
                   "company": "Company Name",
                   "location": "City, State",
                   "salary": "Salary range or null",
                   "salary_min": 0,
                   "salary_max": 0,
                   "company_rating": 3.5,
                   "description": "Job description",
                   "url": "Glassdoor job URL",
                   "posted_date": "Date",
                   "scraped_at": "{datetime.now().isoformat()}"
               }}
           ]
        
        Extract EVERY job visible and return complete data.
        """
        
        try:
            agent = Agent(task=task, llm=llm, browser=browser)
            history = await agent.run()
            result = history.final_result()
            
            if result:
                jobs_data = json.loads(result) if isinstance(result, str) else result
                if isinstance(jobs_data, list):
                    self.jobs.extend(jobs_data)
                    print(f"✅ Scraped {len(jobs_data)} jobs from Glassdoor")
                    return len(jobs_data)
        except Exception as e:
            print(f"❌ Error scraping Glassdoor: {e}")
        
        return 0

    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get formatted data for dashboard display."""
        if not self.jobs:
            return {
                "total_jobs": 0,
                "sources": {},
                "jobs": []
            }
        
        sources = {}
        for job in self.jobs:
            source = job.get("source", "unknown")
            sources[source] = sources.get(source, 0) + 1
        
        return {
            "total_jobs": len(self.jobs),
            "sources": sources,
            "scraped_at": datetime.now().isoformat(),
            "jobs": self.jobs
        }

    def print_summary(self):
        """Print summary of scraped jobs."""
        if not self.jobs:
            print("❌ No jobs scraped yet")
            return
        
        data = self.get_dashboard_data()
        print(f"\n{'='*60}")
        print(f"📊 JOB SCRAPING SUMMARY")
        print(f"{'='*60}")
        print(f"Total Jobs: {data['total_jobs']}")
        print(f"Sources: {data['sources']}")
        print(f"Scraped At: {data['scraped_at']}")
        print(f"\nTop 10 Jobs:")
        print(f"{'-'*60}")
        
        for i, job in enumerate(self.jobs[:10], 1):
            print(f"\n{i}. {job.get('title', 'N/A')}")
            print(f"   Company: {job.get('company', 'N/A')}")
            print(f"   Location: {job.get('location', 'N/A')}")
            print(f"   Salary: {job.get('salary', 'N/A')}")
            print(f"   Source: {job.get('source', 'N/A')}")
        
        print(f"\n{'='*60}\n")


async def main():
    """Main function - example usage."""
    scraper = JobScraper()
    
    # Scrape from multiple platforms
    print("🚀 Starting job scraping...\n")
    
    # Scrape Indeed
    await scraper.scrape_indeed(
        search_query="Software Engineer",
        location="New York",
        pages=1
    )
    
    # Scrape LinkedIn
    await scraper.scrape_linkedin(
        search_query="Software Engineer",
        location="New York",
        pages=1
    )
    
    # Scrape Glassdoor
    await scraper.scrape_glassdoor(
        search_query="Software Engineer",
        location="New York",
        pages=1
    )
    
    # Print summary
    scraper.print_summary()
    
    # Save jobs
    filepath = scraper.save_jobs()
    print(f"📁 Jobs saved to: {filepath}")
    
    # Example filtering
    print("\n🔎 Filtering jobs by keyword 'Python':")
    filtered = scraper.filter_jobs(keyword="Python")
    print(f"Found {len(filtered)} jobs with 'Python' keyword")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Scrape jobs from multiple platforms")
    parser.add_argument("--query", default="Software Engineer", help="Job search query")
    parser.add_argument("--location", default="", help="Job location")
    parser.add_argument("--pages", type=int, default=1, help="Number of pages to scrape")
    parser.add_argument("--source", choices=["indeed", "linkedin", "glassdoor", "all"], default="all", help="Source to scrape")
    parser.add_argument("--load", help="Load jobs from file instead of scraping")
    parser.add_argument("--filter-keyword", help="Filter jobs by keyword")
    parser.add_argument("--filter-location", help="Filter jobs by location")
    
    args = parser.parse_args()
    
    # Run scraper
    scraper = JobScraper()
    
    if args.load:
        scraper.load_jobs(args.load)
        scraper.print_summary()
    else:
        async def run():
            if args.source in ["indeed", "all"]:
                await scraper.scrape_indeed(args.query, args.location, args.pages)
            if args.source in ["linkedin", "all"]:
                await scraper.scrape_linkedin(args.query, args.location, args.pages)
            if args.source in ["glassdoor", "all"]:
                await scraper.scrape_glassdoor(args.query, args.location, args.pages)
            
            scraper.print_summary()
            scraper.save_jobs()
            
            if args.filter_keyword or args.filter_location:
                filtered = scraper.filter_jobs(
                    keyword=args.filter_keyword or "",
                    location=args.filter_location or ""
                )
                print(f"\n🔎 Found {len(filtered)} matching jobs")
        
        asyncio.run(run())
