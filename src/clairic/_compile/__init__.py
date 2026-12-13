"""Translation between extraction models and the Clairic request and response.

A field annotated `Answer[TypeArgument, Settings]` becomes one Clairic field definition. Each key
of the definition comes from one part of the annotation:

- `models`: the `fields` of an extraction model, and the model built back from the answers.
- `names`: the field name sent to Clairic.
- `annotations`: the answer class, type argument and settings class of a field.
- `type_systems`: the Clairic field type, from the answer class or its type argument.
- `type_arguments`: the keys the type argument implies, such as `integer` and list `items`.
- `settings`: the checks that the settings class fits the type argument.
- `properties`: the properties of objects.
"""

from clairic._compile.models import FieldDefinition, build_data, compile_fields

__all__ = ["FieldDefinition", "build_data", "compile_fields"]
