# -------------------------------
# Possible Improvements:
# A try except function for both of the just json file functions
# -------------------------------

from dotenv import load_dotenv
import os
import json

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# -------------------------------
# Initial setup
# -------------------------------

# Load secret values from the local .env file.
load_dotenv()


# URL & Token

# Test for showing how output json for a movie looks
#movieID = 969681
#url = f"https://api.themoviedb.org/3/movie/{movieID}"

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


def create_api_session():
    # 1. Create the retry policy: two retries after the original GET attempt.
    retry_policy = Retry(
        total=2,
        connect=2,
        read=2,
        status=2,
        other=0,
        allowed_methods={"GET"},
        status_forcelist=[429, 500, 502, 503, 504],
        backoff_factor=1,
        respect_retry_after_header=True,
        raise_on_status=False,
    )

    # 2. Give the adapter the retry policy.
    adapter = HTTPAdapter(max_retries=retry_policy)

    # 3. Create a session and use this adapter for HTTPS requests.
    session = requests.Session()
    session.mount("https://", adapter)
    return session




# Produces a json data file of the broader movie page for getting movie ids
def get_movie_catalog_page(page_num, *, raise_on_error=False):
    params["page"] = page_num

    # Request
    try:
        # Use the configured session; with closes it after the request/retries.
        with create_api_session() as session:
            response = session.get(url, headers=headers, params=params, timeout=(5,20))
        response.raise_for_status()
        print(response.status_code)
        
    except requests.exceptions.Timeout:
        print("The request exceeded a connection/read waiting time.")
        raise

    except requests.exceptions.HTTPError as error:
        print(f"Catalog request failed with HTTP {error.response.status_code}.")
        if raise_on_error:
            raise
        return None

    except requests.exceptions.RequestException:
        print("Could not reach the API.")
        if raise_on_error:
            raise
        return None

    # Store data as a assessable json file in a variable
    data = response.json()
    return data

# Prodouce a json data file for a specific movie, ran for specific movies credits also (credit is either 0 or 1)
def get_specific_movie(movie_id, credit, *, raise_on_error=False):

    try:
        # Use the configured session for either movie details or credits.
        with create_api_session() as session:
            if credit == 0:
                response = session.get(f"https://api.themoviedb.org/3/movie/{movie_id}", headers=headers, timeout=(5,20))
                response.raise_for_status()
                print(response.status_code)

            elif credit == 1:
                response = session.get(f"https://api.themoviedb.org/3/movie/{movie_id}/credits", headers=headers, timeout=(5,20))
                response.raise_for_status()
                print(response.status_code)
    
    except requests.exceptions.Timeout:
        print("The request exceeded a connection/read waiting time.")
        raise

    except requests.exceptions.HTTPError as error:
        print(f"Movie {movie_id} request failed with HTTP {error.response.status_code}.")
        if raise_on_error:
            raise
        return None

    except requests.exceptions.RequestException:
        print("Could not reach the API.")
        if raise_on_error:
            raise
        return None

    data = response.json()
    return data


# Optional terminal preview — run: python -m backend.data_ingestion.clients.tmdb_client
# Safe to leave here: ingestion imports do not execute this block.
# Remove this entire block whenever you no longer need it.
if __name__ == "__main__":
    preview = "movie"  # Choose "movie", "credits", or "catalog".
    movie_id = 969681
    page_number = 1

    if preview == "catalog":
        data = get_movie_catalog_page(page_number)
    elif preview == "movie":
        data = get_specific_movie(movie_id, 0)
    elif preview == "credits":
        data = get_specific_movie(movie_id, 1)
    else:
        raise ValueError('preview must be "movie", "credits", or "catalog"')

    if data is not None:
        print(json.dumps(data, indent=2, ensure_ascii=False))

    



    

        

            



        



