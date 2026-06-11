from fastapi import FastAPI
import uvicorn
import random
import requests
from bs4 import BeautifulSoup
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials

print("--> Starting Python script...")

app = FastAPI()

# --- SPOTIFY SETUP ---
SPOTIFY_CLIENT_ID = '287e06b31fde4dceb164929081b9c362'
SPOTIFY_CLIENT_SECRET = '6e5ae1dc56294fcaa6c12e9541dd3220'

print("--> Setting up Spotify credentials...")
auth_manager = SpotifyClientCredentials(
    client_id=SPOTIFY_CLIENT_ID,
    client_secret=SPOTIFY_CLIENT_SECRET
)
sp = spotipy.Spotify(auth_manager=auth_manager)
print("--> Spotify setup complete!")

def scrape_billboard_year(year):
    """Scrapes Wikipedia's Billboard Year-End charts with headers and a fallback parser."""
    url = f"https://en.wikipedia.org/wiki/Billboard_Year-End_Hot_100_singles_of_{year}"
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=5)
        if response.status_code != 200:
            return []
            
        soup = BeautifulSoup(response.text, 'html.parser')
        songs = []
        
        table = soup.find('table', {'class': 'wikitable'}) or soup.find('table')
        if not table:
            return []
            
        rows = table.find_all('tr')[1:]
        for row in rows:
            cols = row.find_all(['th', 'td'])
            if len(cols) >= 3:
                title_text = cols[1].get_text(strip=True).replace('"', '')
                artist_text = cols[2].get_text(strip=True)
                
                if title_text and artist_text:
                    songs.append((title_text, artist_text))
                    
        return songs
    except Exception as e:
        print(f"Scraper error: {e}")
        return []

@app.get("/")
def read_root():
    return {"status": "success", "message": "Backend is online!"}

@app.get("/api/song-generations/{decade}")
def get_decade_song(decade: int):
    # Pick a random year within the chosen decade
    year = decade + random.randint(0, 9)
    
    # Scrape the Billboard list for that year
    songs = scrape_billboard_year(year)
    if not songs:
        return {"error": f"Could not scrape data for {year}"}
        
    # Pick a random song from the top 100
    title, artist = random.choice(songs)
    
    # Search Spotify for the track info
    query = f"track:{title} artist:{artist}"
    
    try:
        results = sp.search(q=query, type='track', limit=1)
    except Exception as e:
        return {
            "error": f"Spotify API issue: {e}", 
            "scraped_title": title, 
            "scraped_artist": artist, 
            "spotify_found": False
        }

    track_info = {
        "year": year, 
        "scraped_title": title, 
        "scraped_artist": artist, 
        "spotify_found": False
    }
    
    # If Spotify has the song, append the rich metadata safely
    if results['tracks']['items']:
        track = results['tracks']['items'][0]
        track_info.update({
            "spotify_found": True,
            "spotify_title": track['name'],
            "spotify_artist": track['artists'][0]['name'],
            "album_art": track['album']['images'][0]['url'] if track['album']['images'] else None,
            "preview_url": track.get('preview_url'),  # Safely using .get() to prevent KeyErrors
            "spotify_url": track['external_urls']['spotify']
        })
        
    return track_info

if __name__ == "__main__":
    print("--> Launching Uvicorn server on port 8000...")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
