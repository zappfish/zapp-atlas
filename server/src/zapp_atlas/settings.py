from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = PACKAGE_DIR / "db" / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "zapp.db"
DEFAULT_UPLOAD_DIR = DEFAULT_DATA_DIR / "uploads"
DEFAULT_CHEM_CACHE_PATH = DEFAULT_DATA_DIR / "chebi_and_vehicle_cache.db"
# The ontology bundle built by extdata/ at the repo root (see its README).
# The Docker image puts it at the same place relative to the package.
DEFAULT_EXTDATA_DIR = PACKAGE_DIR.parents[2] / "extdata" / "dist"
DEFAULT_MAX_UPLOAD_BYTES = 50 * 1024 * 1024
DEFAULT_ORCID_BASE_URL = "https://orcid.org"
DEFAULT_ORCID_REDIRECT_URI = "http://127.0.0.1:8000/registered"


class AppSettings(BaseSettings):
    # Frozen: settings are fixed when the app is built.
    model_config = SettingsConfigDict(
        frozen=True,
        env_file=".env",
        env_prefix="ZAPP_",
        env_ignore_empty=True,
        extra="ignore",
        str_strip_whitespace=True,
    )

    db_path: Path = DEFAULT_DB_PATH
    upload_dir: Path = DEFAULT_UPLOAD_DIR
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES
    skip_seed: bool = False

    # Prebuilt ChEBI lookup cache (`python -m zapp_atlas.chem.build_cache`).
    # Optional: without it the chemical picker falls back to NodeNorm alone.
    chem_cache_path: Path = DEFAULT_CHEM_CACHE_PATH

    # Built ontology bundle (`just extdata`). Optional: without it /extdata
    # answers 404 and the rest of the app is unaffected.
    extdata_dir: Path = DEFAULT_EXTDATA_DIR

    aws_endpoint_url_s3: str | None = None
    bucket_name: str | None = None
    bucket_public_url_prefix: str | None = None

    orcid_client_id: str = ""
    orcid_client_secret: str = ""
    orcid_redirect_uri: str = DEFAULT_ORCID_REDIRECT_URI
    orcid_base_url: str = DEFAULT_ORCID_BASE_URL

    # Point at a running Vite dev server (e.g. http://localhost:5173) to load
    # the editing client's modules from it, giving HMR while FastAPI still
    # serves the surrounding page. Blank uses the built client/dist assets.
    vite_dev_server: str = ""

    # Local development only: enables /auth/dev/login, which signs in a fake
    # identity without contacting ORCID. MUST stay false in any deployment —
    # it is an unauthenticated way to obtain a session cookie.
    dev_auth: bool = False

    # Set by fly-deploy.yml from the GitHub release being deployed.
    release_tag: str | None = None
    release_discussion_url: str | None = None
    release_is_prerelease: bool = False


def load_settings(**overrides) -> AppSettings:
    return AppSettings(**overrides)
