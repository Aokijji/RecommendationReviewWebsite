
# -------------------------------
# Initial setup
# -------------------------------

import os

import requests
from dotenv import load_dotenv
from pydantic import BaseModel

# Load secret values from the local .env file.
load_dotenv()

# URL & Token
url = "https://api.themoviedb.org/3/movie/popular"
token = os.getenv("TMDB_BEARER_TOKEN")

if not token:
    raise ValueError(
        "TMDB_BEARER_TOKEN is missing. Add it to the .env file in this project folder."
    )

# Token header to send with request
headers = {
    "Authorization" : f"Bearer {token}"
}

# Request
try:
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    print(response.status_code)

except requests.exceptions.HTTPError:
    print("API rejected the request. Check your token.")

except requests.exceptions.RequestException:
    print("Could not reach the API.")

# Store data as a assessable json file in a variable
data = response.json()
print(data)

# -------------------------------
# PYDANTIC SETUP
# 1. Create sub models for the master model
# 2. Create a Master model that uses the sub-models
# -------------------------------


class MovieId(BaseModel):
    id: int




# -------------------------------
# Movie ID and Name indetifer 
# 1. First you need a script that reads the id and title name and loads it into your tables
# 2. For every page, you will have to update the paramaters meaning a loop to cycle needs to be established
# -------------------------------

# -------------------------------
# Fill out other tables like actors
# 1. When a movie is clicked on, the path changes and you have access to all the information about the move
# 2. Using the IDs from the standard page, we can loop through the ids, updating the url and pulling information about the specific movie
# -------------------------------


