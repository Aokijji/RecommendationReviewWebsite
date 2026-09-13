
from data_ingestion.movies.pydantic_models import (
    CastMember,
    CrewMember,
    Genre,
    MovieCredits,
    MovieId,
    MovieInfo,
    ProductionCountry,
    SpokenLanguages,
)

# Importing ids for insertion process
from data_ingestion.movies.ids import pull_movie_ids

# Insert into Database
movie_ids = pull_movie_ids()

for TMBD_ID in movie_ids:
    pass


