from pydantic import ValidationError
from requests.exceptions import RequestException

from backend.data_ingestion.clients.tmdb_client import get_movie_catalog_page
from backend.data_ingestion.movies.failures import failure_details
from backend.data_ingestion.movies.pydantic_models import MovieId


CATALOG_PAGES = range(1, 30)


# -------------------------------
# 1. Gather the IDs from the broad TMDB page and store them in a list
# -------------------------------

def pull_movie_ids(pages=CATALOG_PAGES, *, page_failures=None):
    movie_ids = []
    failed_pages = []
    if page_failures is None:
        page_failures = {}

    for page_num in pages:
        # 1.1. Request the page and record any failure left after the API retries.
        try:
            data_id = get_movie_catalog_page(page_num, raise_on_error=True)
        except RequestException as error:
            failed_pages.append(page_num)
            page_failures[page_num] = failure_details(error)
            continue

        if not isinstance(data_id, dict) or not isinstance(data_id.get("results"), list):
            failed_pages.append(page_num)
            page_failures[page_num] = {"error_type": "InvalidCatalogResponse"}
            continue

        # 1.2. Validate every movie ID before adding this page to the main list.
        # An empty results list is a successful page with zero movies.
        try:
            page_movie_ids = []
            for movie in data_id["results"]:
                results_dict = MovieId.model_validate(movie)
                page_movie_ids.append(results_dict.id)
        except ValidationError as error:
            failed_pages.append(page_num)
            page_failures[page_num] = failure_details(error)
            continue

        movie_ids.extend(page_movie_ids)

    # 1.3. Give the runner both the IDs to import and the pages it missed.
    return movie_ids, failed_pages
