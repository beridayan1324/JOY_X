"""
Web Tools with domain whitelisting and safe scraping
"""
import re
import requests
from urllib.parse import urlparse, urljoin
from typing import Dict, Any, List
from bs4 import BeautifulSoup
import time


class WebTool:
    """Safe web access with domain whitelisting"""
    
    def __init__(self, permissions: Dict[str, Any]):
        self.allowed_domains = permissions.get("allowed_domains", [])
        self.max_http_requests = permissions.get("max_http_requests_per_run", 10)
        self.user_agent = permissions.get("user_agent", "AI-Agent/1.0")
        self.request_count = 0
        self.timeout = 10
        self.max_response_size = 5 * 1024 * 1024  # 5MB
    
    def _validate_url(self, url: str) -> str:
        """Validate URL against security rules"""
        parsed = urlparse(url)
        
        # Must have scheme
        if not parsed.scheme:
            raise ValueError(f"URL must include scheme (http:// or https://): {url}")
        
        # Only HTTP/HTTPS
        if parsed.scheme not in ['http', 'https']:
            raise ValueError(f"Only HTTP/HTTPS allowed, got: {parsed.scheme}")
        
        # Must have netloc
        if not parsed.netloc:
            raise ValueError(f"Invalid URL: {url}")
        
        # Block localhost and internal IPs
        blocked_hosts = [
            'localhost', '127.0.0.1', '0.0.0.0',
            '::1', '169.254', '10.', '172.16', '192.168'
        ]
        
        hostname = parsed.netloc.split(':')[0].lower()
        
        for blocked in blocked_hosts:
            if hostname == blocked or hostname.startswith(blocked):
                raise PermissionError(f"Access to localhost/internal IPs is blocked: {hostname}")
        
        # Check if domain is whitelisted (if whitelist is not empty)
        if self.allowed_domains:
            domain_allowed = False
            for allowed_domain in self.allowed_domains:
                if hostname == allowed_domain or hostname.endswith('.' + allowed_domain):
                    domain_allowed = True
                    break
            
            if not domain_allowed:
                raise PermissionError(
                    f"Domain not whitelisted: {hostname}. "
                    f"Allowed: {self.allowed_domains}"
                )
        
        return url
    
    def _check_request_limit(self) -> None:
        """Check if request limit is exceeded"""
        if self.request_count >= self.max_http_requests:
            raise PermissionError(
                f"HTTP request limit exceeded: {self.max_http_requests} requests per run"
            )
    
    def _make_request(self, url: str, method: str = 'GET') -> requests.Response:
        """Make HTTP request with safety checks"""
        self._check_request_limit()
        validated_url = self._validate_url(url)
        
        headers = {
            'User-Agent': self.user_agent,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
        }
        
        self.request_count += 1
        
        response = requests.request(
            method=method,
            url=validated_url,
            headers=headers,
            timeout=self.timeout,
            allow_redirects=True,
            stream=True
        )
        
        # Check content length
        content_length = response.headers.get('content-length')
        if content_length and int(content_length) > self.max_response_size:
            raise ValueError(f"Response too large: {content_length} bytes")
        
        return response
    
    def web_search(self, query: str) -> Dict[str, Any]:
        """
        Search the web using DuckDuckGo HTML
        
        Args:
            query: Search query
            
        Returns:
            dict with success, query, results
        """
        try:
            # Use DuckDuckGo HTML (no JS required)
            search_url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
            
            response = self._make_request(search_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            results = []
            
            # Parse DuckDuckGo results
            for result in soup.find_all('div', class_='result')[:10]:
                title_elem = result.find('a', class_='result__a')
                snippet_elem = result.find('a', class_='result__snippet')
                
                if title_elem:
                    title = title_elem.get_text(strip=True)
                    url = title_elem.get('href', '')
                    
                    # Extract actual URL from DuckDuckGo redirect
                    if url.startswith('/'):
                        url = urljoin('https://html.duckduckgo.com', url)
                    
                    snippet = ""
                    if snippet_elem:
                        snippet = snippet_elem.get_text(strip=True)
                    
                    results.append({
                        "title": title,
                        "url": url,
                        "snippet": snippet
                    })
            
            return {
                "success": True,
                "query": query,
                "results": results,
                "count": len(results)
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def fetch_url(self, url: str) -> Dict[str, Any]:
        """
        Fetch URL content
        
        Args:
            url: URL to fetch
            
        Returns:
            dict with success, url, status_code, content_type, text
        """
        try:
            response = self._make_request(url)
            response.raise_for_status()
            
            content_type = response.headers.get('content-type', '')
            
            # Only accept text content
            if not any(ct in content_type.lower() for ct in ['text/', 'html', 'json', 'xml']):
                return {
                    "success": False,
                    "error": f"Binary content not allowed: {content_type}"
                }
            
            # Read content with size limit
            content = ""
            size = 0
            for chunk in response.iter_content(chunk_size=8192, decode_unicode=True):
                if chunk:
                    size += len(chunk.encode('utf-8'))
                    if size > self.max_response_size:
                        return {
                            "success": False,
                            "error": f"Response exceeds size limit: {self.max_response_size} bytes"
                        }
                    content += chunk
            
            return {
                "success": True,
                "url": response.url,
                "status_code": response.status_code,
                "content_type": content_type,
                "text": content,
                "size_bytes": len(content.encode('utf-8'))
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def scrape_text(self, url: str) -> Dict[str, Any]:
        """
        Scrape clean text content from URL
        
        Args:
            url: URL to scrape
            
        Returns:
            dict with success, url, title, text
        """
        try:
            fetch_result = self.fetch_url(url)
            
            if not fetch_result.get("success"):
                return fetch_result
            
            html_content = fetch_result.get("text", "")
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Remove unwanted elements
            for element in soup(['script', 'style', 'nav', 'header', 'footer', 
                                 'aside', 'iframe', 'noscript']):
                element.decompose()
            
            # Extract title
            title = ""
            title_tag = soup.find('title')
            if title_tag:
                title = title_tag.get_text(strip=True)
            
            # Extract main content
            # Try to find main content areas
            main_content = None
            for selector in ['main', 'article', '[role="main"]', '.content', '#content']:
                main_content = soup.select_one(selector)
                if main_content:
                    break
            
            if not main_content:
                main_content = soup.find('body') or soup
            
            # Get text
            text_lines = []
            for element in main_content.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li']):
                text = element.get_text(strip=True)
                if text:
                    text_lines.append(text)
            
            clean_text = '\n\n'.join(text_lines)
            
            # Limit text length
            max_text_length = 50000  # ~50KB of text
            if len(clean_text) > max_text_length:
                clean_text = clean_text[:max_text_length] + "\n\n[Content truncated...]"
            
            return {
                "success": True,
                "url": fetch_result.get("url"),
                "title": title,
                "text": clean_text,
                "text_length": len(clean_text)
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }