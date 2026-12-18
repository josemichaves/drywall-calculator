-- Esquema para Supabase Postgres de la calculadora de placa de yeso.
-- Ejecutar en Supabase Dashboard -> SQL Editor.
-- La app accede con la conexión Postgres del servidor (no con la clave anon),
-- por lo que RLS se deja activado sin políticas públicas.

create table if not exists public.dw_state (
    user_id text primary key,
    payload jsonb not null,
    updated_at timestamptz not null default now()
);

create table if not exists public.dw_projects (
    user_id text not null,
    project_name text not null,
    payload jsonb not null,
    updated_at timestamptz not null default now(),
    primary key (user_id, project_name)
);

alter table public.dw_state enable row level security;
alter table public.dw_projects enable row level security;
