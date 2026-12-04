from zapp_atlas.db.db import get_engine, init_db
from zapp_atlas.settings import load_settings

if __name__ == "__main__":
    db_path = load_settings().db_path
    print(f"Initializing database at {db_path}")
    init_db(get_engine(db_path))
