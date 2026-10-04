# -------------------------------
# Possible Improvements:
# A try except function for both of the just json file functions
# -------------------------------

from dotenv import load_dotenv
import os

import requests


# -------------------------------
# Initial setup
# -------------------------------

# Load secret values from the local .env file.
load_dotenv()


# URL & Token

# Test for showing how output json for a movie looks
# movieID = 969681
# url = f"https://api.themoviedb.org/3/movie/{movieID}"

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

# Produces a json data file of the broader movie page for getting movie ids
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

# Prodouce a json data file for a specific movie, ran for specific movies credits also (credit is either 0 or 1)
def get_specific_movie(movie_id, credit):

    try:
        if credit == 0:
            response = requests.get(f"https://api.themoviedb.org/3/movie/{movie_id}", headers=headers)
            response.raise_for_status()
            print(response.status_code)

        elif credit == 1:
            response = requests.get(f"https://api.themoviedb.org/3/movie/{movie_id}/credits", headers=headers)
            response.raise_for_status()
            print(response.status_code)
    

    except requests.exceptions.HTTPError:
        print("API rejected the request. Check your token.")
        return None

    except requests.exceptions.RequestException:
            print("Could not reach the API.")
            return None

    data = response.json()
    return data



    



    

        

            



        



