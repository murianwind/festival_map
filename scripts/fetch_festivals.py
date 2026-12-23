"""축제 데이터 수집 진입점. 매일 GitHub Actions에서 실행한다.
실행 환경(러너)과 일정은 .github/workflows/update-festivals.yml에 있다.

환경변수:
  DATA_GO_KR_SERVICE_KEY  (필수) data.go.kr 서비스키
  KAKAO_REST_API_KEY      (선택) 없으면 주소 검색 없이 원본 좌표만 사용
"""
import collections
import datetime as dt
import os
import sys

import http_client
from festival_api import fetch_all
from festival_cleaner import clean_rows, is_expired
from festival_locator import SAME_PLACE_KM, SOURCE_NONE, FestivalLocator, Location, distance_km
from festival_record import to_record
from festival_store import is_suspicious_drop, load_json, save_json
from holiday_source import HOLIDAY_ICS_URL, holidays_from_year, parse_ics
from kakao_geocoder import KakaoGeocoder
from region_classifier import classify_region

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUTPUT_PATH = os.path.join(ROOT, "docs", "festivals.json")
CACHE_PATH = os.path.join(ROOT, "data", "geocode_cache.json")
SEOUL = dt.timezone(dt.timedelta(hours=9), "KST")  # 서머타임이 없어 고정 오프셋으로 충분 (tzdata 불필요)
HOLIDAY_WARN_DAYS = 365


class _NoGeocoder:
    def search(self, query):
        return None


def _load_holidays(fetch_holidays, previous, today):
    try:
        holidays = holidays_from_year(fetch_holidays(), today.year)
        if not holidays:
            raise ValueError(f"{today.year}년 이후 공휴일이 0건입니다")
        return holidays, True
    except Exception as error:  # 공휴일은 없어도 주말로 동작하므로 수집 전체를 멈추지 않는다
        print(f"[경고] 공휴일 캘린더를 받지 못해 이전 값을 씁니다: {error}")
        return (previous or {}).get("holidays", {}), False


def _carry_over_locations(record, old, found):
    """검색 장애 중인 축제에 이전 결과의 위치를 보탠다(1km 안의 위치는 같은 곳으로 본다).

    이름·기간이 같아도 개최 장소(place)나 지역(region)이 다르면 옛 좌표를 이어 쓰지 않는다.
    (겹치는 id의 접미사는 처리 순서로 정해져 같은 id가 다른 지역 축제를 가리킬 수 있다)
    한계: place가 이전·현재 모두 비어 있으면 같은 장소로 본다(위치를 잃는 것보다 이어 쓰는 쪽을 택함).
    이전 레코드에는 위치별 출처가 없어, 보탠 위치는 모두 이전 대표 출처로 기록한다.
    보탠 위치가 하나라도 있으면 True.
    """
    if not old or old.get("place") != record["place"] or old.get("region") != record["region"]:
        return False
    extra = [
        Location(item["lat"], item["lon"], old.get("locationSource", SOURCE_NONE))
        for item in old.get("locations", [])
    ]
    extra = [loc for loc in extra if all(distance_km(loc, known) > SAME_PLACE_KM for known in found)]
    if not extra:
        return False
    record["locations"] += [{"lat": loc.lat, "lon": loc.lon} for loc in extra]
    if not found:
        record["locationSource"] = extra[0].source
    return True


def _running_count(previous, today):
    """이전 결과에서 오늘 기준으로 아직 끝나지 않은 축제 수. 정상적으로 끝난 축제는 급감 판정에서 뺀다."""
    return sum(
        not is_expired(
            {"dateStatus": r.get("dateStatus"), "fstvlStartDate": r.get("start"), "fstvlEndDate": r.get("end")},
            today,
        )
        for r in (previous or {}).get("festivals", [])
    )


def _unique_id(base, used):
    """같은 id가 이미 나왔으면 순서대로 -2, -3을 붙인다.

    유사 병합으로 기간이 넓어지면 다른 지역의 같은 이름 축제와 id 재료(이름·기간)가 같아질 수 있다.
    원본 순서가 같으면 붙는 번호도 같아 다음 수집에서도 id가 유지된다.
    """
    used[base] += 1
    return base if used[base] == 1 else f"{base}-{used[base]}"


def run_pipeline(today, fetch_rows, fetch_holidays, geocoder, cache, previous, generated_at):
    """저장할 결과 dict. 결과가 의심스러우면 None."""
    rows = fetch_rows()
    previous_count = _running_count(previous, today)
    # 원본은 이전 원본 건수와 비교한다(예전 파일처럼 기록이 없으면 진행 중인 축제 수와 비교)
    previous_source = ((previous or {}).get("meta") or {}).get("sourceCount") or previous_count
    if is_suspicious_drop(len(rows), previous_source):
        print(f"[중단] 원본 {len(rows)}건(이전 {previous_source}건) - 기존 파일을 유지합니다. "
              "원본이 실제로 줄어든 것이 맞으면 docs/festivals.json의 meta.sourceCount를 "
              "지금 원본 건수로 고친 뒤 다시 실행하세요.")
        return None

    holidays, holidays_fresh = _load_holidays(fetch_holidays, previous, today)
    locator = FestivalLocator(geocoder, cache, today)
    previous_by_id = {r.get("id"): r for r in (previous or {}).get("festivals", [])}
    records, unresolved, carried = [], [], []
    used_ids = collections.Counter()
    for row in clean_rows(rows, today):
        unsearched_before = len(locator.failures) + locator.skipped
        locations = locator.locate_all(row["_members"])
        search_failed = len(locator.failures) + locator.skipped > unsearched_before  # 이 축제 때문에 검색이 막혔는지
        region = classify_region(row.get("rdnmadr"), row.get("lnmadr"), row.get("insttNm"))
        record = to_record(row, locations, region)
        record["id"] = _unique_id(record["id"], used_ids)
        records.append(record)
        if search_failed and _carry_over_locations(record, previous_by_id.get(record["id"]), locations):
            carried.append(record["name"])
        elif not locations:
            unresolved.append(f"{row.get('fstvlNm')} | {row.get('rdnmadr')} | {row.get('lnmadr')}")

    if is_suspicious_drop(len(records), previous_count):
        print(f"[중단] 정리 후 {len(records)}건(이전 진행 중 {previous_count}건) - 기존 파일을 유지합니다.")
        return None

    if locator.failures:
        reasons = "; ".join(dict.fromkeys(locator.failures))  # 중복 없이 처음 나온 순서대로
        stopped = " - 연속 실패로 이후 검색을 중단했습니다" if locator.halted else ""
        print(f"[경고] 주소 검색 {len(locator.failures)}건 실패(캐시에 남기지 않음){stopped}: {reasons}")
    if carried:
        print(f"[경고] 주소 검색 장애로 {len(carried)}건은 이전 결과의 위치를 이어 씁니다: {', '.join(carried)}")
    for line in unresolved:
        print(f"[위치 미확인] {line}")
    coverage_end = max(holidays) if holidays else None
    if coverage_end and coverage_end < (today + dt.timedelta(days=HOLIDAY_WARN_DAYS)).isoformat():
        print(f"[경고] 공휴일 캘린더가 {coverage_end}까지만 있습니다.")

    return {
        "meta": {
            "generatedAt": generated_at,
            "sourceCount": len(rows),
            "festivalCount": len(records),
            "holidaysFresh": holidays_fresh,
            "holidayCoverageEnd": coverage_end,
            "locationSources": dict(collections.Counter(r["locationSource"] for r in records)),
        },
        "holidays": holidays,
        "festivals": records,
    }


def main():
    service_key = os.environ.get("DATA_GO_KR_SERVICE_KEY", "").strip()
    if not service_key:
        print("DATA_GO_KR_SERVICE_KEY가 없습니다.")
        return 1
    kakao_key = os.environ.get("KAKAO_REST_API_KEY", "").strip()
    geocoder = KakaoGeocoder(kakao_key, http_client.get_text) if kakao_key else _NoGeocoder()

    now = dt.datetime.now(SEOUL)
    cache = load_json(CACHE_PATH, {})
    try:
        output = run_pipeline(
            today=now.date(),
            fetch_rows=lambda: fetch_all(service_key, http_client.get_text),
            fetch_holidays=lambda: parse_ics(http_client.get_text(HOLIDAY_ICS_URL)),
            geocoder=geocoder,
            cache=cache,
            previous=load_json(OUTPUT_PATH, None),
            generated_at=now.isoformat(timespec="seconds"),
        )
    finally:
        if kakao_key:
            save_json(CACHE_PATH, cache)  # 중간에 실패하거나 결과를 버려도 검색 비용은 아낀다
    if output is None:
        return 1
    save_json(OUTPUT_PATH, output)
    print(f"[완료] 축제 {output['meta']['festivalCount']}건, 위치 {output['meta']['locationSources']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
