CREATE DATABASE verba_loop;
\connect verba_loop

CREATE TABLE author_profiles (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    data       jsonb NOT NULL
);
