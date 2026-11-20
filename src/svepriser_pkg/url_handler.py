import json
import urllib.request
from urllib.error import HTTPError, URLError

from svepriser_pkg.data_parser import DataParser, ElpriserRegion, NetworkFeesParser

class URLHandler:
    def __init__(self, url_idag, url_idag_bolag):
        self.url_idag = url_idag
        self.url_idag_bolag = url_idag_bolag
        self.request_timeout = 10
        self.default_bolag = "e-on-energidistribution-ab-syd-mellersta"

    def get_cost_idag(self) -> DataParser:
        responses = {
            region: self.__query_http(f"{self.url_idag}{region.value}")
            for region in ElpriserRegion
        }
        return DataParser(
            response_se1=responses[ElpriserRegion.SE1],
            response_se2=responses[ElpriserRegion.SE2],
            response_se3=responses[ElpriserRegion.SE3],
            response_se4=responses[ElpriserRegion.SE4],
        )

    def get_cost_idag_bolag(self, bolag=None) -> NetworkFeesParser:
        bolag = bolag or self.default_bolag
        response = self.__query_http(f"{self.url_idag_bolag}/{bolag}")
        return NetworkFeesParser(response)

    def __query_http(self, url):
        try:
            with urllib.request.urlopen(url, timeout=self.request_timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"HTTP {exc.code} for {url}: {body or exc.reason}"
            ) from exc
        except URLError as exc:
            raise RuntimeError(f"Could not reach {url}: {exc.reason}") from exc