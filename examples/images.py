"""Read the CECRL indicators and university ranking from a French document image.

Run `uv run python examples/images.py` with CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN
set in the environment or a local .env file. Pass a path to try another page of the same kind.
"""

import argparse
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

from clairic import Clairic, ListAnswer, ListSettings, NumberAnswer, Result, TextAnswer

SAMPLE = Path(__file__).with_name("cecrl-sample.png")


class Ranking(BaseModel):
    """One row of the university ranking, with percentages on a 0 to 100 scale."""

    rank: int
    university: str = Field(description="Centre universitaire, exactly as printed")
    score_out_of_20: float = Field(description="Score moyen /20, with the comma as decimal point")
    b2_percent: float = Field(description="Taux de réussite B2 as a percentage from 0 to 100")


class TableSettings(ListSettings):
    max_items = 20


class Page(BaseModel):
    """The chapter heading, footer, boxed CECRL indicators and ranking table."""

    chapter: TextAnswer = Field(description="French chapter title without the chapter number")
    page: NumberAnswer[int] = Field(description="Page number in the green footer")
    coverage_percent: NumberAnswer[float] = Field(
        description="Couverture des programmes de licence, as a percentage from 0 to 100"
    )
    students: NumberAnswer[int] = Field(description="Échantillon, number of students evaluated")
    year: NumberAnswer[int] = Field(description="Year the students were evaluated")
    correlation: NumberAnswer[float] = Field(description="Correlation between overall score and B2")
    annual_progress: NumberAnswer[float] = Field(description="Mean annual gain in CECRL levels")
    rankings: ListAnswer[Ranking, TableSettings] = Field(
        description="All rows of the centre universitaire table in the printed order"
    )


def extract_page(client: Clairic, image: Path = SAMPLE) -> Result[Page]:
    """Send only the image, without transcribing the page into the text input."""

    return client.extract("", Page, images=[image])


def main() -> None:
    parser = argparse.ArgumentParser(description="Read a CECRL university ranking table.")
    parser.add_argument("image", nargs="?", type=Path, default=SAMPLE, help="PNG, JPEG or WebP")
    args = parser.parse_args()
    load_dotenv()
    with Clairic() as client:
        result = extract_page(client, args.image)

    data = result.data
    print(f"{data.chapter.value} (page {data.page.value})")
    print(f"Échantillon en {data.year.value} : {data.students.value} étudiants")
    print(f"Couverture : {data.coverage_percent.value} %")
    print(f"Corrélation : {data.correlation.value}")
    print(f"Progression annuelle : {data.annual_progress.value} niveau CECRL")
    print()
    print(f"{'Rang':>4}  {'Centre universitaire':<22}  {'Score /20':>9}  {'Réussite B2':>11}")
    for row in data.rankings.value:
        print(
            f"{row.rank:>4}  {row.university:<22}  {row.score_out_of_20:>9.2f}"
            f"  {row.b2_percent:>9.1f} %"
        )
    print()
    usage = result.usage
    print(f"Input tokens: {usage.input_tokens} including {usage.image_tokens} image tokens")


if __name__ == "__main__":
    main()
