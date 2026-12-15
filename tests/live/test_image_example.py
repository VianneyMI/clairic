"""Compare the image example with the values printed on the sample page."""

import pytest

from clairic import Clairic
from examples.images import extract_page


@pytest.mark.live
def test_cecrl_page(clairic: Clairic) -> None:
    result = extract_page(clairic)

    assert result.usage.state_tokens == 0
    assert result.usage.image_tokens > 0
    assert not result.truncated
    data = result.data
    assert data.chapter.value == "Résultats des centres de langues"
    assert data.page.value == 12
    assert data.coverage_percent.value == 76
    assert data.students.value == 2_400
    assert data.year.value == 2025
    assert data.correlation.value == 0.78
    assert data.annual_progress.value == 1.1

    assert data.rankings.valid and data.rankings.complete
    assert [
        (row.rank, row.university, row.score_out_of_20, row.b2_percent)
        for row in data.rankings.value
    ] == [
        (1, "Centre des Pins", 17.25, 92.5),
        (2, "Institut du Lac", 16.80, 89.3),
        (3, "Campus des Arts", 16.05, 87.6),
        (4, "Institut du Canal", 15.60, 83.8),
        (5, "Centre des Dunes", 15.15, 81.2),
        (6, "Campus du Parc", 14.75, 77.4),
        (7, "Institut des Rives", 14.30, 74.9),
        (8, "Centre du Midi", 13.65, 71.8),
        (9, "Campus du Port", 12.95, 66.7),
        (10, "Institut du Val", 12.20, 62.1),
    ]
