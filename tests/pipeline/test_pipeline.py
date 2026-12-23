import contextlib
import datetime as dt
import io

from pytest_bdd import given, parsers, scenarios, then, when

from fetch_festivals import run_pipeline

scenarios("pipeline.feature")


def _raw(i):
    return {
        "fstvlNm": f"축제{i}", "fstvlStartDate": "2026-10-10", "fstvlEndDate": "2026-10-11",
        "latitude": "37.5", "longitude": "127.0", "rdnmadr": "서울특별시 중구 세종대로 110",
        "lnmadr": "", "insttNm": "서울특별시", "insttCode": "1",
    }


class NoGeocoder:
    def search(self, query):
        return None


class GoodGeocoder:
    def search(self, query):
        return 37.5, 127.0


class DownGeocoder:
    def search(self, query):
        raise RuntimeError("quota exceeded")


def _address_only(i):
    return {**_raw(i), "latitude": "", "longitude": ""}


def _run(ctx, geocoder, previous):
    return run_pipeline(
        today=ctx["today"],
        fetch_rows=lambda: ctx["rows"],
        fetch_holidays=lambda: {},
        geocoder=geocoder,
        cache={},
        previous=previous,
        generated_at="2026-09-27T05:00:00+09:00",
    )


@given(parsers.re(r"주소 검색이 정상일 때 주소만 있는 축제 (?P<count>\d+)건을 수집한 결과가 이전 저장 파일이다"))
def given_previous_run(ctx, count):
    ctx["rows"] = [_address_only(i) for i in range(int(count))]
    ctx["previous"] = _run(ctx, GoodGeocoder(), None)


@given("주소 검색에 장애가 있다")
def given_geocoder_down(ctx):
    ctx["geocoder"] = DownGeocoder()


@given("주소 검색 결과가 없다")
def given_geocoder_empty(ctx):
    ctx["geocoder"] = NoGeocoder()


@given(parsers.re(r"이전 저장 파일에 축제가 (?P<count>\d+)건 있다"))
def given_previous(ctx, count):
    ctx["previous"] = {"festivals": [{}] * int(count), "holidays": {}}


@given(parsers.re(r'이전 저장 파일의 공휴일이 "(?P<day>[^"]*)"이다'))
def given_previous_holidays(ctx, day):
    ctx["previous"] = {"festivals": [], "holidays": {day: "개천절"}}


@given("이번 수집 원본이 0건이다")
def given_empty(ctx):
    ctx["rows"] = []


@given(parsers.re(r"이번 수집 결과 축제가 (?P<count>\d+)건이다"))
def given_rows(ctx, count):
    ctx["rows"] = [_raw(i) for i in range(int(count))]


@given(parsers.re(r"이전 저장 파일에 어제 끝난 축제가 (?P<ended>\d+)건, 진행 중인 축제가 (?P<running>\d+)건 있다"))
def given_previous_with_ended(ctx, ended, running):
    yesterday = (ctx["today"] - dt.timedelta(days=1)).isoformat()
    later = (ctx["today"] + dt.timedelta(days=2)).isoformat()
    ctx["previous"] = {
        "festivals": [{"dateStatus": "ok", "start": "2026-12-01", "end": yesterday}] * int(ended)
        + [{"dateStatus": "ok", "start": "2026-12-01", "end": later}] * int(running),
        "holidays": {},
    }


@given(parsers.re(r"이번 수집 결과 진행 중인 축제가 (?P<count>\d+)건이다"))
def given_running_rows(ctx, count):
    start = ctx["today"].isoformat()
    end = (ctx["today"] + dt.timedelta(days=2)).isoformat()
    ctx["rows"] = [{**_raw(i), "fstvlStartDate": start, "fstvlEndDate": end} for i in range(int(count))]


@given(parsers.re(r"이전 저장 파일의 원본이 (?P<source>\d+)건이고 축제가 (?P<count>\d+)건 있다"))
def given_previous_with_source(ctx, source, count):
    ctx["previous"] = {"meta": {"sourceCount": int(source)}, "festivals": [{}] * int(count), "holidays": {}}


@given("공휴일 캘린더에 올해 이후 공휴일이 없다")
def given_holidays_empty(ctx):
    ctx["holidays"] = {"2025-12-25": "기독탄신일"}


@then("저장한 요약에는 공휴일이 새로 받은 값이 아니라고 적힌다")
def then_holidays_not_fresh(ctx):
    assert ctx["output"]["meta"]["holidaysFresh"] is False


@given("공휴일 캘린더 받기가 실패한다")
def given_holiday_fail(ctx):
    ctx["holiday_fails"] = True


@when("수집을 실행하면")
def when_run(ctx):
    def fetch_holidays():
        if ctx.get("holiday_fails"):
            raise RuntimeError("down")
        return ctx.get("holidays", {"2026-12-25": "기독탄신일"})

    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        ctx["output"] = run_pipeline(
            today=ctx["today"],
            fetch_rows=lambda: ctx["rows"],
            fetch_holidays=fetch_holidays,
            geocoder=ctx.get("geocoder", NoGeocoder()),
            cache={},
            previous=ctx.get("previous"),
            generated_at="2026-09-27T05:00:00+09:00",
        )
    ctx["log"] = log.getvalue()
    print(ctx["log"], end="")


@then("저장하지 않는다")
def then_not_saved(ctx):
    assert ctx["output"] is None


@then("저장한다")
def then_saved(ctx):
    assert ctx["output"] is not None


@then(parsers.re(r'저장한 공휴일은 "(?P<day>[^"]*)"이다'))
def then_holidays(ctx, day):
    assert list(ctx["output"]["holidays"]) == [day]


@then(parsers.re(r'저장한 요약의 위치 출처 "(?P<source>[^"]*)" 건수는 (?P<count>\d+)이다'))
def then_stats(ctx, source, count):
    assert ctx["output"]["meta"]["locationSources"][source] == int(count)


@then("저장한 축제의 위치는 이전 결과와 같다")
def then_same_locations(ctx):
    def by_id(output):
        return {r["id"]: (r["locations"], r["locationSource"]) for r in output["festivals"]}

    assert by_id(ctx["output"]) == by_id(ctx["previous"])


class AddressGeocoder:
    """A로는 서울, B로는 부산 좌표를 돌려주고, fail_on이 든 질의는 예외를 던진다."""

    def __init__(self, fail_on=None):
        self.fail_on = fail_on

    def search(self, query):
        if self.fail_on and self.fail_on in query:
            raise RuntimeError("quota exceeded")
        return (37.5, 127.0) if "A로" in query else (35.1, 129.0)


@given("축제의 개최 장소가 이전과 달라졌다")
def given_place_changed(ctx):
    for row in ctx["rows"]:
        row["opar"] = "다른 장소"


@given("이전 결과에 없는 새 축제가 하나 더 있다")
def given_new_festival(ctx):
    ctx["rows"] = ctx["rows"] + [_address_only(99)]


@given("같은 축제가 서로 다른 두 주소로 등록되어 있고 정상일 때 수집한 결과가 이전 저장 파일이다")
def given_merged_festival(ctx):
    base = _address_only(0)
    ctx["rows"] = [
        {**base, "rdnmadr": "서울특별시 중구 A로 1"},
        {**base, "rdnmadr": "부산광역시 중구 B로 1"},
    ]
    ctx["previous"] = _run(ctx, AddressGeocoder(), None)


@given("두 번째 주소의 검색에만 장애가 있다")
def given_second_address_down(ctx):
    ctx["geocoder"] = AddressGeocoder(fail_on="B로")


@then(parsers.re(r"저장한 첫 축제의 위치는 (?P<count>\d+)곳이다"))
def then_first_location_count(ctx, count):
    assert len(ctx["output"]["festivals"][0]["locations"]) == int(count)


@given(parsers.re(r"주소 검색이 정상일 때 좌표가 있는 축제 (?P<count>\d+)건을 수집한 결과가 이전 저장 파일이다"))
def given_previous_with_coords(ctx, count):
    ctx["rows"] = [_raw(i) for i in range(int(count))]
    ctx["previous"] = _run(ctx, GoodGeocoder(), None)


@given("축제들의 좌표가 이전과 달라졌다")
def given_coords_changed(ctx):
    for row in ctx["rows"]:
        row["latitude"], row["longitude"] = "35.2", "129.1"
    # 좌표가 없는 행이 먼저 연속 실패를 일으켜 검색을 중단시키도록, 주소만 있는 행을 앞에 둔다
    ctx["rows"] = [_address_only(100 + i) for i in range(6)] + ctx["rows"]


@then("저장한 첫 축제의 위치는 1곳이다")
def then_first_has_one(ctx):
    assert len(_first_with_coords(ctx)["locations"]) == 1


@then("저장한 첫 축제의 위치는 이전과 다른 새 좌표다")
def then_first_is_new(ctx):
    assert _first_with_coords(ctx)["locations"] == [{"lat": 35.2, "lon": 129.1}]


def _first_with_coords(ctx):
    return next(r for r in ctx["output"]["festivals"] if r["name"] == "축제0")


@given("도로명주소로만 정상 수집한 축제가 이전 저장 파일이다")
def given_road_only_previous(ctx):
    ctx["rows"] = [{**_address_only(0), "rdnmadr": "서울특별시 중구 A로 1"}]
    ctx["previous"] = _run(ctx, AddressGeocoder(), None)


@given("같은 축제에 다른 곳의 지번주소가 추가되고 도로명주소 검색에만 장애가 있다")
def given_jibun_added_road_down(ctx):
    ctx["rows"][0]["lnmadr"] = "부산광역시 중구 B로 1"
    ctx["geocoder"] = AddressGeocoder(fail_on="A로")


@then("중단 안내에 원본이 실제로 줄었을 때 기준값을 고치는 방법이 나온다")
def then_recovery_hint(ctx):
    out = ctx["log"]
    assert "meta.sourceCount" in out and "docs/festivals.json" in out


@given(parsers.re(r'서울에서 기간이 하루 어긋난 "(?P<name>[^"]*)" 두 건과 부산에서 두 기간을 덮는 같은 이름 한 건을 수집한다'))
def given_widened_merge(ctx, name):
    seoul = {**_raw(0), "fstvlNm": name}
    busan = {**seoul, "rdnmadr": "부산광역시 중구 중앙대로 1", "insttNm": "부산광역시",
             "latitude": "35.1", "longitude": "129.0"}
    ctx["rows"] = [
        {**seoul, "fstvlStartDate": "2026-10-01", "fstvlEndDate": "2026-10-04"},
        {**busan, "fstvlStartDate": "2026-10-01", "fstvlEndDate": "2026-10-05"},
        {**seoul, "fstvlStartDate": "2026-10-02", "fstvlEndDate": "2026-10-05"},
    ]


@then(parsers.re(r"저장한 축제는 (?P<count>\d+)건이다"))
def then_festival_count(ctx, count):
    assert len(ctx["output"]["festivals"]) == int(count)


@then("저장한 축제의 id는 모두 다르다")
def then_unique_ids(ctx):
    ids = [r["id"] for r in ctx["output"]["festivals"]]
    assert len(ids) == len(set(ids))


@given("주소만 있는 부산 축제의 이전 결과가 같은 id의 서울 축제 위치로 되어 있다")
def given_previous_other_region(ctx):
    ctx["rows"] = [{**_address_only(0), "rdnmadr": "부산광역시 중구 B로 1", "insttNm": "부산광역시"}]
    previous = _run(ctx, AddressGeocoder(), None)
    previous["festivals"][0].update(region="서울특별시", locations=[{"lat": 37.5, "lon": 127.0}])
    ctx["previous"] = previous
