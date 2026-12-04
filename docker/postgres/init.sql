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
    unverified_issues jsonb NOT NULL DEFAULT '[]',
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (thread_id, version)
);
