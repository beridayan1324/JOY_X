#!/usr/bin/env python3
"""Quick test for dynamic_scrape using Playwright (manual run).

Usage:
    pip install -r requirements.txt
    playwright install
    python test_web_dynamic.py
"""
from tools.web_tools import WebTool

if __name__ == '__main__':
    tool = WebTool(permissions={})

    # Basic guard
    try:
        from playwright.sync_api import sync_playwright  # noqa
    except Exception:
        print("Playwright not installed. Install with: pip install playwright && playwright install")
        raise SystemExit(1)

    url = "https://quotes.toscrape.com/js/"
    print(f"Dynamic scraping: {url}")
    res = tool.dynamic_scrape(url, wait_for='div.quote', timeout=15000, selector=None, scroll=True)
    if res.get('success'):
        print("Scraped text preview:\n")
        print(res['text'][:800])
    else:
        print("Error:", res.get('error'))
