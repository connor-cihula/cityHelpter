import requests
from bs4 import BeautifulSoup
import json
import re
from urllib.parse import urljoin
from PyPDF2 import PdfReader
from io import BytesIO

def get_sitemap_urls(sitemap_url):
    """Fetches the sitemap and extracts all unique page and PDF URLs."""
    urls = set()
    try:
        response = requests.get(sitemap_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        links = soup.find_all('a', href=True)
        for link in links:
            href = link['href']
            full_url = urljoin(sitemap_url, href)
            
            # Only include provo.gov URLs, exclude image files
            if 'provo.gov' in full_url:
                if not any(ext in full_url.lower() for ext in ['.jpg', '.png', '.gif', '.css', '.js']):
                    urls.add(full_url)
        
        print(f"Found {len(urls)} URLs")
    except Exception as e:
        print(f"Error fetching sitemap: {e}")
    
    return list(urls)

def scrape_page_content(url):
    """Scrapes text content from an HTML page."""
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        title = soup.title.string if soup.title else 'No Title'
        main_content = soup.find('main') or soup.body

        if main_content:
            for element in main_content(['script', 'style', 'nav', 'footer', 'header']):
                element.decompose()
            
            text = main_content.get_text(separator=' ', strip=True)
            clean_text = re.sub(r'\s+', ' ', text).strip()
            return clean_text, title
        
        return None, None
    except Exception as e:
        print(f"  Error scraping {url}: {e}")
        return None, None

def scrape_pdf_content(url):
    """Extracts text from a PDF."""
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        
        with BytesIO(response.content) as pdf_file:
            reader = PdfReader(pdf_file)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + " "
            
            title = url.split('/')[-1]
            clean_text = re.sub(r'\s+', ' ', text).strip()
            return clean_text, title
        
    except Exception as e:
        print(f"  Error scraping PDF {url}: {e}")
        return None, None

def chunk_text(text, chunk_size=250, overlap=25):
    """Splits text into overlapping chunks."""
    words = text.split()
    if not words:
        return []
    
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunks.append(" ".join(words[start:end]))
        start += chunk_size - overlap
    
    return chunks

def main():
    """Main scraper function."""
    sitemap_url = "https://www.provo.gov/sitemap"
    all_urls = get_sitemap_urls(sitemap_url)
    
    all_chunks = []
    
    print(f"\nScraping {len(all_urls)} URLs...")
    for i, url in enumerate(all_urls, 1):
        print(f"  [{i}/{len(all_urls)}] {url}")
        
        if url.lower().endswith('.pdf'):
            content, title = scrape_pdf_content(url)
        else:
            content, title = scrape_page_content(url)
        
        if content:
            chunks = chunk_text(content)
            for chunk_content in chunks:
                all_chunks.append({
                    "content": chunk_content,
                    "metadata": {
                        "source_url": url,
                        "page_title": title.strip() if title else "Untitled"
                    }
                })

    with open("scraped_data.json", 'w', encoding='utf-8') as f:
        json.dump(all_chunks, f, indent=2, ensure_ascii=False)
    
    print(f"\nDone! Saved {len(all_chunks)} chunks to scraped_data.json")

if __name__ == "__main__":
    main()