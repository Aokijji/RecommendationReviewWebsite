-- Fictional movies and accounts for an empty local demo database.
-- Every demo account uses the public password RR-Local-Demo-2026!
START TRANSACTION;

INSERT INTO genres (genre_id, name) VALUES
    (1, 'Science Fiction'), (2, 'Drama'), (3, 'Comedy');

INSERT INTO movies (movie_id, tmdb_id, title, original_language, release_date, description) VALUES
    (1, -1, 'The Last Signal', 'en', '2024-04-12', 'A radio technician hears a voice calling from an abandoned observatory.'),
    (2, -2, 'A Map of Quiet Places', 'en', '2023-10-06', 'Two siblings retrace the route of a train that stopped running decades ago.'),
    (3, -3, 'Night Shift on Europa', 'en', '2025-01-17', 'The overnight crew on a distant moon has to investigate a fault under the ice.'),
    (4, -4, 'Borrowed Weather', 'en', '2024-07-19', 'An apprentice at a weather station discovers that its forecasts can change the past.'),
    (5, -5, 'Second Helping', 'en', '2025-03-21', 'A neighborhood restaurant gives its regulars one last chance to cook their favorite meals.'),
    (6, -6, 'The Long Way to June', 'en', '2022-06-03', 'A courier and a runaway spend one summer driving along the coast.');

INSERT INTO moviegenres (movie_id, genre_id) VALUES
    (1, 1), (2, 2), (3, 1), (4, 1), (4, 2), (5, 3), (6, 2);

INSERT INTO users (user_id, email, password_hash, profile_name) VALUES
    (1, 'maya@example.com', '$argon2id$v=19$m=65536,t=3,p=4$EsJBmhBt8hAbqIWJ/AJ/2A$Xwqr1SOp+BKSvuBVFtM8W7nhe2+WOBxhyhV2/W1xKi8', 'Maya Chen'),
    (2, 'jordan@example.com', '$argon2id$v=19$m=65536,t=3,p=4$+adfHKwS+6A4IcOOvrV69g$aQkTQvgVISdrMEdHCQsEFAcPauXUrkfRKwRL/tv/pMY', 'Jordan Ellis'),
    (3, 'sam@example.com', '$argon2id$v=19$m=65536,t=3,p=4$cppakMtNAiBNoBqE/I4XHQ$ddPRMYTrxBLx2nfVU5M2Y3UsoPJ+kf6dsFUD6Es8Pac', 'Sam Rivera');

INSERT INTO ratings (user_id, movie_id, rating, review) VALUES
    (1, 1, 92, 'The radio exchanges do most of the work. I liked how long the film lets the silences sit.'),
    (1, 2, 83, 'The siblings feel real, especially when they stop talking and start noticing the same things.'),
    (1, 3, 89, 'The crew has a convincing routine before the fault throws it off. My favorite scenes are under the ice.'),
    (2, 1, 74, 'I liked the premise and the sound design. The middle spent too long at the observatory for me.'),
    (2, 4, 91, 'A clever premise with an ending that pays off details from the first forecast.'),
    (2, 5, 85, 'The regulars in the kitchen feel like people who have known each other for years.'),
    (3, 1, 80, NULL),
    (3, 4, 87, 'The relationship between the apprentice and her mentor kept me invested in the science-fiction setup.'),
    (3, 6, 90, 'The small towns and long stretches of road make the friendship feel earned.');

INSERT INTO recommendations (recommendation_id, user_id, movie_id, title, body) VALUES
    (1, 2, 1, 'Expect a quiet mystery', 'Settle in for a slow build. The story gets its tension from what you hear on the radio and what the film leaves unsaid.'),
    (2, 3, 4, 'A character drama with a science-fiction premise', 'The forecasts set the plot in motion. The relationship at the weather station is where most of the story happens.'),
    (3, 1, 3, 'For fans of workplace suspense', 'Most of the tension comes from the crew solving practical problems. Expect a gradual escalation as their options narrow.');

INSERT INTO recommendationratings (recommendation_id, user_id, rating) VALUES
    (1, 3, 92), (2, 2, 85), (3, 2, 88), (3, 3, 94);

INSERT INTO userfollows (follower_id, followed_id) VALUES (1, 3), (2, 1);

COMMIT;
