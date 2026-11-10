# RR · Recommendation & Review

RR is a Python ingestion pipeline that turns TMDB movie data into a relational MySQL catalog. A FastAPI and React app uses that catalog to let members review movies, share recommendations, and discover reviewers they trust.

[Data ingestion](#data-ingestion) · [Using the website](#using-the-website) · [Run locally](#run-locally)

## Data ingestion

```mermaid
flowchart LR
    TMDB["TMDB · catalog, details, credits"] --> Pipeline["Python · fetch and validate"]
    Pipeline --> MySQL["MySQL · movies and relationships"]
    Pipeline --> History["Run history · timings and pending work"]
    History --> Recovery["Recovery command"]
    Recovery --> Pipeline
    MySQL --> API["FastAPI"]
    API --> React["React movie community"]
```

1. **Discover movie IDs.** The runner fetches selected pages from TMDB's popular movie catalog. It records pages that still fail after the HTTP client's retries.
2. **Validate details and credits.** Pydantic models validate both responses before the movie's write transaction starts.
3. **Write one movie per transaction.** MySQL commits the movie and its genre, production company, origin country, language, cast, director, and writer links together. A write failure rolls back that movie.
4. **Record what happened.** The runner saves status, stage timings, committed and skipped counts, and pending pages and movie IDs. A separate command can retry that pending work.

TMDB IDs identify source movies. The database assigns its own `movie_id` for junction tables and community ratings. The normal import skips movies already stored. An explicit replay reuses the existing local ID and adds missing links without duplicating them.

[Ingestion code](backend/data_ingestion/movies/ingestion_process.py) · [Run reporting](backend/data_ingestion/movies/run.py) · [MySQL verification guide](docs/MYSQL_BATCH_CHECK.md)

### From TMDB to MySQL

The demo started with an empty movie table. **Attempt 1** fetched TMDB **page 3** and committed **20 movies** in **16.31 seconds**, with zero skips.

![Terminal showing one catalog page fetched and attempt 1 succeeding](docs/images/ingestion/initial-import-terminal.png)

To verify a relationship, the query joins `Movies` through `MovieDirectors` to `Directors`. It returned *Practical Magic 2* and its director, **Susanne Bier**, with the TMDB ID and local movie ID side by side.

![MySQL Workbench query and result linking Practical Magic 2 to Susanne Bier](docs/images/ingestion/movie-director-join.png)

<details>
<summary>See the movie table before and after ingestion and the saved run report</summary>

**Before ingestion**

![Empty Movies result grid in MySQL Workbench](docs/images/ingestion/before-import.png)

**After ingestion**

![Movies result grid with titles and both movie identifiers](docs/images/ingestion/after-import.png)

**Saved report for attempt 1**

![Attempt 1 report showing page 3 requested, 20 committed movies, and stage timings](docs/images/ingestion/initial-import-report.png)

</details>

### Failure and recovery

The demo simulated the failure the runner sees when TMDB still returns HTTP `503` after retries. **Attempt 2** recorded page 2 as pending and committed zero movies. Recovery then used the saved attempt number to fetch the page from live TMDB.

```powershell
.\.venv\Scripts\python.exe -m backend.data_ingestion.movies.recover 2
```

**Attempt 3** fetched page 2, committed **20 movies**, and recorded `recovery_of: 2` with no pending pages or movie IDs. The original failure and its recovery remain separate entries in the run history. [Recovery command](backend/data_ingestion/movies/recover.py)

<details>
<summary>See the failed attempt and the linked recovery report</summary>

**Attempt 2 · simulated HTTP 503**

![Attempt 2 shows HTTP 503 and page 2 pending](docs/images/ingestion/failed-page-report.png)

**Attempt 3 · live recovery**

![Attempt 3 shows 20 processed movies, no pending work, and recovery_of set to 2](docs/images/ingestion/recovery-report.png)

</details>

### Ingestion benchmark

The benchmark used a fixed batch of three TMDB movies (`12`, `78`, and `1955`) on Windows with local MySQL 9.5.0 and live TMDB requests. Each trial started with the same empty schema. All three movies committed per trial, and all seven relationship counts matched the source responses.

| Trial | Movies committed | Elapsed time | Movies committed per minute |
| --- | ---: | ---: | ---: |
| 1 | 3 | 3.087 s | 58.30 |
| 2 | 3 | 2.731 s | 65.92 |
| 3 | 3 | 2.513 s | 71.63 |
| **Median** | **3** | **2.731 s** | **65.92** |

Fetching and validating credits was the slowest measured stage, with a median of **1.257 seconds**. The elapsed times include live API calls and database commits. Schema setup and result checks ran outside the timer.

## Using the website

The walkthrough uses the imported MySQL catalog and sample community activity. Anyone can browse movies, read reviews and recommendations, and visit member profiles. Sign in to contribute, score a recommendation, or follow a reviewer.

### Find a movie and read the discussion

Home opens with recent written reviews and a reviewer leaderboard. **Browse Movies** opens the catalog. On the *Toy Story 5* page, the community movie score averages all ratings, including ratings without a written review. Readers can sort written reviews by newest, highest score, or lowest score.

![Signed-out home page with recent reviews and the reviewer leaderboard](docs/images/website/home.png)

<details>
<summary>See the catalog and the Toy Story 5 discussion</summary>

![Browse Movies catalog populated with posters and movie titles](docs/images/website/browse-movies.png)

![Toy Story 5 page showing the community movie score, review sorting, and a member recommendation](docs/images/website/movie-detail.png)

</details>

### Join, review, and recommend

Choose **Join RR** to create a local account. The walkthrough starts with a new profile named Ryz. Each member can save one editable **1–100** rating per movie and optionally add a written review. Ryz gives *Toy Story 5* **75/100** and explains what worked for them.

A **member recommendation** is a separate contribution that tells someone what to expect. Ryz publishes a recommendation for *Toy Story 5*, then gives Morgan Patel's recommendation **80/100** based on how well it matched their experience. The card shows both Ryz's saved score and the **85.7/100** community average for Morgan's recommendation.

<details>
<summary>See the new profile, saved review, and member recommendation</summary>

![New Ryz profile before posting reviews or recommendations](docs/images/website/new-member-profile.png)

![Ryz's saved Toy Story 5 review and 75 out of 100 movie rating](docs/images/website/saved-review.png)

![Ryz's published Toy Story 5 recommendation with an edit control](docs/images/website/saved-recommendation.png)

</details>

![Morgan Patel's recommendation with the saved score of 80 and community recommendation average of 85.7](docs/images/website/recommendation-score.png)

### See what RR picks for a new member

The signed-in **For You** section labels its picks **Picked by RR**. New members see **Community favorite** picks based on other members' written reviews. After a member writes at least three reviews, RR can prioritize genres from movies that member rated **70 or higher** and reviewed. Score-only ratings still count toward the public movie average.

![For You panel showing Community favorite picks for a new member](docs/images/website/for-you-new-member.png)

### Find and follow a reviewer

On **People**, searching for **Jordan Ellis** returns his public profile. His reviews and recommendations appear side by side. After Ryz follows him, his follower count goes from two to three and he appears in the **Following** panel. The reviewer leaderboard ranks members by the scores their recommendations receive.

![Jordan Ellis's public profile after following, with three followers, reviews, and a scored recommendation](docs/images/website/followed-profile.png)

<details>
<summary>See the filtered People search and Following panel</summary>

![People search filtered to a single result for Jordan Ellis](docs/images/website/people-search.png)

![Following panel listing Jordan Ellis](docs/images/website/following-list.png)

</details>

## Run locally

Start with the demo to explore the website. It includes six fictional movies, three sample members, written reviews, and scored recommendations. It uses local MySQL and needs no TMDB credentials. To import real movies, see [Run live ingestion](#run-live-ingestion).

### 1. Install the prerequisites

These commands are for Windows PowerShell. The setup uses Git, Python 3.12, Node.js with npm, and MySQL Server with the `mysql.exe` command-line client. The local setup was checked with Node.js 26 and MySQL 9.5. Start the MySQL Windows service and have the local `root` password ready. RR connects to MySQL on `localhost:3306` and uses a case-insensitive MySQL installation for table names, as on Windows by default.

Check that Git, Python, and npm are available from PowerShell.

```powershell
git --version
python --version
node --version
npm.cmd --version
```

### 2. Clone the repository and install dependencies

```powershell
git clone https://github.com/Aokijji/RecommendationReviewWebsite.git
Set-Location RecommendationReviewWebsite

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt

Push-Location frontend-preview
npm.cmd install --no-package-lock
Pop-Location
```

The commands below assume you are in the repository root. If `python --version` shows a different version and the Windows Python launcher recognizes Python 3.12, use `py -3.12 -m venv .venv` to create the environment.

### 3. Create and seed the demo database

Set `$mysql` to the path for your installation. If the client is already on your PATH, use `$mysql = 'mysql.exe'`. Each command prompts for the local MySQL root password.

```powershell
$mysql = 'C:\Program Files\MySQL\MySQL Server 9.5\bin\mysql.exe'
& $mysql --user=root --password --execute="CREATE DATABASE rr_demo CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"
Get-Content -Raw backend/database/schema.sql | & $mysql --user=root --password --database=rr_demo
Get-Content -Raw backend/database/demo.sql | & $mysql --user=root --password --database=rr_demo
```

Run each command after the previous one succeeds. The [schema](backend/database/schema.sql) creates the current catalog and community tables. The [demo fixture](backend/database/demo.sql) is a one-time import into that empty schema. If `rr_demo` is already in use, choose a new database name and replace `rr_demo` in these commands and in `.env`.

### 4. Configure the backend

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Use your own MySQL root password in `TRACKER_DB_PASSWORD`, keep `DATABASE_NAME` set to the database you seeded, and leave `TMDB_BEARER_TOKEN` blank for the demo. Save the file in the repository root. Keep the real password and any token in the Git-ignored `.env` file.

### 5. Start FastAPI and React

In the first PowerShell terminal, run this from the repository root and leave it running.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.web_api.main:app --host 127.0.0.1 --port 8000 --reload
```

Open [the FastAPI health check](http://127.0.0.1:8000/health) and wait for `{"status":"ok"}`. Then open a second PowerShell terminal, start from the repository root, and run Vite.

```powershell
Set-Location frontend-preview
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

| URL | What opens |
| --- | --- |
| [127.0.0.1:5173](http://127.0.0.1:5173/) | The React website |
| [127.0.0.1:8000/health](http://127.0.0.1:8000/health) | The FastAPI health response |
| [127.0.0.1:8000/movies?page=1](http://127.0.0.1:8000/movies?page=1) | Movie JSON from MySQL |
| [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) | Interactive API documentation |

Vite forwards the site's `/api/` requests to FastAPI on port 8000. If the health endpoint responds but the catalog fails, check that MySQL is running and that the database name and password in `.env` match step 3. Restart FastAPI after changing `.env`. Press **Ctrl+C** in each server terminal to stop it.

### 6. Try the community features

1. Open the website. Home shows recent written reviews, and **Browse Movies** opens the catalog.
2. Open **The Last Signal** to see the community average and sort its written reviews. Its score-only rating contributes to the average.
3. Sign in with `maya@example.com` and the local demo password `RR-Local-Demo-2026!`. Home shows **For You** picks generated from Maya's written reviews.
4. Edit Maya's movie rating or review, or open **Recommendations** and score another member's recommendation. The recommendation score is separate from the movie score.
5. Open **People**, search for **Jordan Ellis**, and visit the profile to see Jordan's reviews and recommendations. Try following Jordan and check the reviewer leaderboard. You can also sign out and use **Join RR** to create a new local account.

### Run live ingestion

Use a separate empty database so the live catalog and demo fixture stay independent. From the repository root, with the MySQL client path set as in step 3, run:

```powershell
& $mysql --user=root --password --execute="CREATE DATABASE rr_ingest_demo CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"
Get-Content -Raw backend/database/schema.sql | & $mysql --user=root --password --database=rr_ingest_demo
```

In `.env`, set `DATABASE_NAME=rr_ingest_demo` and set `TMDB_BEARER_TOKEN` to your API Read Access Token from your TMDB account's API settings. [TMDB authentication documentation](https://developer.themoviedb.org/docs/authentication-application)

Run one TMDB catalog page from the repository root.

```powershell
.\.venv\Scripts\python.exe -c "from backend.data_ingestion.movies.run import run_batch; run_batch([1])"
```

The terminal reports how many catalog pages were fetched and the attempt's status. [The JSON run history](backend/data_ingestion/benchmarking/runs.json) records elapsed time, stage timings, committed movies, and pending work. Use MySQL to check what committed.

```powershell
& $mysql --user=root --password --database=rr_ingest_demo --execute="SELECT COUNT(*) AS movies FROM movies; SELECT tmdb_id, title FROM movies ORDER BY movie_id LIMIT 10;"
```

If **your new attempt** has pending pages or movie IDs, keep `.env` pointed at the same database and pass the reported attempt number to the recovery command. Replace `123` with that number.

```powershell
.\.venv\Scripts\python.exe -m backend.data_ingestion.movies.recover 123
```

To browse the imported catalog in React, restart FastAPI with `DATABASE_NAME=rr_ingest_demo`. To switch back to the demo reviews and accounts, set it to the database you seeded in step 3 and restart FastAPI.

### Run the automated tests

From the repository root with the Python dependencies installed:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```
