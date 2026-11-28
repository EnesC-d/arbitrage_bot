import subprocess


def scrape_tokens():
    print("Scraping BSC tokens...")
    subprocess.run(["python", "scraping_bsc_tokens.py"])
    print("Scraping BSC tokens finished.")
    print("Scraping BASE tokens...")
    subprocess.run(["python", "scraping_base_tokens.py"])
    print("Scraping BASE tokens finished.")
    
scrape_tokens()