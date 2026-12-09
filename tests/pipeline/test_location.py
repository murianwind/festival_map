import json
import re

from pytest_bdd import given, parsers, scenarios, then, when

from festival_locator import FestivalLocator

scenarios("location.feature")


class FakeGeocoder:
    def __init__(self):
        self.results = {}
        self.calls = 0
        self.error = None
        self.fail_pattern = None  # 호출 순서별 실패 여부 (True면 예외). 끝나면 마지막 값을 반복
        self.fail_index = 0

    def search(self, query):
        self.calls += 1
        if self.fail_pattern is not None:
            fails = self.fail_pattern[min(self.fail_index, len(self.fail_pattern) - 1)]
            self.fail_index += 1
            if fails:
                raise RuntimeError("quota exceeded")
            return None
        if self.error:
            raise self.error
        return self.results.get(query)


def _locator(ctx):
    geocoder = ctx.setdefault("geocoder", FakeGeocoder())
    cache = ctx.setdefault("cache", {})
    locator = ctx.setdefault("locator", FestivalLocator(geocoder, cache, ctx["today"]))
    return locator


def _row(ctx):
    return ctx.setdefault("row", {"latitude": "", "longitude": "", "rdnmadr": "", "lnmadr": ""})


@given("주소 검색 결과가 다음과 같다:")
def given_results(ctx, datatable):
    geocoder = ctx.setdefault("geocoder", FakeGeocoder())
    for query, lat, lon in datatable[1:]:
        geocoder.results[query] = (float(lat), float(lon))


@given(parsers.re(r'축제의 좌표는 "(?P<lat>[^"]*)", "(?P<lon>[^"]*)"이다'))
def given_coords(ctx, lat, lon):
    _row(ctx).update(latitude=lat, longitude=lon)


@given(parsers.re(r'축제의 도로명주소는 "(?P<addr>[^"]*)"이다'))
def given_road(ctx, addr):
    _row(ctx)["rdnmadr"] = addr


@given(parsers.re(r'축제의 지번주소는 "(?P<addr>[^"]*)"이다'))
def given_jibun(ctx, addr):
    _row(ctx)["lnmadr"] = addr


@given(parsers.re(r'좌표가 없고 도로명주소가 "(?P<addr>[^"]*)"인 축제가 (?P<count>\d+)개 있다'))
def given_many(ctx, addr, count):
    ctx["rows"] = [
        {"latitude": "", "longitude": "", "rdnmadr": addr, "lnmadr": ""} for _ in range(int(count))
    ]


@given(parsers.re(r"좌표가 없고 도로명주소가 서로 다른 축제가 (?P<count>\d+)개 있다"))
def given_distinct(ctx, count):
    ctx["rows"] = [
        {"latitude": "", "longitude": "", "rdnmadr": f"경상북도 김천시 없는로 {n}", "lnmadr": ""}
        for n in range(int(count))
    ]


@given(parsers.re(r'"(?P<query>[^"]*)" 검색이 "(?P<day>[^"]*)"에 실패한 기록이 캐시에 있다'))
def given_failed_cache(ctx, query, day):
    ctx.setdefault("cache", {})[query] = {"lat": None, "lon": None, "checkedAt": day}


@given("주소 검색이 항상 예외를 던진다")
def given_failing_geocoder(ctx):
    ctx["geocoder"] = FakeGeocoder()
    ctx["geocoder"].error = RuntimeError("quota exceeded")


@given("주소 검색이 4번 실패한 뒤 성공하고 다시 계속 실패한다")
def given_recovering_geocoder(ctx):
    ctx["geocoder"] = FakeGeocoder()
    ctx["geocoder"].fail_pattern = [True] * 4 + [False] + [True]


@given(parsers.re(r'"(?P<query>[^"]*)" 캐시 항목이 (?P<raw>.+)이다'))
def given_broken_cache(ctx, query, raw):
    ctx.setdefault("cache", {})[query] = json.loads(raw)


@when("위치를 결정하면")
def when_locate(ctx):
    ctx["location"] = _locator(ctx).locate(_row(ctx))


@when("모든 축제의 위치를 결정하면")
def when_locate_all(ctx):
    locator = _locator(ctx)
    ctx["locations"] = [locator.locate(row) for row in ctx["rows"]]


@then(parsers.re(r"위치는 (?P<lat>[\d.]+), (?P<lon>[\d.]+)이다"))
def then_position(ctx, lat, lon):
    loc = ctx["location"]
    assert (loc.lat, loc.lon) == (float(lat), float(lon))


@then("위치는 없다")
def then_no_position(ctx):
    assert ctx["location"].lat is None and ctx["location"].lon is None


@then(parsers.re(r'위치 출처는 "(?P<source>[^"]*)"이다'))
def then_source(ctx, source):
    assert ctx["location"].source == source


@then(parsers.re(r"주소 검색은 (?P<count>\d+)회 호출된다"))
def then_calls(ctx, count):
    assert ctx.get("geocoder", FakeGeocoder()).calls == int(count)


@given(parsers.re(r"원본 행들의 좌표가 (?P<coords>.+)이다"))
def given_member_coords(ctx, coords):
    rows = []
    for pair in re.findall(r'"([^"]*)"', coords):
        lat, lon = [part.strip() for part in pair.split(",")]
        rows.append({"latitude": lat, "longitude": lon, "rdnmadr": "", "lnmadr": ""})
    ctx["rows"] = rows


@when("축제의 모든 위치를 모으면")
def when_collect(ctx):
    ctx["locations"] = _locator(ctx).locate_all(ctx["rows"])


@then(parsers.re(r"위치는 (?P<count>\d+)개다"))
def then_location_count(ctx, count):
    assert len(ctx["locations"]) == int(count)


@then("캐시에는 아무 기록도 없다")
def then_empty_cache(ctx):
    assert ctx["cache"] == {}


@then(parsers.re(r"검색 실패는 (?P<count>\d+)건 기록된다"))
def then_failures(ctx, count):
    assert len(ctx["locator"].failures) == int(count)


@then("찾은 위치는 없다")
def then_no_positions(ctx):
    assert all(loc.lat is None for loc in ctx["locations"])


@then("주소 검색이 중단되었다")
def then_halted(ctx):
    assert ctx["locator"].halted
