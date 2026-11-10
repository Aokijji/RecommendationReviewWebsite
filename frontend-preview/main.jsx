import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import { api, RefreshContext, useData } from "./api.js";
import {
  countLabel, dateLabel, NewRecommendation, PageNav, Poster, RecommendationList, RecommendationSection,
  Result, ReviewList, scoreLabel, SectionHeading, SignInLink, WriteForm,
} from "./community.jsx";
import "./styles.css";

const path = location.pathname.replace(/\/$/, "") || "/";
const params = new URLSearchParams(location.search);
const requestedPage = Number(params.get("page"));
const page = Number.isInteger(requestedPage) && requestedPage > 0 && requestedPage <= 100000 ? requestedPage : 1;

function Header({ user }) {
  const links = [["/", "Home"], ["/movies", "Browse Movies"], ["/recommendations", "Recommendations"], ["/people", "People"]];
  return (
    <header className="site-header">
      <div className="shell topbar">
        <a className="brand" href="/" aria-label="Recommendation and Review home">
          <span className="mark" aria-hidden="true">RR</span>
          <span>Recommendation <em>&amp;</em> Review</span>
        </a>
        <nav className="primary-nav" aria-label="Main navigation">
          {links.map(([url, title]) => (
            <a key={url} href={url} aria-current={path === url || (url !== "/" && path.startsWith(url + "/")) ? "page" : undefined}>{title}</a>
          ))}
        </nav>
        <div className="account-links">
          {user ? (
            <>
              <a href={"/people/" + user.user_id}>{user.profile_name}</a>
              <WriteForm submit={async () => { await api("/auth/logout", { method: "POST" }); location.assign("/"); }}>
                <button className="text-button">Sign out</button>
              </WriteForm>
            </>
          ) : <><SignInLink /><a className="button compact" href="/join">Join RR</a></>}
        </div>
      </div>
    </header>
  );
}

function ForYou() {
  const result = useData("/community/for-you");
  return (
    <section className="side-panel">
      <SectionHeading kicker="Picked by RR" title="For You" />
      <Result result={result}>{(picks) => picks.length ? (
        <ul className="pick-list">
          {picks.map((movie) => (
            <li key={movie.movie_id}>
              <a href={"/movies/" + movie.movie_id}>{movie.title}</a>
              <small>{movie.reason}</small>
            </li>
          ))}
        </ul>
      ) : <p className="empty">Picks will appear as members write movie reviews.</p>}</Result>
    </section>
  );
}

function Leaderboard() {
  const result = useData("/people/leaderboard");
  return (
    <section className="side-panel" id="leaderboard">
      <SectionHeading kicker="Member recommendations" title="Reviewer leaderboard" />
      <p className="quiet">Ranked by the scores their recommendations receive.</p>
      <Result result={result}>{(members) => members.length ? (
        <ol className="rank-list">
          {members.map((member) => (
            <li key={member.user_id}>
              <a href={"/people/" + member.user_id}>{member.profile_name}</a>
              <span>{scoreLabel(member.average_score)}/100 <small>· {countLabel(member.score_count, "score")}</small></span>
            </li>
          ))}
        </ol>
      ) : <p className="empty">The leaderboard opens when members score recommendations.</p>}</Result>
    </section>
  );
}

function Home({ user }) {
  const result = useData("/community/reviews");
  return (
    <>
      <section className="masthead">
        <p className="eyebrow">A community for movie people</p>
        <h1>Movies are better<br />with a conversation.</h1>
        <p>Read what people thought, share your own take, and find reviewers whose recommendations you trust.</p>
        <div className="actions">
          <a className="button" href="/movies">Browse movies <span aria-hidden="true">→</span></a>
          <a className="button secondary" href="/people">Discover reviewers</a>
        </div>
      </section>
      <div className="editorial-grid">
        <section>
          <SectionHeading kicker="The community" title="Recent reviews" action={<a href="/reviews">All reviews →</a>} />
          <Result result={result}>{(reviews) => <ReviewList reviews={reviews.slice(0, 10)} />}</Result>
        </section>
        <aside>
          {user && <ForYou />}
          <Leaderboard />
        </aside>
      </div>
    </>
  );
}

function MovieCatalog() {
  const result = useData("/movies?page=" + page);
  return (
    <>
      <p className="eyebrow">The catalog</p>
      <h1>Browse Movies</h1>
      <Result result={result}>{(movies) => (
        <>
          {movies.length ? (
            <ul className="movie-grid">
              {movies.map((movie) => (
                <li key={movie.movie_id}>
                  <a href={`/movies/${movie.movie_id}?from=${page}`}>
                    <Poster path={movie.poster_url} />
                    <h2>{movie.title}</h2>
                  </a>
                </li>
              ))}
            </ul>
          ) : <p className="empty">No movies on this page.</p>}
          <PageNav page={page} count={movies.length} numbered />
        </>
      )}</Result>
    </>
  );
}

function RatingForm({ movieId }) {
  // 1. Load the user's existing score before choosing whether to create or update it.
  const result = useData("/ratings/mine/" + movieId);
  return (
    <section className="form-panel">
      <Result result={result}>{(mine) => (
        <>
          <h3>{mine ? "Edit your movie rating" : "Rate this movie"}</h3>
          <WriteForm submit={async (values) => {
            const body = { rating: Number(values.get("rating")), review: values.get("review") || null };
            if (mine) await api("/ratings/" + mine.rating_id, { method: "PUT", body });
            else await api("/ratings", { method: "POST", body: { ...body, movie_id: movieId } });
            return "Movie rating saved.";
          }}>
            <label>Your score out of 100
              <input className="number-input" type="number" name="rating" min="1" max="100" required defaultValue={mine?.rating} />
            </label>
            <label>Written review <span className="quiet">(optional)</span>
              <textarea name="review" rows="4" maxLength="10000" defaultValue={mine?.review ?? ""} />
            </label>
            <button className="button">Save movie rating</button>
          </WriteForm>
        </>
      )}</Result>
    </section>
  );
}

function Reviews({ movieId }) {
  const userId = params.get("user_id");
  const sort = params.get("sort") || "newest";
  const query = new URLSearchParams({ sort, page: String(page) });
  if (movieId) query.set("movie_id", movieId);
  else if (params.get("movie_id")) query.set("movie_id", params.get("movie_id"));
  if (userId && !movieId) query.set("user_id", userId);
  const result = useData("/community/reviews?" + query);

  return (
    <section id="reviews">
      <SectionHeading title={movieId ? "Member reviews" : "Community reviews"} action={
        <label className="sort-label">Sort reviews
          <select value={sort} onChange={(event) => {
            const next = new URL(location.href);
            // 2. Start at page 1 when the review order changes and return to the reviews section.
            next.searchParams.set("sort", event.target.value);
            next.searchParams.delete("page");
            next.hash = "reviews";
            location.assign(next);
          }}>
            <option value="newest">Newest</option>
            <option value="highest">Highest rated</option>
            <option value="lowest">Lowest rated</option>
          </select>
        </label>
      } />
      <Result result={result}>{(items) => (
        <><ReviewList reviews={items} showMovie={!movieId} /><PageNav page={page} count={items.length} /></>
      )}</Result>
    </section>
  );
}

function MovieDetail({ movieId, user }) {
  const result = useData("/movies/" + movieId);
  return (
    <>
      <a className="back-link" href={"/movies?page=" + (params.get("from") || "1")}>← Browse movies</a>
      <Result result={result}>{(movie) => (
        <>
          <div className="movie-hero">
            <Poster path={movie.poster_url} />
            <div>
              <p className="eyebrow">Movie discussion</p>
              <h1>{movie.title}</h1>
              {movie.release_date && <p className="quiet">{dateLabel(movie.release_date)}</p>}
              <p className="movie-average">
                <strong>{movie.rating_count ? scoreLabel(movie.average_rating) + "/100" : "Unrated"}</strong>
                <span>Community movie score · {countLabel(movie.rating_count, "rating")}</span>
              </p>
              <p className="written">{movie.description || "No overview available."}</p>
            </div>
          </div>
          <div className="editorial-grid movie-discussion">
            <div>
              {user ? <RatingForm movieId={movie.movie_id} /> : <p className="form-panel"><SignInLink /> to rate or review this movie.</p>}
              <Reviews movieId={movie.movie_id} />
            </div>
            <section>
              <SectionHeading kicker="What to expect" title="Member recommendations" />
              {user && <NewRecommendation movieId={movie.movie_id} />}
              <RecommendationSection path={"/recommendations?movie_id=" + movie.movie_id} user={user} showMovie={false} />
            </section>
          </div>
        </>
      )}</Result>
    </>
  );
}

function Recommendations({ user }) {
  const query = new URLSearchParams({ page: String(page) });
  for (const filter of ["user_id", "movie_id"]) if (params.has(filter)) query.set(filter, params.get(filter));
  const result = useData("/recommendations?" + query);
  return (
    <>
      <p className="eyebrow">From the community</p>
      <h1>Member Recommendations</h1>
      <p className="intro">See what people recommend going in, and score how well it matched your experience.</p>
      <Result result={result}>{(items) => (
        <><RecommendationList recommendations={items} user={user} /><PageNav page={page} count={items.length} /></>
      )}</Result>
    </>
  );
}

function Following() {
  const result = useData("/people/following");
  return (
    <section className="side-panel">
      <SectionHeading title="Following" />
      <Result result={result}>{(members) => members.length ? (
        <ul className="pick-list">
          {members.map((member) => <li key={member.user_id}><a href={"/people/" + member.user_id}>{member.profile_name}</a></li>)}
        </ul>
      ) : <p className="empty">Reviewers you follow will appear here.</p>}</Result>
    </section>
  );
}

function People({ user }) {
  const search = params.get("q") || "";
  const result = useData("/people?" + new URLSearchParams({ q: search, page: String(page) }));
  return (
    <>
      <p className="eyebrow">Find your people</p>
      <h1>People</h1>
      <div className="editorial-grid">
        <section>
          <form className="search" action="/people">
            <label>Search by display name<input name="q" type="search" defaultValue={search} maxLength="100" /></label>
            <button className="button">Search</button>
          </form>
          <Result result={result}>{(members) => (
            <>
              <ul className="people-list">
                {members.map((member) => <li key={member.user_id}><a href={"/people/" + member.user_id}>{member.profile_name}</a></li>)}
              </ul>
              {!members.length && <p className="empty">No members match this search.</p>}
              <PageNav page={page} count={members.length} />
            </>
          )}</Result>
        </section>
        <aside>{user && <Following />}<Leaderboard /></aside>
      </div>
    </>
  );
}

function Profile({ userId, user }) {
  const profile = useData("/people/" + userId);
  const reviews = useData("/community/reviews?user_id=" + userId);
  return (
    <Result result={profile}>{(member) => (
      <>
        <p className="eyebrow">Member profile</p>
        <h1>{member.profile_name}</h1>
        <p className="quiet">{countLabel(member.follower_count, "follower")}</p>
        {user && user.user_id !== member.user_id && (
          <WriteForm submit={() => api("/people/" + member.user_id + "/follow", { method: member.is_following ? "DELETE" : "PUT" })}>
            <button className="button">{member.is_following ? "Unfollow" : "Follow reviewer"}</button>
          </WriteForm>
        )}
        <div className="editorial-grid">
          <section>
            <SectionHeading title="Reviews" action={<a href={"/reviews?user_id=" + userId}>All reviews →</a>} />
            <Result result={reviews}>{(items) => <ReviewList reviews={items.slice(0, 10)} />}</Result>
          </section>
          <section>
            <SectionHeading title="Recommendations" action={<a href={"/recommendations?user_id=" + userId}>View all →</a>} />
            <RecommendationSection path={"/recommendations?user_id=" + userId} user={user} />
          </section>
        </div>
      </>
    )}</Result>
  );
}

function Account({ register }) {
  const next = params.get("return");
  // 3. Use an internal path when returning the user to the page they came from.
  const destination = next?.startsWith("/") && !next.startsWith("//") && !next.includes("\\") ? next : "/";
  return (
    <section className="account-panel">
      <p className="eyebrow">Recommendation &amp; Review</p>
      <h1>{register ? "Join RR" : "Sign in"}</h1>
      <WriteForm submit={async (values) => {
        const { email, password, profile_name } = Object.fromEntries(values);
        // 3.1. Create the account first, then log in to set the browser's session cookie.
        if (register) await api("/auth/register", { method: "POST", body: { email, password, profile_name } });
        await api("/auth/login", { method: "POST", body: { email, password } });
        location.assign(destination);
      }}>
        {register && <label>Display name<input name="profile_name" autoComplete="nickname" maxLength="100" required /></label>}
        <label>Email<input name="email" type="email" autoComplete="email" required /></label>
        <label>Password {register && <span className="quiet">(15 characters minimum)</span>}
          <input name="password" type="password" autoComplete={register ? "new-password" : "current-password"} minLength={register ? 15 : 1} maxLength="128" required />
        </label>
        <button className="button">{register ? "Create account" : "Sign in"}</button>
      </WriteForm>
      <p className="quiet">{register ? "Already have an account? " : "New here? "}
        <a href={(register ? "/sign-in" : "/join") + "?return=" + encodeURIComponent(destination)}>{register ? "Sign in" : "Join RR"}</a>
      </p>
    </section>
  );
}

// 4. Choose the React page from the browser path and pass in the ID when needed.
function RoutedPage({ user }) {
  const movie = path.match(/^\/movies\/(\d+)$/);
  const person = path.match(/^\/people\/(\d+)$/);
  if (movie) return <MovieDetail movieId={movie[1]} user={user} />;
  if (person) return <Profile userId={person[1]} user={user} />;
  if (path === "/") return <Home user={user} />;
  if (path === "/movies") return <MovieCatalog />;
  if (path === "/reviews") return <Reviews />;
  if (path === "/recommendations") return <Recommendations user={user} />;
  if (path === "/people") return <People user={user} />;
  if (path === "/sign-in" || path === "/join") return <Account register={path === "/join"} />;
  return <><h1>Page not found</h1><p><a href="/">Return home</a></p></>;
}

function Site() {
  const { data: user } = useData("/me", true);
  return (
    <>
      <Header user={user} />
      <main className="shell"><RoutedPage user={user} /></main>
      <footer className="shell site-footer"><span>Recommendation &amp; Review</span><a href="/people">Find reviewers</a></footer>
    </>
  );
}

function App() {
  const [version, setVersion] = useState(0);
  return (
    <RefreshContext.Provider value={{ version, refresh: () => setVersion((current) => current + 1) }}>
      <Site />
    </RefreshContext.Provider>
  );
}

createRoot(document.getElementById("root")).render(<App />);
