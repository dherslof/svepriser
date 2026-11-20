import re
from dataclasses import asdict, dataclass
from enum import Enum


class ElpriserRegion(Enum):
    SE1 = "SE1"
    SE2 = "SE2"
    SE3 = "SE3"
    SE4 = "SE4"


@dataclass(frozen=True)
class PriceInterval:
    start: str
    end: str
    price_ore_kwh: float


@dataclass(frozen=True)
class DailyPriceSummary:
    date: str
    area: str
    city: str
    currency: str
    unit: str
    minimum: PriceInterval
    maximum: PriceInterval
    average_price_ore_kwh: float
    cheapest_intervals: tuple[PriceInterval, ...]


@dataclass(frozen=True)
class NetworkFeeRow:
    company_slug: str
    company_name: str
    area: str
    customer_type: str
    customer_label: str
    year: int
    fuse_amperage_a: int | None
    annual_consumption_kwh: int | None
    fixed_charge_kr_per_year: float
    authority_fee_kr_per_year: float
    variable_rate_ore_per_kwh: float
    total_kr_per_year: float
    total_kr_per_year_incl_vat: float | None
    change_from_year: int | None
    change_to_year: int | None
    change_percent: float | None


@dataclass(frozen=True)
class NetworkFeeMedianComparison:
    customer_type: str
    year: int
    company_total_kr_per_year: float
    median_total_kr_per_year: float
    difference_kr_per_year: float
    difference_kr_per_year_incl_vat: float | None
    difference_percent: float


@dataclass(frozen=True)
class NetworkFeeTable:
    company_id: str
    company_slug: str
    company_name: str
    legal_company_name: str
    area: str
    latest_year: int
    currency: str
    unit: str
    vat_rate_percent: float | None
    rows: tuple[NetworkFeeRow, ...]
    median_comparison: NetworkFeeMedianComparison | None
    limitations: tuple[str, ...]
    source: str | None
    source_url: str | None
    page_url: str | None
    source_fetched: str | None

    def to_records(self) -> list[dict]:
        """Return flat records suitable for later CSV or JSON serialization."""
        return [
            {
                "company_id": self.company_id,
                "legal_company_name": self.legal_company_name,
                **asdict(row),
            }
            for row in self.rows
        ]


class DataParser:
    def __init__(
        self,
        response_se1: dict,
        response_se2: dict,
        response_se3: dict,
        response_se4: dict,
    ):
        responses = {
            ElpriserRegion.SE1: response_se1,
            ElpriserRegion.SE2: response_se2,
            ElpriserRegion.SE3: response_se3,
            ElpriserRegion.SE4: response_se4,
        }
        self._summaries = {
            region: self._parse_summary(response)
            for region, response in responses.items()
        }

    @staticmethod
    def _parse_summary(response: dict) -> DailyPriceSummary:
        intervals = response.get("serie", [])
        if not intervals:
            raise ValueError("An API response contains no price intervals.")

        prices = tuple(
            PriceInterval(
                start=item["start"],
                end=item["end"],
                price_ore_kwh=float(item["spot_ore_inkl_moms"]),
            )
            for item in intervals
        )

        return DailyPriceSummary(
            date=response["idag"]["datum"],
            area=response["elomrade"],
            city=response["stad"],
            currency=response["valuta"],
            unit=response["enhet"],
            minimum=min(prices, key=lambda item: item.price_ore_kwh),
            maximum=max(prices, key=lambda item: item.price_ore_kwh),
            average_price_ore_kwh=sum(
                item.price_ore_kwh for item in prices
            ) / len(prices),
            cheapest_intervals=tuple(
                sorted(prices, key=lambda item: item.price_ore_kwh)[:5]
            ),
        )

    def get_summary(
        self, region: ElpriserRegion = ElpriserRegion.SE4
    ) -> DailyPriceSummary:
        return self._summaries[region]

    def get_minimum(
        self, region: ElpriserRegion = ElpriserRegion.SE4
    ) -> PriceInterval:
        return self.get_summary(region).minimum

    def get_maximum(
        self, region: ElpriserRegion = ElpriserRegion.SE4
    ) -> PriceInterval:
        return self.get_summary(region).maximum

    def get_average_price_ore_kwh(
        self, region: ElpriserRegion = ElpriserRegion.SE4
    ) -> float:
        return self.get_summary(region).average_price_ore_kwh

    def get_cheapest_intervals(
        self, region: ElpriserRegion = ElpriserRegion.SE4
    ) -> tuple[PriceInterval, ...]:
        return self.get_summary(region).cheapest_intervals


class NetworkFeesParser:
    """Parse a distribution company's annual household network tariffs."""

    def __init__(self, response: dict):
        self._table = self._parse_table(response)

    @staticmethod
    def _parse_customer_label(label: str) -> tuple[int | None, int | None]:
        fuse_match = re.search(r"(\d+)\s*A\b", label, re.IGNORECASE)
        consumption_match = re.search(
            r"([\d\s]+)\s*kWh/år", label, re.IGNORECASE
        )
        fuse_amperage = int(fuse_match.group(1)) if fuse_match else None
        consumption = (
            int(re.sub(r"\s", "", consumption_match.group(1)))
            if consumption_match
            else None
        )
        return fuse_amperage, consumption

    @classmethod
    def _parse_table(cls, response: dict) -> NetworkFeeTable:
        rows = []
        for customer in response.get("typkunder", []):
            label = customer["etikett"]
            fuse_amperage, consumption = cls._parse_customer_label(label)
            change = customer.get("forandring", {})
            change_from_year = change.get("fran_ar")
            change_to_year = change.get("till_ar")

            for year_text, values in customer.get("ar", {}).items():
                rows.append(
                    NetworkFeeRow(
                        company_slug=response["slug"],
                        company_name=response["namn"],
                        area=response["omrade"],
                        customer_type=customer["typkund"],
                        customer_label=label,
                        year=int(year_text),
                        fuse_amperage_a=fuse_amperage,
                        annual_consumption_kwh=consumption,
                        fixed_charge_kr_per_year=float(values["fast_kr_per_ar"]),
                        authority_fee_kr_per_year=float(
                            values["myndighetsavgift_kr_per_ar"]
                        ),
                        variable_rate_ore_per_kwh=float(
                            values["rorlig_ore_per_kwh"]
                        ),
                        total_kr_per_year=float(values["totalt_kr_per_ar"]),
                        total_kr_per_year_incl_vat=(
                            float(values["totalt_kr_per_ar_inkl_moms"])
                            if "totalt_kr_per_ar_inkl_moms" in values
                            else None
                        ),
                        change_from_year=(
                            int(change_from_year) if change_from_year else None
                        ),
                        change_to_year=(
                            int(change_to_year) if change_to_year else None
                        ),
                        change_percent=(
                            float(change["procent"]) if "procent" in change else None
                        ),
                    )
                )

        median = response.get("mot_median")
        median_comparison = (
            NetworkFeeMedianComparison(
                customer_type=median["typkund"],
                year=int(median["ar"]),
                company_total_kr_per_year=float(median["mitt_kr_per_ar"]),
                median_total_kr_per_year=float(median["median_kr_per_ar"]),
                difference_kr_per_year=float(median["skillnad_kr_per_ar"]),
                difference_kr_per_year_incl_vat=(
                    float(median["skillnad_kr_per_ar_inkl_moms"])
                    if "skillnad_kr_per_ar_inkl_moms" in median
                    else None
                ),
                difference_percent=float(median["skillnad_procent"]),
            )
            if median
            else None
        )
        vat_match = re.search(
            r"Momsen är\s+([\d,.]+)\s*%", response.get("moms_not", "")
        )

        return NetworkFeeTable(
            company_id=response.get("id", ""),
            company_slug=response["slug"],
            company_name=response["namn"],
            legal_company_name=response.get("juridiskt_namn", ""),
            area=response["omrade"],
            latest_year=int(response["senaste_ar"]),
            currency=response.get("valuta", "SEK"),
            unit=response.get("enhet", ""),
            vat_rate_percent=(
                float(vat_match.group(1).replace(",", ".")) if vat_match else None
            ),
            rows=tuple(rows),
            median_comparison=median_comparison,
            limitations=tuple(response.get("begransningar", [])),
            source=response.get("kalla"),
            source_url=response.get("kalla_url"),
            page_url=response.get("sida"),
            source_fetched=response.get("kalla_hamtad"),
        )

    def get_table(self) -> NetworkFeeTable:
        return self._table