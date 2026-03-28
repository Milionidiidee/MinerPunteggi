import requests
import os
import re
import time

# Configuration
LINKS_FILE = 'linksToRawData.txt'  # The name of your text file
SAVE_FOLDER = './raw_data' # Where you want the files to go

headers = {
    'User-Agent': 'Mozilla/5.0 (Linux; Android 11; SAMSUNG SM-G973U) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/14.2 Chrome/87.0.4280.141 Mobile Safari/537.36'
}

# Create the folder if it doesn't exist
if not os.path.exists(SAVE_FOLDER):
    os.makedirs(SAVE_FOLDER)

def download_files():
    counter = 0
    try:
        with open(LINKS_FILE, 'r') as file:
            links = file.readlines()
            
        for url in links:
            if re.match("^--", url):    # remove comments
                continue
            url = url.strip() # Remove whitespace and newlines
            if not url:
                continue
                
            # Get the filename from the end of the URL
            filename = os.path.join(SAVE_FOLDER, f"{counter}.pdf")
            
            print(f"Downloading: {url}...")
            
            try:
                response = requests.get(url, headers=headers, stream=True)
                response.raise_for_status() # Check for HTTP errors
                
                with open(filename, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                print(f"Success! Saved to {filename}")
                
            except Exception as e:
                print(f"Failed to download {url}. Error: {e}")
            
            counter = counter + 1
            time.sleep(1)

    except FileNotFoundError:
        print(f"Error: The file {LINKS_FILE} was not found.")

if __name__ == "__main__":
    download_files()