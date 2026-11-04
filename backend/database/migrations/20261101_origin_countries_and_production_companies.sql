-- Target: local rr_database_test.
-- Apply once. Countries and MovieCountries must be empty: production-country
-- relationships cannot be relabeled as movie origins without refetching data.
-- Existing movie rows are not changed; new relationships require ingestion.

ALTER TABLE Countries
    ADD COLUMN country_code CHAR(2) NOT NULL,
    ADD CONSTRAINT uq_countries_country_code UNIQUE (country_code);

RENAME TABLE MovieCountries TO MovieOriginCountries;

CREATE TABLE ProductionCompanies (
    company_id INT AUTO_INCREMENT PRIMARY KEY,
    tmdb_company_id INT NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    logo_path VARCHAR(500),
    -- Company's own origin; not the movie's origin. TMDB can supply an empty code.
    origin_country CHAR(2)
);

CREATE TABLE MovieProductionCompanies (
    movie_id INT NOT NULL,
    company_id INT NOT NULL,
    PRIMARY KEY (movie_id, company_id),
    FOREIGN KEY (movie_id) REFERENCES Movies(movie_id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES ProductionCompanies(company_id) ON DELETE CASCADE
);
