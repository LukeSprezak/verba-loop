CREATE DATABASE langfuse;
CREATE DATABASE verba_loop;
\connect verba_loop

CREATE TABLE author_profiles (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    data       jsonb NOT NULL,
    answers    jsonb
);

CREATE TABLE drafts (
    thread_id   text NOT NULL,
    version     int NOT NULL,
    content     text NOT NULL,
    critique    jsonb NOT NULL,
    banned_hits text[] NOT NULL,
    constraint_hits text[] NOT NULL DEFAULT '{}',
    unverified_issues jsonb,  -- NULL: version saved before critic quotes were verified
    fact_hits   text[],       -- NULL: version saved before identifiers were verified
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (thread_id, version)
);

CREATE TABLE threads (
    thread_id  text PRIMARY KEY,
    origin     text NOT NULL CHECK (origin IN ('panel', 'cli', 'eval')),
    hint       text,
    created_at timestamptz NOT NULL DEFAULT now(),
    resumed_at timestamptz[] NOT NULL DEFAULT '{}'  -- panel resumes of a stalled run
);
