import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import time
import json
from collections import deque
import logging
from typing import Dict, List, Set
import re
import PyPDF2
from io import BytesIO

# Global configuration
MAX_DEPTH = 10  # Change this to control crawling depth

class WebCrawler:
    def __init__(self, start_url: str, max_pages: int = 100):
        """
        Initialize the web crawler.
        
        Args:
            start_url: The starting URL to crawl
            max_pages: Maximum number of pages to crawl
        """
        self.start_url = start_url
        self.max_pages = max_pages
        
        # Extract domain from start URL
        self.start_domain = urlparse(start_url).netloc
        
        # Data structures for crawling
        self.visited_urls: Set[str] = set()
        self.crawled_data: List[Dict] = []
        self.url_queue = deque([(start_url, 0)])  # (url, depth)
        
        # Setup session with headers
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Web Crawler) AppleWebKit/537.36'
        })
        
        # Setup logging to file
        log_filename = f"crawler_log_{int(time.time())}.txt"
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_filename, encoding='utf-8'),
                logging.StreamHandler()  # Keep minimal console output
            ]
        )
        self.logger = logging.getLogger(__name__)
        
        # Reduce console noise - only show progress
        logging.getLogger().handlers[1].setLevel(logging.WARNING)
        
        self.logger.info(f"Crawler started - logging to {log_filename}")
        self.logger.info(f"Target domain: {self.start_domain}")

    def is_valid_url(self, url: str) -> bool:
        """Check if URL is valid and should be crawled."""
        try:
            parsed = urlparse(url)
            
            # Check if it's a valid HTTP/HTTPS URL
            if parsed.scheme not in ['http', 'https']:
                return False
            
            # Only crawl same domain
            if parsed.netloc != self.start_domain:
                return False
            
            # Skip common file extensions except PDFs and document viewers
            skip_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.zip', 
                             '.doc', '.docx', '.xls', '.xlsx', '.mp4', '.mp3', 
                             '.avi', '.mov', '.wmv'}
            
            # Don't skip URLs that might be document viewers or PDFs
            # These often don't have file extensions but serve documents
            if any(url.lower().endswith(ext) for ext in skip_extensions):
                return False
            
            # Skip fragments and certain query parameters that don't lead to new content
            if '#' in url:
                url_without_fragment = url.split('#')[0]
                if url_without_fragment in [u.split('#')[0] for u in self.visited_urls]:
                    return False
            
            return True
        except Exception as e:
            return False

    def extract_pdf_text(self, response) -> str:
        """Extract text from PDF content."""
        try:
            pdf_file = BytesIO(response.content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            text = ""
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
            
            return text.strip()
        except Exception as e:
            self.logger.error(f"Error extracting PDF text: {e}")
            return ""

    def extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """Extract all valid links from the page."""
        links = []
        all_links_found = []
        skipped_visited = []
        skipped_invalid = []
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            # Convert relative URLs to absolute
            full_url = urljoin(base_url, href)
            all_links_found.append(full_url)
            
            if full_url in self.visited_urls:
                skipped_visited.append(full_url)
            elif not self.is_valid_url(full_url):
                skipped_invalid.append(full_url)
            else:
                links.append(full_url)
        
        self.logger.info(f"LINK EXTRACTION for {base_url}:")
        self.logger.info(f"  Total links found: {len(all_links_found)}")
        self.logger.info(f"  Valid new links: {len(links)}")
        self.logger.info(f"  Already visited: {len(skipped_visited)}")
        self.logger.info(f"  Invalid/rejected: {len(skipped_invalid)}")
        
        # Show first few of each category
        if links:
            self.logger.info(f"  First few valid links: {links[:3]}")
        if skipped_visited:
            self.logger.info(f"  First few already visited: {skipped_visited[:3]}")
        if skipped_invalid:
            self.logger.info(f"  First few invalid: {skipped_invalid[:3]}")
        
        return links

    def extract_content(self, soup: BeautifulSoup, url: str) -> Dict:
        """Extract all text content from the page."""
        # Get title
        title = soup.find('title')
        title_text = title.get_text().strip() if title else ''
        
        # Get meta description
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        description = meta_desc.get('content', '') if meta_desc else ''
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "footer", "aside"]):
            script.decompose()
        
        # Extract ALL text content
        all_text = soup.get_text()
        
        # Clean up the text - remove extra whitespace and empty lines
        lines = [line.strip() for line in all_text.splitlines()]
        clean_text = '\n'.join(line for line in lines if line)
        
        # Get headings separately for structure
        headings = []
        for i in range(1, 7):  # h1 to h6
            for heading in soup.find_all(f'h{i}'):
                headings.append({
                    'level': i,
                    'text': heading.get_text().strip()
                })
        
        return {
            'url': url,
            'title': title_text,
            'description': description,
            'headings': headings,
            'full_text': clean_text,
            'word_count': len(clean_text.split()) if clean_text else 0
        }

    def crawl_page(self, url: str) -> tuple:
        """Crawl a single page and return (content, links)."""
        try:
            self.logger.info(f"Crawling: {url}")
            
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            
            content_type = response.headers.get('content-type', '').lower()
            
            # Handle PDF files (both direct PDFs and PDF responses)
            if url.lower().endswith('.pdf') or 'application/pdf' in content_type:
                pdf_text = self.extract_pdf_text(response)
                if pdf_text:
                    content = {
                        'url': url,
                        'title': url.split('/')[-1] if url.endswith('.pdf') else 'PDF Document',
                        'description': 'PDF Document',
                        'headings': [],
                        'full_text': pdf_text,
                        'word_count': len(pdf_text.split()) if pdf_text else 0
                    }
                    return content, []  # PDFs don't contain links to follow
                return None, []
            
            # Handle HTML content (including document viewers that return HTML)
            if 'text/html' in content_type or not content_type:
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Extract content and links
                content = self.extract_content(soup, url)
                links = self.extract_links(soup, url)
                
                return content, links
            
            # Skip other content types
            self.logger.warning(f"Skipping unsupported content type {content_type}: {url}")
            return None, []
            
        except requests.RequestException as e:
            self.logger.error(f"Error crawling {url}: {e}")
            return None, []
        except Exception as e:
            self.logger.error(f"Unexpected error crawling {url}: {e}")
            return None, []

    def crawl(self):
        """Main crawling method."""
        self.logger.info(f"Starting crawl from: {self.start_url}")
        self.logger.info(f"Max depth: {MAX_DEPTH}, Max pages: {self.max_pages}")
        
        pages_crawled = 0
        
        while self.url_queue and pages_crawled < self.max_pages:
            current_url, depth = self.url_queue.popleft()
            
            # Print progress to console (not logged to file)
            print(f"Progress: {pages_crawled}/{self.max_pages} pages crawled, queue size: {len(self.url_queue)}")
            
            self.logger.info(f"Processing from queue: {current_url} (depth {depth})")
            
            # Skip if already visited or depth exceeded
            if current_url in self.visited_urls:
                self.logger.info(f"SKIPPED - already visited: {current_url}")
                continue
            if depth > MAX_DEPTH:
                self.logger.info(f"SKIPPED - depth {depth} > max {MAX_DEPTH}: {current_url}")
                continue
            
            # Mark as visited
            self.visited_urls.add(current_url)
            
            # Crawl the page
            content, links = self.crawl_page(current_url)
            
            if content:
                content['depth'] = depth
                content['crawl_timestamp'] = time.time()
                self.crawled_data.append(content)
                pages_crawled += 1
                
                self.logger.info(f"Extracted {content['word_count']} words from {current_url}")
                
                # Add new links to queue if not at max depth
                if depth < MAX_DEPTH:
                    links_added = 0
                    for link in links:
                        if link not in self.visited_urls:
                            self.url_queue.append((link, depth + 1))
                            links_added += 1
                    self.logger.info(f"Added {links_added} new links to queue (depth {depth + 1})")
                    self.logger.info(f"Queue size now: {len(self.url_queue)}")
                else:
                    self.logger.info(f"At max depth {MAX_DEPTH}, not adding links to queue")
            
            # No delay - crawl as fast as possible
        
        print(f"\nCrawl completed! Check the log file for details.")
        self.logger.info(f"Crawl completed. Processed {pages_crawled} pages.")
        self.logger.info(f"Final queue size: {len(self.url_queue)}")
        if self.url_queue:
            remaining_urls = [f"{url} (depth {depth})" for url, depth in list(self.url_queue)[:10]]
            self.logger.info(f"First 10 remaining URLs in queue: {remaining_urls}")

    def save_to_json(self, filename: str = 'crawl_results.json'):
        """Save crawled data to JSON file."""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump({
                    'crawl_info': {
                        'start_url': self.start_url,
                        'max_depth': MAX_DEPTH,
                        'total_pages': len(self.crawled_data),
                        'crawl_date': time.ctime()
                    },
                    'pages': self.crawled_data
                }, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"JSON results saved to {filename}")
        except Exception as e:
            self.logger.error(f"Error saving JSON results: {e}")

    def save_to_text(self, filename: str = 'crawl_results.txt'):
        """Save crawled data to a readable text file."""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"WEB CRAWL RESULTS\n")
                f.write(f"{'='*50}\n")
                f.write(f"Start URL: {self.start_url}\n")
                f.write(f"Max Depth: {MAX_DEPTH}\n")
                f.write(f"Total Pages: {len(self.crawled_data)}\n")
                f.write(f"Crawl Date: {time.ctime()}\n")
                f.write(f"{'='*50}\n\n")
                
                for i, page in enumerate(self.crawled_data, 1):
                    f.write(f"PAGE {i}: {page['title']}\n")
                    f.write(f"URL: {page['url']}\n")
                    f.write(f"Depth: {page['depth']}\n")
                    f.write(f"Word Count: {page['word_count']}\n")
                    
                    if page['description']:
                        f.write(f"Description: {page['description']}\n")
                    
                    if page['headings']:
                        f.write(f"\nHeadings:\n")
                        for heading in page['headings']:
                            f.write(f"  H{heading['level']}: {heading['text']}\n")
                    
                    f.write(f"\nFull Text Content:\n")
                    f.write(f"{'-'*30}\n")
                    f.write(f"{page['full_text']}\n")
                    f.write(f"\n{'='*80}\n\n")
            
            self.logger.info(f"Text results saved to {filename}")
        except Exception as e:
            self.logger.error(f"Error saving text results: {e}")

    def chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
        """Split text into overlapping chunks for better RAG performance."""
        if not text:
            return []
        
        words = text.split()
        
        # If text is shorter than chunk size, return as single chunk
        if len(words) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(words):
            # Calculate end position
            end = min(start + chunk_size, len(words))
            
            # Extract chunk words
            chunk_words = words[start:end]
            chunk_text = ' '.join(chunk_words)
            
            # Only add non-empty chunks
            if chunk_text.strip():
                chunks.append(chunk_text)
            
            # Break if we've reached the end
            if end >= len(words):
                break
            
            # Move start position with overlap
            start = end - overlap
            
            # Ensure we don't go backwards
            if start <= 0:
                start = end
        
        return chunks

    def save_for_rag(self, filename: str = 'rag_ready_chunks.jsonl'):
        """Save data in RAG-optimized format with text chunking."""
        try:
            chunk_count = 0
            with open(filename, 'w', encoding='utf-8') as f:
                for page in self.crawled_data:
                    # Split content into chunks for better RAG performance
                    chunks = self.chunk_text(page['full_text'], chunk_size=1000, overlap=200)
                    
                    # Debug logging
                    original_words = len(page['full_text'].split()) if page['full_text'] else 0
                    self.logger.info(f"Page '{page['title']}': {original_words} words -> {len(chunks)} chunks")
                    
                    for i, chunk in enumerate(chunks):
                        if chunk.strip():  # Only save non-empty chunks
                            chunk_word_count = len(chunk.split())
                            rag_entry = {
                                'id': f"{abs(hash(page['url']))}_{i}",
                                'url': page['url'],
                                'title': page['title'],
                                'chunk_index': i,
                                'total_chunks': len(chunks),
                                'content': chunk.strip(),
                                'metadata': {
                                    'word_count': chunk_word_count,
                                    'depth': page['depth'],
                                    'page_title': page['title'],
                                    'source_url': page['url'],
                                    'headings': [h['text'] for h in page['headings']]
                                }
                            }
                            f.write(json.dumps(rag_entry, ensure_ascii=False) + '\n')
                            chunk_count += 1
                            
                            # Debug: warn about large chunks
                            if chunk_word_count > 1200:
                                self.logger.warning(f"Large chunk detected: {chunk_word_count} words in chunk {i} of {page['url']}")
            
            self.logger.info(f"RAG-ready data saved to {filename} ({chunk_count} total chunks)")
        except Exception as e:
            self.logger.error(f"Error saving RAG data: {e}")

    def save_results(self, json_filename: str = 'crawl_results.json', 
                    text_filename: str = 'crawl_results.txt', 
                    rag_filename: str = 'rag_ready_chunks.jsonl'):
        """Save results in JSON, text, and RAG-optimized formats."""
        self.save_to_json(json_filename)
        self.save_to_text(text_filename)
        self.save_for_rag(rag_filename)

    def get_summary(self) -> Dict:
        """Get a summary of the crawl results."""
        if not self.crawled_data:
            return {'message': 'No data crawled'}
        
        total_words = sum(page['word_count'] for page in self.crawled_data)
        domains = set(urlparse(page['url']).netloc for page in self.crawled_data)
        
        return {
            'total_pages': len(self.crawled_data),
            'total_words': total_words,
            'unique_domains': len(domains),
            'domains': list(domains),
            'avg_words_per_page': total_words / len(self.crawled_data) if self.crawled_data else 0
        }


# Example usage
if __name__ == "__main__":
    # Configuration - Change MAX_DEPTH at the top of the file
    START_URL = "https://www.provo.gov/"  # Provo.gov root
    MAX_PAGES = 200  # Increased for depth 10
    
    print(f"Starting web crawler...")
    print(f"Target: {START_URL}")
    print(f"Max depth: {MAX_DEPTH}")
    print(f"Max pages: {MAX_PAGES}")
    print(f"Detailed logs will be saved to a file...")
    
    # Create and run crawler
    crawler = WebCrawler(
        start_url=START_URL,
        max_pages=MAX_PAGES
    )
    
    # Start crawling
    crawler.crawl()
    
    # Save results in all formats (including RAG-optimized)
    crawler.save_results('provo_crawl_results.json', 'provo_crawl_results.txt', 'provo_rag_chunks.jsonl')
    
    # Print summary
    summary = crawler.get_summary()
    print("\n" + "="*50)
    print("CRAWL SUMMARY:")
    print(f"Pages crawled: {summary['total_pages']}")
    print(f"Total words extracted: {summary['total_words']:,}")
    print(f"Average words per page: {summary['avg_words_per_page']:.1f}")
    print("="*50)
    
    # Print first few results
    print("\nFirst few pages crawled:")
    for i, page in enumerate(crawler.crawled_data[:5]):
        print(f"{i+1}. {page['title']} (depth {page['depth']})")
        print(f"   {page['url']}")
        print(f"   Words: {page['word_count']}, Headings: {len(page['headings'])}")
        print()
    
    print(f"Check the log file for detailed crawling information!")
    print(f"Results saved to: provo_crawl_results.json, provo_crawl_results.txt, provo_rag_chunks.jsonl")