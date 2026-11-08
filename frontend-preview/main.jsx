import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const pageSize = 20;
const posterBase = "https://image.tmdb.org/t/p/w342";
const params = new URLSearchParams(window.location.search);
const requestedPage = Number(params.get("page"));
const page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;
const movieMatch = window.location.pathname.match(/^\/movies\/(\d+)\/?$/);

function useMovieData(path) {
  const [result, setResult] = useState({ data: null, error: "" });

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      try {
        const response = await fetch("/api" + path, { signal: controller.signal });
        if (response.status === 404 && movieMatch) {
          setResult({ data: null, error: "Movie not found." });
          return;
        }
        if (!response.ok) throw new Error("Movie request failed");
        setResult({ data: await response.json(), error: "" });
      } catch (error) {
        if (error.name !== "AbortError") {
          setResult({ data: null, error: "Couldn’t load the movies. Try reloading the page." });
        }
      }
    }

    load();
    return () => controller.abort();
  }, [path]);

  return result;
}

function Poster({ path }) {
  const [unavailable, setUnavailable] = useState(false);
  const src = path?.startsWith("/") ? posterBase + path : path;

  return (
    <div className="poster" aria-hidden="true">
      {src && !unavailable ? (
        <img src={src} alt="" onError={() => setUnavailable(true)} />
      ) : (
        "Poster unavailable"
      )}
    </div>
  );
}

function MovieCatalog() {
  const { data: movies, error } = useMovieData("/movies?page=" + page);
  const firstPage = Math.floor((page - 1) / 3) * 3 + 1;
  const hasNext = movies?.length === pageSize;
  const lastPage = hasNext ? firstPage + 2 : page;
  const pageNumbers = Array.from({ length: lastPage - firstPage + 1 }, (_, index) => firstPage + index);

  return (
    <>
      <div className="heading">
        <div>
          <p className="eyebrow">Catalog</p>
          <h1>Movies</h1>
        </div>
        <p className="page-label">Page {page}</p>
      </div>
      {error && <p role="alert">{error}</p>}
      {!movies && !error && <p role="status">Loading movies…</p>}
      {movies?.length === 0 && <p>No movies on this page.</p>}
      {movies?.length > 0 && (
        <ul className="grid" aria-label="Movies">
          {movies.map((movie) => (
            <li className="card" key={movie.movie_id}>
              <a href={`/movies/${movie.movie_id}?page=${page}`}>
                <Poster path={movie.poster_url} />
                <h2>{movie.title}</h2>
              </a>
            </li>
          ))}
        </ul>
      )}
      {movies && (
        <nav aria-label="Movie pages">
          {page > 1 && <a className="page-button" href={`/movies?page=${page - 1}`}>Previous</a>}
          {pageNumbers.map((number) => (
            <a
              className="page-button"
              key={number}
              href={`/movies?page=${number}`}
              aria-label={`Page ${number}`}
              aria-current={number === page ? "page" : undefined}
            >
              {number}
            </a>
          ))}
          {hasNext ? (
            <a className="page-button next" href={`/movies?page=${page + 1}`}>Next <span aria-hidden="true">→</span></a>
          ) : (
            <span className="page-button next" aria-disabled="true">Next <span aria-hidden="true">→</span></span>
          )}
        </nav>
      )}
    </>
  );
}

function MovieDetail({ movieId }) {
  const { data: movie, error } = useMovieData("/movies/" + movieId);

  return (
    <>
      <a className="back-link" href={`/movies?page=${page}`}>← Back to movies</a>
      {error && <p role="alert">{error}</p>}
      {!movie && !error && <p role="status">Loading movie…</p>}
      {movie && (
        <article className="movie-detail">
          <Poster path={movie.poster_url} />
          <div>
            <p className="eyebrow">Movie details</p>
            <h1>{movie.title}</h1>
            {movie.release_date && <p className="release-date">{movie.release_date}</p>}
            <h2>Overview</h2>
            <p className="overview">{movie.description || "No overview available."}</p>
          </div>
        </article>
      )}
    </>
  );
}

function App() {
  return (
    <>
      <header>
        <div className="shell topbar">
          <span className="mark" aria-hidden="true">RR</span>
          <span className="brand">Recommendation &amp; Review</span>
        </div>
      </header>
      <main className="shell">
        {movieMatch ? <MovieDetail movieId={movieMatch[1]} /> : <MovieCatalog />}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
