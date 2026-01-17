"""
Single Job Scraper - Scrapes just ONE job from a job platform
Supports: Indeed, LinkedIn, Glassdoor
"""

import asyncio
import ast
import codecs
import json
import re
from datetime import datetime
from typing import Optional, Dict, Any

from dotenv import load_dotenv
from browser_use import Agent, Browser, ChatBrowserUse

load_dotenv()


def clean_json_string(result: str) -> Dict[str, Any]:
    """Clean and parse a potentially malformed JSON string from Agent output."""
    if not isinstance(result, str):
        return result
    
    result = result.strip()
    
    # Try standard parsing first - maybe the Agent returned proper JSON
    try:
        return json.loads(result)
    except json.JSONDecodeError:
        pass
    
    # The Agent returns a string where escape sequences are literal characters
    # e.g., the string contains: {\n    \"source\": \"indeed\"
    # We need to convert this to: {
    #                                 "source": "indeed"
    
    # Most reliable approach: handle the string representation properly
    # The string has literal backslashes before n, r, t, ", etc.
    # We need to replace ONLY the JSON structure escapes, not content escapes
    
    try:
        # First attempt: Simple character-by-character replacement
        # Replace \" with " and \n with newline (careful with order)
        temp = result.replace('\\"', '"')    # Escaped quotes to regular quotes
        temp = temp.replace('\\n', '\n')     # Escaped newlines to real newlines  
        temp = temp.replace('\\r', '\r')     # Escaped carriage returns
        temp = temp.replace('\\t', '\t')     # Escaped tabs
        temp = temp.replace('\\/', '/')      # Escaped forward slashes
        temp = temp.replace('\\\\', '\\')    # Double backslashes to single
        
        return json.loads(temp)
    except json.JSONDecodeError as e:
        pass
    
    # Try the codecs approach as fallback
    try:
        decoded = codecs.decode(result, 'unicode_escape')
        return json.loads(decoded)
    except (json.JSONDecodeError, UnicodeDecodeError):
        pass
    
    # Try ast.literal_eval
    try:
        result_dict = ast.literal_eval(result)
        if isinstance(result_dict, dict):
            return result_dict
        else:
            return json.loads(json.dumps(result_dict))
    except (ValueError, SyntaxError):
        pass
    
    # Try extracting JSON with regex
    match = re.search(r'\{[\s\S]*\}', result)
    if match:
        json_str = match.group(0)
        try:
            # Apply same cleaning
            temp = json_str.replace('\\"', '"').replace('\\n', '\n').replace('\\r', '\r')
            return json.loads(temp)
        except json.JSONDecodeError:
            pass
    
    # Error with full context
    error_msg = f"Could not parse JSON from Agent result"
    error_msg += f"\nOriginal (first 500 chars): {result[:500]}"
    if len(result) > 500:
        error_msg += f"\n... (truncated, total length: {len(result)})"
    raise ValueError(error_msg)



class SingleJobScraper:
    """Scrape single job listings from various job platforms."""
    
    async def scrape_indeed_single(self, search_query: str, location: str = "") -> Optional[Dict[str, Any]]:
        """Scrape just ONE job from Indeed."""
        print(f"\n[INDEED] Scraping 1 job from Indeed for: {search_query}")
        
        llm = ChatBrowserUse()
        browser = Browser()
        
        task = f"""
        You are a job scraping expert. Your task is to scrape ONE job listing from Indeed.
        
        Search query: {search_query}
        Location: {location if location else 'Any location'}
        
        Instructions:
        1. Go to https://indeed.com
        2. Search for "{search_query}" jobs{f' in {location}' if location else ''}
        3. Click on the FIRST job listing to view details
        4. Extract the following information:
           - Job Title
           - Company Name
           - Location
           - Salary (if available)
           - Job Type (Full-time, Contract, etc.)
           - Full Description
           - Job URL/Link
           - Posted Date
        
        Return the job as a JSON object with this format:
        {{
            "source": "indeed",
            "title": "Job Title",
            "company": "Company Name",
            "location": "City, Country",
            "salary": "Salary or null",
            "job_type": "Full-time",
            "description": "Full job description",
            "url": "Indeed job URL",
            "posted_date": "Posted date or null",
            "scraped_at": "{datetime.now().isoformat()}"
        }}
        
        Extract the data carefully and return ONLY the JSON object, no additional text.
        """
        
        try:
            agent = Agent(task=task, llm=llm, browser=browser)
            history = await agent.run()
            result = history.final_result()
            
            if result:
                job_data = clean_json_string(result)
                print(f"[OK] Scraped 1 job from Indeed")
                return job_data
        except Exception as e:
            print(f"[ERROR] Error scraping Indeed: {e}")
        
        return None

    async def scrape_linkedin_single(self, search_query: str, location: str = "") -> Optional[Dict[str, Any]]:
        """Scrape just ONE job from LinkedIn."""
        print(f"\n[LINKEDIN] Scraping 1 job from LinkedIn for: {search_query}")
        
        llm = ChatBrowserUse()
        browser = Browser()
        
        task = f"""
        You are a job scraping expert. Your task is to scrape ONE job listing from LinkedIn Jobs.
        
        Search query: {search_query}
        Location: {location if location else 'Any location'}
        
        Instructions:
        1. Go to https://www.linkedin.com/jobs/search
        2. Search for "{search_query}" jobs{f' in {location}' if location else ''}
        3. Click on the FIRST job listing to view details
        4. Extract the following information:
           - Job Title
           - Company Name
           - Location
           - Salary (if available)
           - Seniority Level
           - Job Type
           - Full Description
           - Job URL/Link
           - Posted Date
        
        Return the job as a JSON object with this format:
        {{
            "source": "linkedin",
            "title": "Job Title",
            "company": "Company Name",
            "location": "City, Country",
            "salary": "Salary or null",
            "seniority_level": "Mid-Level",
            "job_type": "Full-time",
            "description": "Full job description",
            "url": "LinkedIn job URL",
            "posted_date": "Posted date or null",
            "scraped_at": "{datetime.now().isoformat()}"
        }}
        
        Extract the data carefully and return ONLY the JSON object, no additional text.
        """
        
        try:
            agent = Agent(task=task, llm=llm, browser=browser)
            history = await agent.run()
            result = history.final_result()
            
            if result:
                job_data = clean_json_string(result)
                print(f"[OK] Scraped 1 job from LinkedIn")
                return job_data
        except Exception as e:
            print(f"[ERROR] Error scraping LinkedIn: {e}")
        
        return None

    async def scrape_glassdoor_single(self, search_query: str, location: str = "") -> Optional[Dict[str, Any]]:
        """Scrape just ONE job from Glassdoor."""
        print(f"\n[GLASSDOOR] Scraping 1 job from Glassdoor for: {search_query}")
        
        llm = ChatBrowserUse()
        browser = Browser()
        
        task = f"""
        You are a job scraping expert. Your task is to scrape ONE job listing from Glassdoor.
        
        Search query: {search_query}
        Location: {location if location else 'Any location'}
        
        Instructions:
        1. Go to https://www.glassdoor.com/Job/index.htm
        2. Search for "{search_query}" jobs{f' in {location}' if location else ''}
        3. Click on the FIRST job listing to view details
        4. Extract the following information:
           - Job Title
           - Company Name
           - Location
           - Salary (if available)
           - Company Rating
           - Full Description
           - Job URL/Link
           - Posted Date
        
        Return the job as a JSON object with this format:
        {{
            "source": "glassdoor",
            "title": "Job Title",
            "company": "Company Name",
            "location": "City, Country",
            "salary": "Salary or null",
            "company_rating": 4.5,
            "description": "Full job description",
            "url": "Glassdoor job URL",
            "posted_date": "Posted date or null",
            "scraped_at": "{datetime.now().isoformat()}"
        }}
        
        Extract the data carefully and return ONLY the JSON object, no additional text.
        """
        
        try:
            agent = Agent(task=task, llm=llm, browser=browser)
            history = await agent.run()
            result = history.final_result()
            
            if result:
                job_data = clean_json_string(result)
                print(f"[OK] Scraped 1 job from Glassdoor")
                return job_data
        except Exception as e:
            print(f"[ERROR] Error scraping Glassdoor: {e}")
        
        return None

    def print_job(self, job: Dict[str, Any]) -> None:
        """Print job details in a formatted way."""
        print("\n" + "="*80)
        print(f"📌 Job Title: {job.get('title', 'N/A')}")
        print(f"🏢 Company: {job.get('company', 'N/A')}")
        print(f"📍 Location: {job.get('location', 'N/A')}")
        print(f"💰 Salary: {job.get('salary', 'N/A')}")
        
        job_type = job.get('job_type') or job.get('employment_type')
        if job_type:
            print(f"⏱️  Job Type: {job_type}")
        
        rating = job.get('company_rating')
        if rating:
            print(f"⭐ Company Rating: {rating}")
        
        seniority = job.get('seniority_level')
        if seniority:
            print(f"Seniority: {seniority}")
        
        print(f"📅 Posted: {job.get('posted_date', 'N/A')}")
        print(f"🔗 URL: {job.get('url', 'N/A')}")
        print(f"\n📝 Description:\n{job.get('description', 'N/A')[:500]}...")
        print("="*80 + "\n")

    def save_job(self, job: Dict[str, Any], filename: str = None) -> None:
        """Save job to a JSON file."""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            source = job.get('source', 'job')
            title = job.get('title', 'listing').replace(' ', '_')[:30]
            filename = f"{source}_{title}_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(job, f, indent=2, ensure_ascii=False)
        print(f"[OK] Job saved to: {filename}")


async def main():
    """Main function to handle CLI arguments."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Scrape a single job from job platforms")
    parser.add_argument("--query", default="Software Engineer", help="Job search query")
    parser.add_argument("--location", default="", help="Job location (optional)")
    parser.add_argument("--source", choices=["indeed", "linkedin", "glassdoor"], default="indeed", 
                        help="Job platform to scrape")
    parser.add_argument("--save", action="store_true", help="Save job to JSON file")
    
    args = parser.parse_args()
    
    scraper = SingleJobScraper()
    job = None
    
    print(f"\n[START] Starting single job scraper...")
    print(f"   Query: {args.query}")
    print(f"   Location: {args.location if args.location else 'Any'}")
    print(f"   Source: {args.source.upper()}")
    
    if args.source == "indeed":
        job = await scraper.scrape_indeed_single(args.query, args.location)
    elif args.source == "linkedin":
        job = await scraper.scrape_linkedin_single(args.query, args.location)
    elif args.source == "glassdoor":
        job = await scraper.scrape_glassdoor_single(args.query, args.location)
    
    if job:
        print("\n[SUCCESS] Job scraped successfully!")
        scraper.print_job(job)
        
        if args.save:
            scraper.save_job(job)
    else:
        print("\n[ERROR] Failed to scrape job")


if __name__ == "__main__":
    asyncio.run(main())
