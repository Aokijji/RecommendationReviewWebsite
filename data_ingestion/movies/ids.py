from api.tmdb_client import get_movie_catalog_page
from data_ingestion.movies.pydantic_models import MovieId


# -------------------------------
# 1. Gather the IDs from the broad TMDB page
# -------------------------------

# Gather IDs from a page at time
# 1. In a loop that loops for how ever many movies i want
# 2. Store IDs in a list, check if ID was already added, if so dont add
# 3. To go to the next page a new request needs to be sent with updated parameters

def pull_movie_ids():
    movie_ids = []

    for page_num in range(1,30):
        # Request and pydantic object setup
        data_id = get_movie_catalog_page(page_num)

        if not data_id:
            continue


        # Inner loop to loop through unpacked json and pull IDs
        # ID is your attribute, still have to operate with results list and dictionaries
        # loop through the results list,
        for movie in data_id["results"]: # results produces dictionaries as for each element(structured like this with no full json model)
            results_dict = MovieId(**movie) # unpacked dicitionary element
            movie_ids.append(results_dict.id) # Add id to movie_ids list

    return movie_ids
