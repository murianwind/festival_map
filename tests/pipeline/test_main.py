from pytest_bdd import given, scenarios, then, when

import fetch_festivals

scenarios("main.feature")


@given("카카오 키가 설정되어 있다")
def given_keys(monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", "service-key")
    monkeypatch.setenv("KAKAO_REST_API_KEY", "kakao-key")


@given("수집이 예외로 끝난다")
def given_failing_pipeline(ctx, monkeypatch):
    ctx["saved"] = []

    def boom(**_):
        raise RuntimeError("pipeline failed")

    monkeypatch.setattr(fetch_festivals, "run_pipeline", boom)
    monkeypatch.setattr(fetch_festivals, "load_json", lambda _path, default: default)
    monkeypatch.setattr(fetch_festivals, "save_json", lambda path, _data: ctx["saved"].append(path))


@when("수집 프로그램을 실행하면")
def when_main(ctx):
    try:
        fetch_festivals.main()
    except RuntimeError as error:
        ctx["error"] = error


@then("주소 검색 캐시를 저장한다")
def then_cache_saved(ctx):
    assert ctx["saved"] == [fetch_festivals.CACHE_PATH]


@then("예외는 그대로 전달된다")
def then_error_propagates(ctx):
    assert str(ctx["error"]) == "pipeline failed"
