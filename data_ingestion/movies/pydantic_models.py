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


class ProductionCountry(BaseModel):
    iso_3166_1: str
    name: str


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

    # Countries
    production_countries: list[ProductionCountry]

    # Languages
    spoken_languages: list[SpokenLanguages]


# Movel for Credits(Trying the outer model method)
class CrewMember(BaseModel):
    name: str
    department: str
    job: str


class CastMember(BaseModel):
    name: str
    popularity: float
    department: str
    job: str
    known_for_department: str


class MovieCredits(BaseModel):
    id: int
    cast: list[CastMember]
    crew: list[CrewMember]
