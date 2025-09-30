-- Enrichment: AgeCategory and GoalsPerClubGame
SELECT
    p.* -- We would use exact column names normally, this is just to keep the example query short
    , CASE
        WHEN age IS NULL THEN NULL
        WHEN age <= 23 THEN 'Young'
        WHEN age BETWEEN 24 AND 32 THEN 'MidAge'
        WHEN age >= 33 THEN 'Old'
    END AS AgeCategory
    , CASE
        WHEN club_appearances IS NULL OR club_appearances = 0 THEN NULL
        ELSE CAST(club_goals AS FLOAT) / club_appearances
    END AS GoalsPerClubGame
FROM
    players p
;

-- Per-club aggregates: average age, average appearances, total players
SELECT
    current_club AS club
    , AVG(age) AS avg_age
    , AVG(club_appearances) AS avg_appearances
    , COUNT(*) AS total_players
FROM
    players
WHERE
    current_club IS NOT NULL
    AND current_club <> ''
GROUP BY
    current_club
ORDER BY
    total_players DESC
;

-- Similar players query for a chosen club
WITH base AS (
    SELECT
        player_id
        , name
        , positions
        , age
        , club_appearances
    FROM
        players
    WHERE
        current_club = 'Real Madrid' -- Edit this line to check different clubs
)
SELECT
    b.player_id
    , b.name
    , b.positions
    , b.age
    , b.club_appearances
    , COUNT(p.player_id) AS matching_players
FROM
    base b
    LEFT JOIN players p
        ON p.positions = b.positions
        AND p.age < b.age
        AND p.club_appearances > b.club_appearances
GROUP BY
    b.player_id
    , b.name
    , b.positions
    , b.age
    , b.club_appearances
;
