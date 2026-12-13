"""Translation between extraction models and the Clairic request and response.

- `models`: the `fields` of an extraction model, and the model built back from the answers.
- `names`: the field name sent to Clairic.
- `annotations`: the answer class, type argument and settings class of a field.
- `options`: the field type and the options its answer type implies.
- `properties`: the properties of objects.
"""

from clairic._compile.models import build_data, compile_fields

__all__ = ["build_data", "compile_fields"]
