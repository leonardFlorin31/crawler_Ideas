import time
import urllib
import os
import requests
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.wait import WebDriverWait
from selenium.common.exceptions import TimeoutException, WebDriverException
from w3lib.html import get_base_url
from bs4 import BeautifulSoup
import re
from PIL import Image
import io
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def setup_driver():
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
    options.page_load_strategy = 'none'
    return webdriver.Chrome(options=options)


def is_image_url(url: str):
    if not url:
        return False
    url_lower = url.lower()
    return any(ext in url_lower for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico"])


def download_images(img_urls, domain, output_dir="downloaded_images"):

    downloaded_count = 0

    """Download images from URLs. Uses Selenium for SVG files, requests for others."""
    if not img_urls:
        print(f"No images to download for {domain}")
        return

    # Remove duplicates
    img_urls = list(set(img_urls))

    driver = None
    clean_domain = domain.replace("https://", "").replace("http://", "").split("/")[0]

    for idx, url in enumerate(img_urls):
        try:
            ext = url.split(".")[-1].split("?")[0].lower()
            if ext not in ["png", "jpg", "jpeg", "gif", "webp", "svg", "ico"]:
                ext = "png"

            filename = f"{clean_domain}_image_{idx}.{ext}"
            filepath = os.path.join(output_dir, filename)

            # Handle SVG with Selenium
            if ".svg" in url.lower():
                print(f"Downloading SVG: {url}")

                if driver is None:
                    driver = setup_driver()

                html_content = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <style>
                        body {{ margin: 0; padding: 0; background: white; }}
                        img {{ max-width: 100%; height: auto; }}
                    </style>
                </head>
                <body>
                    <img src="{url}" id="targetImage" onerror="this.style.display='none'">
                </body>
                </html>
                """

                driver.set_page_load_timeout(4)
                driver.get("data:text/html;charset=utf-8," + urllib.parse.quote(html_content))
                time.sleep(1)

                try:
                    img_element = driver.find_element("id", "targetImage")
                    screenshot_path = filepath.replace(".svg", ".png")
                    img_element.screenshot(screenshot_path)
                    print(f"Saved: {screenshot_path}")
                    downloaded_count += 1
                except:
                    print(f"Failed to capture: {url}")

            else:
                # Handle other images with requests
                print(f"Downloading: {url}")
                response = requests.get(url, timeout=3, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }, verify=False)

                if response.status_code == 200 and len(response.content) > 0:
                    if url.lower().endswith(".ico") or ".ico" in url.lower():
                        try:
                            # Open ICO directly from bytes
                            img = Image.open(io.BytesIO(response.content))
                            # Change filepath extension to .png
                            png_filepath = filepath.replace(".ico", ".png")
                            # Save as PNG
                            img.save(png_filepath, "PNG")
                            print(f"Saved ICO as PNG: {png_filepath}")
                            image_data = response.content  # For hash computation
                            # No ICO file to delete since we never saved it
                        except Exception as e:
                            print(f"Failed to convert ICO to PNG: {str(e)}")
                            continue
                    else:
                        # Save other formats normally
                        with open(filepath, 'wb') as f:
                            f.write(response.content)
                        print(f"Saved: {filepath}")
                        image_data = response.content

                    downloaded_count += 1
                else:
                    print(f"Failed: {url} (Status {response.status_code})")

        except requests.exceptions.Timeout:
            print(f"Timeout: {url}")
        except Exception as e:
            print(f"Error: {url} - {str(e)}")

    if driver:
        driver.quit()

    print(f"\nDownloaded {downloaded_count}/{len(img_urls)} images to {output_dir}\n")

def extract_all_images(page_source, base_url):
    """Extract all images from page"""
    img_urls = []
    soup = BeautifulSoup(page_source, "html.parser")

    print("=== Extracting from <img> tags ===")
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
        if src:
            full_url = urllib.parse.urljoin(base_url, src)
            if is_image_url(full_url):
                img_urls.append(full_url)
                print(f"Found: {full_url}")

    print("\n=== Extracting from <picture> tags ===")
    for picture in soup.find_all("picture"):
        for source in picture.find_all("source"):
            srcset = source.get("srcset")
            if srcset:
                urls = [url.strip().split()[0] for url in srcset.split(",")]
                for url in urls:
                    full_url = urllib.parse.urljoin(base_url, url)
                    if is_image_url(full_url):
                        img_urls.append(full_url)
                        print(f"Found: {full_url}")

    print("\n=== Extracting from CSS backgrounds ===")
    for tag in soup.find_all(style=True):
        style = tag.get("style", "")
        if "background-image" in style or "background:" in style:
            urls = re.findall(r'url\(["\']?([^"\')]+)["\']?\)', style)
            for url in urls:
                full_url = urllib.parse.urljoin(base_url, url)
                if is_image_url(full_url):
                    img_urls.append(full_url)
                    print(f"Found: {full_url}")

    print("\n=== Extracting from <link> icons ===")
    for link in soup.find_all("link", rel=True):
        rel = link.get("rel")
        if isinstance(rel, list):
            rel = " ".join(rel)
        if any(keyword in rel.lower() for keyword in ["icon", "shortcut", "apple-touch-icon"]):
            href = link.get("href")
            if href:
                full_url = urllib.parse.urljoin(base_url, href)
                img_urls.append(full_url)
                print(f"Found: {full_url}")

    print("\n=== Extracting from OpenGraph ===")
    for meta in soup.find_all("meta", property=True):
        if meta.get("property") in ["og:image", "og:image:url", "og:image:secure_url"]:
            content = meta.get("content")
            if content:
                full_url = urllib.parse.urljoin(base_url, content)
                img_urls.append(full_url)
                print(f"Found: {full_url}")

    return img_urls


def process_domain(domain):
    print(f"\n{'='*80}")
    print(f"Processing: {domain}")
    print(f"{'='*80}")

    driver = None

    if "http" not in domain:
        domain = f"https://{domain}"

    try:
        driver = setup_driver()
        driver.set_page_load_timeout(15)

        driver.get(domain)
        current_url = driver.current_url
        print(f"Loaded: {current_url}\n")

        try:
            wait = WebDriverWait(driver, 5)
            wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        except TimeoutException:
            print("Page load timeout, continuing...\n")

        time.sleep(1)

        page_source = driver.page_source
        base_url = get_base_url(page_source, current_url)

        # Extract and download images
        img_urls = extract_all_images(page_source, base_url)

        if img_urls:
            print(f"\n{'='*80}")
            print(f"TOTAL: Found {len(img_urls)} images")
            print(f"{'='*80}\n")
            download_images(img_urls, domain)
        else:
            print("\nNo images found")

    except TimeoutException:
        print(f"Timeout loading {domain}")
    except WebDriverException as e:
        print(f"WebDriver error: {str(e)[:200]}")
    except Exception as e:
        print(f"Error: {str(e)}")
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass


if __name__ == "__main__":


    domains = pd.read_parquet("logos.snappy.parquet")

    total = len(domains["domain"])
    for idx, domain in enumerate(domains["domain"], 1):
        print(f"\n\n{'#'*80}")
        print(f"[{idx}/{total}] {domain}")
        print(f"{'#'*80}")
        process_domain(domain)