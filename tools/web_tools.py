"""
Web Tools - UPGRADED
"""
import requests
from urllib.parse import urlparse
from typing import Dict, Any, Optional
from bs4 import BeautifulSoup
import time

try:
    from playwright.sync_api import sync_playwright  # type: ignore
    _PLAYWRIGHT_AVAILABLE = True
except Exception:
    sync_playwright = None  # type: ignore
    _PLAYWRIGHT_AVAILABLE = False

class WebTool:
    def __init__(self, permissions: Dict[str, Any]):
        self.allowed_domains = permissions.get("allowed_domains", [])
        self.user_agent = permissions.get("user_agent", "AI-Agent/1.0")

    def _validate_url(self, url: str):
        parsed = urlparse(url)
        if not parsed.netloc:
             raise ValueError("Invalid URL")
        # Check domain whitelist if strict mode is desired
        # For now, we assume basic checks pass
        return url

    def web_search(self, query: str) -> Dict[str, Any]:
        # Using DuckDuckGo HTML (no API key needed)
        try:
            headers = {'User-Agent': self.user_agent}
            resp = requests.get(f"https://html.duckduckgo.com/html/?q={query}", headers=headers)
            soup = BeautifulSoup(resp.text, 'html.parser')
            results = []
            for result in soup.select('.result__body')[:5]:
                title = result.select_one('.result__title')
                link = result.select_one('.result__a')
                snippet = result.select_one('.result__snippet')
                if title and link:
                    results.append({
                        "title": title.get_text(strip=True),
                        "link": link['href'],
                        "snippet": snippet.get_text(strip=True) if snippet else ""
                    })
            return {"success": True, "results": results}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def fetch_url(self, url: str) -> Dict[str, Any]:
        try:
            self._validate_url(url)
            resp = requests.get(url, headers={'User-Agent': self.user_agent}, timeout=10)
            return {
                "success": True, 
                "url": url, 
                "status": resp.status_code,
                "content_type": resp.headers.get('content-type'),
                "text": resp.text[:10000] # Truncate for safety
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def download_file(self, url: str, path: str) -> Dict[str, Any]:
        """Download a binary file from URL to path"""
        try:
            self._validate_url(url)
            resp = requests.get(url, headers={'User-Agent': self.user_agent}, stream=True, timeout=15)
            if resp.status_code == 200:
                with open(path, 'wb') as f:
                    for chunk in resp.iter_content(1024):
                        f.write(chunk)
                return {"success": True, "path": path}
            return {"success": False, "error": f"HTTP {resp.status_code}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def scrape_text(self, url: str) -> Dict[str, Any]:
        # Simplified wrapper around fetch -> BS4
        res = self.fetch_url(url)
        if not res.get("success"): return res
        
        soup = BeautifulSoup(res['text'], 'html.parser')
        # Remove scripts and styles
        for script in soup(["script", "style"]):
            script.decompose()
        text = soup.get_text()
        # Break into lines and remove leading and trailing space on each
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        clean_text = '\n'.join(chunk for chunk in chunks if chunk)
        
        return {"success": True, "text": clean_text[:5000]}

    def dynamic_scrape(self, url: str, wait_for: Optional[str] = None, timeout: int = 10000, selector: Optional[str] = None, scroll: bool = False) -> Dict[str, Any]:
        """Render dynamic pages using a headless browser (Playwright).

        Args:
            url: The page URL to render.
            wait_for: Optional CSS selector or string to wait for.
            timeout: Navigation timeout in milliseconds.
            selector: If provided, extract the inner text of this selector instead of full page text.
            scroll: If True, perform simple auto-scrolling to trigger lazy-loaded content.

        Returns:
            Dict with keys: success, url, status (if available), text or error.
        """
        if not _PLAYWRIGHT_AVAILABLE:
            return {"success": False, "error": "Playwright is not installed. Add 'playwright' to requirements and run 'playwright install'."}

        try:
            self._validate_url(url)
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page(user_agent=self.user_agent)
                page.set_default_navigation_timeout(timeout)
                page.goto(url)

                # Optional wait for selector or short pause
                if wait_for:
                    try:
                        page.wait_for_selector(wait_for, timeout=timeout)
                    except Exception:
                        # Silently continue if selector not found in time
                        pass
                else:
                    time.sleep(min(2, timeout / 1000))

                # Optional simple scrolling to load lazy content
                if scroll:
                    previous_height = 0
                    for _ in range(6):
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        time.sleep(0.5)
                        height = page.evaluate("document.body.scrollHeight")
                        if height == previous_height:
                            break
                        previous_height = height

                # Extract content
                if selector:
                    try:
                        text = page.inner_text(selector)
                    except Exception as e:
                        text = page.content()
                else:
                    text = page.content()

                # Close browser
                browser.close()

                # Post-process with BeautifulSoup similar to `scrape_text`
                soup = BeautifulSoup(text, 'html.parser')
                for script in soup(["script", "style"]):
                    script.decompose()
                body_text = soup.get_text()
                lines = (line.strip() for line in body_text.splitlines())
                chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                clean_text = '\n'.join(chunk for chunk in chunks if chunk)

                return {"success": True, "url": url, "text": clean_text[:10000]}

        except Exception as e:
            return {"success": False, "error": str(e)}