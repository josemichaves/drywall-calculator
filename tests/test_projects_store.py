from app.core.projects_store import MemoryProjectStore, SCHEMA_STATEMENTS


def test_memory_project_store_state_and_projects():
    store = MemoryProjectStore()
    user = "browser-1"
    assert store.get_current(user) is None
    store.set_current(user, {"project_name": "Casa", "rooms": [{"name": "Salón"}]})
    assert store.get_current(user)["project_name"] == "Casa"

    store.save_project(user, "Casa", {"project_name": "Casa", "version": 1})
    store.save_project(user, "Garaje", {"project_name": "Garaje", "version": 1})
    projects = store.list_projects(user)
    assert set(projects) == {"Casa", "Garaje"}
    assert store.get_project(user, "Garaje")["project_name"] == "Garaje"
    assert store.get_project(user, "No existe") is None
    assert store.list_projects("otro-navegador") == {}


def test_schema_defines_tables_and_rls():
    joined = "\n".join(SCHEMA_STATEMENTS).lower()
    assert "create table if not exists public.dw_state" in joined
    assert "create table if not exists public.dw_projects" in joined
    assert "enable row level security" in joined
