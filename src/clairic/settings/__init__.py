"""Settings of Clairic fields, declared as the answer's last type argument.

Each Clairic field type has a settings class that declares the settings Clairic accepts, with
their defaults. Subclass it with constants, and pass the subclass after the answer's type argument:

```python
class UsdAmount(NumberSettings):
    unit = "USD"
    decimals = 2


class Invoice(BaseModel):
    total: NumberAnswer[float, UsdAmount] = Field(description="Amount due including shipping")
```

A field without settings uses Clairic's defaults. Estimates and forecasts always need settings,
since their bounds are required. Settings classes are checked when they are defined (see
`FieldSettings`), and the compiler refuses combinations that depend on the type argument, such as
`decimals` on a list of texts. Instructions are not settings: give them with
`Field(description=...)`.

Source: https://developers.cloudflare.com/workers-ai/models/clairic/
"""

from clairic.settings._base import FieldSettings
from clairic.settings.distributions import DateEstimateSettings, EstimateSettings, ForecastSettings
from clairic.settings.generated import (
    BooleanSettings,
    EnumSettings,
    NumberSettings,
    ObjectSettings,
    SourceOnlySettings,
    TextSettings,
)
from clairic.settings.lists import ListSettings, SourceOnlyListSettings
from clairic.settings.literals import CalendarStep, DurationUnit, Interval, Scale
from clairic.settings.typed import (
    ComputeSettings,
    DateSettings,
    DatetimeSettings,
    DurationSettings,
    TimeSettings,
)

__all__ = [
    "BooleanSettings",
    "CalendarStep",
    "ComputeSettings",
    "DateEstimateSettings",
    "DateSettings",
    "DatetimeSettings",
    "DurationSettings",
    "DurationUnit",
    "EnumSettings",
    "EstimateSettings",
    "FieldSettings",
    "ForecastSettings",
    "Interval",
    "ListSettings",
    "NumberSettings",
    "ObjectSettings",
    "Scale",
    "SourceOnlyListSettings",
    "SourceOnlySettings",
    "TextSettings",
    "TimeSettings",
]
