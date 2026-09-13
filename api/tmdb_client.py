from dotenv import load_dotenv
import os

import requests


# -------------------------------
# Initial setup
# -------------------------------

# Load secret values from the local .env file.
load_dotenv()

# URL & Token
# url = f"https://api.themoviedb.org/3/movie/{movieID}"
# url = f"https://api.themoviedb.org/3/movie/{movieID}/credits" # structure for credits(Directing, actors, writers,etc)
url = f"https://api.themoviedb.org/3/movie/popular"
token = os.getenv("TMDB_BEARER_TOKEN")

if not token:
    raise ValueError(
        "TMDB_BEARER_TOKEN is missing. Add it to the .env file in this project folder."
    )

# Token header to send with request
headers = {
    "Authorization": f"Bearer {token}"
}

# URL parameters for Id loop
params = {
    "page": 1,
    "language": "en-US"
}


def get_movie_catalog_page(page_num):
    params["page"] = page_num

    # Request
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        print(response.status_code)

    except requests.exceptions.HTTPError:
        print("API rejected the request. Check your token.")
        return None

    except requests.exceptions.RequestException:
        print("Could not reach the API.")
        return None

    # Store data as a assessable json file in a variable
    data = response.json()
    return data
