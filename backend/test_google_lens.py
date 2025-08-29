"""
Test Google Lens directly
"""
import asyncio
from pathlib import Path
import sys
import os
import time

sys.path.insert(0, '.')

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from app.core.config import settings

def main():
    """Test Google Lens directly"""
    print("=== Google Lens Test ===")
    
    # Set up Chrome options
    options = Options()
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    
    if settings.CHROME_PATH and Path(settings.CHROME_PATH).exists():
        options.binary_location = settings.CHROME_PATH
    
    # Start browser
    driver = webdriver.Chrome(options=options)
    
    try:
        # Go directly to Google Lens
        print("\n1. Opening Google Lens...")
        driver.get("https://lens.google.com/")
        time.sleep(3)
        
        # Take screenshot
        driver.save_screenshot("debug_lens_1_homepage.png")
        print("   Saved: debug_lens_1_homepage.png")
        
        # Find upload button/input
        print("\n2. Looking for upload input...")
        file_input = None
        
        # Try to find file input
        try:
            file_inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            print(f"   Found {len(file_inputs)} file inputs")
            if file_inputs:
                file_input = file_inputs[0]
        except Exception as e:
            print(f"   Error: {e}")
        
        if file_input:
            # Upload image
            test_image = "uploads/5/234c4088-535c-43d6-bc59-faac5692096f.jpg"
            abs_path = str(Path(test_image).absolute())
            print(f"\n3. Uploading image: {abs_path}")
            file_input.send_keys(abs_path)
            
            # Wait for results
            print("\n4. Waiting for results...")
            time.sleep(5)
            
            # Take screenshot of results
            driver.save_screenshot("debug_lens_2_results.png")
            print("   Saved: debug_lens_2_results.png")
            
            # Analyze results
            print("\n5. Analyzing page content...")
            
            # Count all images
            all_images = driver.find_elements(By.TAG_NAME, "img")
            print(f"   Total images on page: {len(all_images)}")
            
            # Look for result containers
            result_containers = [
                "div[role='listitem']",
                "div[data-ri]",
                "div.islrc",
                "a[href*='/imgres']",
                "div[jsname]",
                "div.ivg-i",
                "div.PNCib",
                "div[data-id]"
            ]
            
            for selector in result_containers:
                elems = driver.find_elements(By.CSS_SELECTOR, selector)
                if elems:
                    print(f"   Found {len(elems)} elements with selector: {selector}")
            
            # Sample first few images
            print("\n6. First 5 images:")
            for i, img in enumerate(all_images[:5]):
                src = img.get_attribute('src')
                alt = img.get_attribute('alt')
                classes = img.get_attribute('class')
                print(f"   {i+1}. src: {src[:50]}... alt: {alt} class: {classes}")
        else:
            print("   ✗ No file input found!")
        
        input("\nPress Enter to close browser...")
        
    finally:
        driver.quit()
        print("\nTest complete!")

if __name__ == "__main__":
    main()
