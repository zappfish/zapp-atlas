"""The LinkML schema as the server reads it, without LinkML.

``make schema`` writes ``_gen/meta.py`` from the YAML.
"""

from zapp_atlas.schema._gen.meta import CLASSES, ENUMS

__all__ = ["CLASSES", "ENUMS"]
