"""The app uvicorn serves, configured from the environment.

uvicorn zapp_atlas.asgi:app
"""

from zapp_atlas.main import create_app
from zapp_atlas.settings import load_settings

app = create_app(load_settings())
