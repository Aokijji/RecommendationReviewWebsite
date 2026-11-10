import React, { useContext, useState } from "react";
import { api, RefreshContext, useData } from "./api.js";

const posterBase = "https://image.tmdb.org/t/p/w342";
const dateFormat = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeZone: "UTC" });

export function dateLabel(value) {
  return value ? dateFormat.format(new Date(value)) : "";
}

export function scoreLabel(value) {
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: 1 });
}

export function countLabel(count, noun) {
  return `${count} ${noun}${count === 1 ? "" : "s"}`;
}

export function Poster({ path }) {
  const [failed, setFailed] = useState(false);
  // 1. Add the TMDB image base when the API returns a relative poster path.
  const src = path?.startsWith("/") ? posterBase + path : path;
  return (
    <div className="poster" aria-hidden="true">
      {src && !failed ? <img src={src} alt="" loading="lazy" onError={() => setFailed(true)} /> : <span>RR</span>}
    </div>
  );
}

export function Result({ result, children }) {
  if (result.loading) return <p className="quiet" role="status">Loading…</p>;
  if (result.error) return <p className="notice" role="alert">{result.error}</p>;
  return children(result.data);
}

export function SignInLink() {
  return <a href={"/sign-in?return=" + encodeURIComponent(location.pathname + location.search)}>Sign in</a>;
}

export function WriteForm({ submit, children, className = "" }) {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState(false);
  const { refresh } = useContext(RefreshContext);

  async function handleSubmit(event) {
    // 2. Submit the current form values through the API without a browser form navigation.
    event.preventDefault();
    setPending(true);
    setMessage("");
    const form = event.currentTarget;
    try {
      const success = await submit(new FormData(form), form);
      setError(false);
      setMessage(success || "Saved.");
      // 2.1. Refresh page data after the write succeeds so scores and lists reflect the save.
      refresh();
    } catch (failure) {
      setError(true);
      setMessage(failure.message);
    } finally {
      setPending(false);
    }
  }

  return (
    <form className={className} onSubmit={handleSubmit}>
      <fieldset disabled={pending}>
        {children}
      </fieldset>
      {pending && <p className="quiet" role="status">Saving…</p>}
      {message && <p className={error ? "notice" : "quiet"} role={error ? "alert" : "status"}>{message}</p>}
    </form>
  );
}

export function PageNav({ page, count, size = 20, numbered = false }) {
  const url = new URL(location.href);
  function link(number) {
    // 3. Change the page number and keep the other filters in the URL.
    url.searchParams.set("page", String(number));
    return url.pathname + url.search;
  }
  if (page === 1 && count < size) return null;
  // 3.1. Group numbered links in threes. A short result page ends the current group.
  const firstPage = Math.floor((page - 1) / 3) * 3 + 1;
  const lastPage = count === size ? firstPage + 2 : page;
  return (
    <nav className="pagination" aria-label="Pages">
      {page > 1 && <a className="button secondary" href={link(page - 1)}>← Previous</a>}
      {numbered ? Array.from({ length: lastPage - firstPage + 1 }, (_, index) => {
        const number = firstPage + index;
        return <a key={number} className={number === page ? "button" : "button secondary"} href={link(number)}
          aria-label={`Page ${number}`} aria-current={number === page ? "page" : undefined}>{number}</a>;
      }) : <span>Page {page}</span>}
      {count === size && <a className="button secondary" href={link(page + 1)}>Next →</a>}
    </nav>
  );
}

export function SectionHeading({ kicker, title, action }) {
  return (
    <div className="section-heading">
      <div>
        {kicker && <p className="eyebrow">{kicker}</p>}
        <h2>{title}</h2>
      </div>
      {action}
    </div>
  );
}

export function ReviewList({ reviews, showMovie = true }) {
  if (!reviews.length) return <p className="empty">No written reviews yet.</p>;
  return (
    <div className="feed">
      {reviews.map((review) => (
        <article className="review" key={review.rating_id}>
          {showMovie && <div className="thumb"><Poster path={review.poster_url} /></div>}
          <div className="review-copy">
            <p className="byline"><a href={"/people/" + review.user_id}>{review.profile_name}</a> <span>· {dateLabel(review.created_at)}</span></p>
            {showMovie && <h3><a href={"/movies/" + review.movie_id}>{review.movie_title}</a></h3>}
            <p className="written">{review.review}</p>
          </div>
          <span className="score" aria-label={review.rating + " out of 100"}>{review.rating}<small>/100</small></span>
        </article>
      ))}
    </div>
  );
}

function RecommendationFields({ recommendation }) {
  return (
    <>
      <label>Headline<input name="title" maxLength="255" defaultValue={recommendation?.title} required /></label>
      <label>What should someone expect?<textarea name="body" rows="4" maxLength="10000" defaultValue={recommendation?.body} required /></label>
    </>
  );
}

export function NewRecommendation({ movieId }) {
  return (
    <details className="form-panel">
      <summary>Write a recommendation</summary>
      <WriteForm submit={async (values, form) => {
        await api("/recommendations", { method: "POST", body: {
          movie_id: movieId, title: values.get("title"), body: values.get("body"),
        } });
        form.reset();
        return "Recommendation published.";
      }}>
        <RecommendationFields />
        <button className="button">Publish recommendation</button>
      </WriteForm>
    </details>
  );
}

export function RecommendationList({ recommendations, user, showMovie = true }) {
  if (!recommendations.length) return <p className="empty">No member recommendations yet.</p>;
  return (
    <div className="recommendation-list">
      {recommendations.map((item) => (
        <article className="recommendation" key={item.recommendation_id}>
          <div className="rec-top">
            <p className="eyebrow">Member recommendation</p>
            <span className="quiet">
              {item.score_count ? `${scoreLabel(item.average_score)}/100 · ${countLabel(item.score_count, "score")}` : "No scores yet"}
            </span>
          </div>
          <h3>{item.title}</h3>
          <p className="byline">
            <a href={"/people/" + item.user_id}>{item.profile_name}</a>
            {showMovie && <> on <a href={"/movies/" + item.movie_id}>{item.movie_title}</a></>}
            <span> · {dateLabel(item.created_at)}</span>
          </p>
          <p className="written">{item.body}</p>
          {user?.user_id === item.user_id ? (
            <details>
              <summary>Edit recommendation</summary>
              <WriteForm submit={(values) => api("/recommendations/" + item.recommendation_id, {
                method: "PUT", body: { title: values.get("title"), body: values.get("body") },
              })}>
                <RecommendationFields recommendation={item} />
                <button className="button">Save recommendation</button>
              </WriteForm>
            </details>
          ) : user && (
            <details>
              <summary>{item.my_score == null ? "Score this recommendation" : "Edit your recommendation score"}</summary>
              <WriteForm submit={(values) => api("/recommendations/" + item.recommendation_id + "/score", {
                method: "PUT", body: { rating: Number(values.get("rating")) },
              })}>
                <label>How well did it match your experience?
                  <input className="number-input" name="rating" type="number" min="1" max="100" required defaultValue={item.my_score ?? ""} />
                </label>
                <button className="button">Save recommendation score</button>
              </WriteForm>
            </details>
          )}
        </article>
      ))}
    </div>
  );
}

export function RecommendationSection({ path = "/recommendations", user, showMovie }) {
  const result = useData(path);
  return <Result result={result}>{(items) => <RecommendationList recommendations={items} user={user} showMovie={showMovie} />}</Result>;
}
