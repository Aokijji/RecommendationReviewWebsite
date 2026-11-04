from datetime import date
from pydantic import BaseModel


# -------------------------------
# PYDANTIC SETUP
# 1. Create sub models for the master model
# 2. Create a Master model that uses the sub-models
# -------------------------------

# ID Model(No outer model used)
class MovieId(BaseModel):
    id: int


# Specific Movie Model
class Genre(BaseModel):
    id: int
    name: str


class ProductionCompany(BaseModel):
    id: int
    name: str
    logo_path: str | None
    origin_country: str


class SpokenLanguages(BaseModel):
    english_name: str
    iso_639_1: str
    name: str


class MovieInfo(BaseModel):
    # Movies table
    original_title: str
    original_language: str
    release_date: date
    overview: str
    poster_path: str

    # Genres
    genres: list[Genre]

    # Origin countries are code strings, e.g. ["US"], not nested objects.
    origin_country: list[str]

    # Production companies are objects; origin countries above are strings.
    production_companies: list[ProductionCompany]

    # Languages
    spoken_languages: list[SpokenLanguages]


# Movel for Credits(Trying the outer model method)
class CrewMember(BaseModel):
    id: int  # TMDB person ID for matching and caching.
    name: str
    department: str
    job: str


class CastMember(BaseModel):
    id: int  # TMDB person ID for matching and caching.
    name: str
    popularity: float
    known_for_department: str


class MovieCredits(BaseModel):
    id: int
    cast: list[CastMember]
    crew: list[CrewMember]
