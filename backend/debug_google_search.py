"""
Debug Google Images search
"""
import asyncio
from pathlib import Path
import sys
import os

# Ensure we're in the right directory
sys.path.insert(0, '.')

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from app.core.config import settings

def main():
    """Debug Google Images search"""
    print("=== Google Images Debug ===")
    
    # Set up Chrome options
    options = Options()
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--enable-extensions')
    
    # Use user profile to access extensions
    user_data_dir = Path.home() / "AppData" / "Local" / "Google" / "Chrome" / "User Data"
    if user_data_dir.exists():
        options.add_argument(f'--user-data-dir={user_data_dir}')
        options.add_argument('--profile-directory=Default')
    
    if settings.CHROME_PATH and Path(settings.CHROME_PATH).exists():
        options.binary_location = settings.CHROME_PATH
    
    # Start browser
    driver = webdriver.Chrome(options=options)
    
    try:
        # Go to Google Images
        print("\n1. Opening Google Images...")
        driver.get("https://images.google.com/")
        driver.implicitly_wait(5)
        
        # Take screenshot
        driver.save_screenshot("debug_1_homepage.png")
        print("   Saved: debug_1_homepage.png")
        
        # Look for camera button
        print("\n2. Looking for camera button...")
        camera_found = False
        camera_selectors = [
            "[aria-label*='Search by image']",
            "[aria-label*='搜图']",
            "[aria-label*='图片搜索']",
            "[aria-label*='按图片搜索']",
            "div[aria-label*='Search by image']",
            "button[aria-label*='Search by image']",
            "[class*='Gdd5U']",  # Camera icon class
            "div.Gdd5U",
            "[data-tooltip*='Search by image']"
        ]
        
        for selector in camera_selectors:
            try:
                elem = driver.find_element(By.CSS_SELECTOR, selector)
                print(f"   ✓ Found with selector: {selector}")
                print(f"     Tag: {elem.tag_name}")
                print(f"     Class: {elem.get_attribute('class')}")
                print(f"     Aria-label: {elem.get_attribute('aria-label')}")
                camera_found = True
                break
            except:
                continue
        
        if not camera_found:
            print("   ✗ Camera button not found!")
            print("\n3. Examining page structure...")
            
            # Try to find any elements with camera-related attributes
            all_divs = driver.find_elements(By.TAG_NAME, "div")
            for div in all_divs[:50]:  # Check first 50 divs
                aria_label = div.get_attribute("aria-label")
                if aria_label and ("image" in aria_label.lower() or "camera" in aria_label.lower()):
                    print(f"   Found div with aria-label: {aria_label}")
                    print(f"     Class: {div.get_attribute('class')}")
        
        # Check if extension is working
        print("\n4. Checking for extension...")
        try:
            # Try right-click context menu
            from selenium.webdriver.common.action_chains import ActionChains
            actions = ActionChains(driver)
            
            # Find an image element to right-click
            img_elem = driver.find_element(By.TAG_NAME, "img")
            actions.context_click(img_elem).perform()
            driver.save_screenshot("debug_2_rightclick.png")
            print("   Saved: debug_2_rightclick.png")
            
        except Exception as e:
            print(f"   Error checking extension: {e}")
        
        print("\n5. Page source preview:")
        source = driver.page_source
        if "Search by image" in source:
            print("   ✓ 'Search by image' found in page source")
        else:
            print("   ✗ 'Search by image' NOT found in page source")
            
        input("Press Enter to close browser...")
        
    finally:
        driver.quit()
        print("\nDebug complete!")

if __name__ == "__main__":
    main()
