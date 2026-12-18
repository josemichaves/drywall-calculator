"""Persistencia de proyectos: local (NiceGUI) o Supabase Postgres.

La app usa ``DATABASE_URL`` si está definida; en caso contrario mantiene la
persistencia local en ``app.storage.user`` (útil para desarrollo y pruebas).
Los proyectos se asocian al identificador de sesión del navegador (cookie
firmada por NiceGUI con ``STORAGE_SECRET``).
"""

from __future__ import annotations

import logging
import os
from typing import Any, Protocol

LOGGER = logging.getLogger(__name__)

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    create table if not exists public.dw_state (
        user_id text primary key,
        payload jsonb not null,
        updated_at timestamptz not null default now()
    )
    """,
    """
    create table if not exists public.dw_projects (
        user_id text not null,
        project_name text not null,
        payload jsonb not null,
        updated_at timestamptz not null default now(),
        primary key (user_id, project_name)
    )
    """,
    "alter table public.dw_state enable row level security",
    "alter table public.dw_projects enable row level security",
)


class ProjectStore(Protocol):
    backend: str

    def get_current(self, user_id: str) -> dict | None: ...
    def set_current(self, user_id: str, payload: dict) -> None: ...
    def list_projects(self, user_id: str) -> dict[str, dict]: ...
    def save_project(self, user_id: str, name: str, payload: dict) -> None: ...
    def get_project(self, user_id: str, name: str) -> dict | None: ...


class MemoryProjectStore:
    """Implementación en memoria para pruebas."""

    backend = "memory"

    def __init__(self) -> None:
        self._states: dict[str, dict] = {}
        self._projects: dict[str, dict[str, dict]] = {}

    def get_current(self, user_id: str) -> dict | None:
        value = self._states.get(user_id)
        return dict(value) if isinstance(value, dict) else None

    def set_current(self, user_id: str, payload: dict) -> None:
        self._states[user_id] = dict(payload)

    def list_projects(self, user_id: str) -> dict[str, dict]:
        return {name: dict(payload) for name, payload in self._projects.get(user_id, {}).items()}

    def save_project(self, user_id: str, name: str, payload: dict) -> None:
        self._projects.setdefault(user_id, {})[name] = dict(payload)

    def get_project(self, user_id: str, name: str) -> dict | None:
        value = self._projects.get(user_id, {}).get(name)
        return dict(value) if isinstance(value, dict) else None


class LocalProjectStore:
    """Persistencia local mediante ``app.storage.user`` de NiceGUI."""

    backend = "local"

    @staticmethod
    def _storage():
        from nicegui import app

        return app.storage.user

    def get_current(self, user_id: str) -> dict | None:
        try:
            value = self._storage().get("dw_current")
            return dict(value) if isinstance(value, dict) else None
        except Exception:
            return None

    def set_current(self, user_id: str, payload: dict) -> None:
        self._storage()["dw_current"] = payload

    def list_projects(self, user_id: str) -> dict[str, dict]:
        try:
            raw = self._storage().get("dw_projects", {})
            if not isinstance(raw, dict):
                return {}
            return {str(k): dict(v) for k, v in raw.items() if isinstance(v, dict)}
        except Exception:
            return {}

    def save_project(self, user_id: str, name: str, payload: dict) -> None:
        projects = self.list_projects(user_id)
        projects[name] = payload
        self._storage()["dw_projects"] = projects

    def get_project(self, user_id: str, name: str) -> dict | None:
        return self.list_projects(user_id).get(name)


class PostgresProjectStore:
    """Persistencia en Supabase/Postgres mediante psycopg."""

    backend = "supabase"

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn.strip()

    def _connect(self):
        try:
            import psycopg
        except ImportError as exc:  # pragma: no cover - depende de instalación
            raise RuntimeError(
                "Falta el paquete psycopg[binary]; instálalo con `pip install .`"
            ) from exc
        return psycopg.connect(self._dsn, connect_timeout=10)

    def ensure_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                for statement in SCHEMA_STATEMENTS:
                    cur.execute(statement)
            conn.commit()

    def get_current(self, user_id: str) -> dict | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select payload from public.dw_state where user_id = %s",
                    (user_id,),
                )
                row = cur.fetchone()
        if not row or not isinstance(row[0], dict):
            return None
        return dict(row[0])

    def set_current(self, user_id: str, payload: dict) -> None:
        from psycopg.types.json import Jsonb

        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    insert into public.dw_state (user_id, payload, updated_at)
                    values (%s, %s, now())
                    on conflict (user_id) do update
                    set payload = excluded.payload, updated_at = now()
                    """,
                    (user_id, Jsonb(payload)),
                )
            conn.commit()

    def list_projects(self, user_id: str) -> dict[str, dict]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select project_name, payload from public.dw_projects "
                    "where user_id = %s order by project_name",
                    (user_id,),
                )
                rows = cur.fetchall()
        return {
            str(name): dict(payload)
            for name, payload in rows
            if isinstance(payload, dict)
        }

    def save_project(self, user_id: str, name: str, payload: dict) -> None:
        from psycopg.types.json import Jsonb

        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    insert into public.dw_projects (user_id, project_name, payload, updated_at)
                    values (%s, %s, %s, now())
                    on conflict (user_id, project_name) do update
                    set payload = excluded.payload, updated_at = now()
                    """,
                    (user_id, name, Jsonb(payload)),
                )
            conn.commit()

    def get_project(self, user_id: str, name: str) -> dict | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select payload from public.dw_projects "
                    "where user_id = %s and project_name = %s",
                    (user_id, name),
                )
                row = cur.fetchone()
        if not row or not isinstance(row[0], dict):
            return None
        return dict(row[0])


def create_project_store() -> ProjectStore:
    """Devuelve el almacén configurado por entorno."""

    dsn = (os.environ.get("DATABASE_URL") or "").strip()
    if not dsn:
        return LocalProjectStore()
    store = PostgresProjectStore(dsn)
    try:
        store.ensure_schema()
    except Exception as exc:  # noqa: BLE001 - la app debe arrancar aunque la BD esté pausada
        LOGGER.warning("No se pudo inicializar el esquema de Supabase: %s", exc)
    return store
