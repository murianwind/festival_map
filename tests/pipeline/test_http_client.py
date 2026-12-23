import re
import subprocess
import urllib.parse

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

import http_client
from festival_api import build_url

scenarios("http_client.feature")

TRICKY_VALUE = 'a"b\\c\nd'


class FakeRun:
    def __init__(self, returncode=0):
        self.returncode = returncode
        self.command = None
        self.stdin = b""

    def __call__(self, command, input=None, **_):
        self.command = command
        self.stdin = input or b""
        return subprocess.CompletedProcess(
            command, self.returncode, stdout=b"ok", stderr=b"boom SECRET-KEY"
        )


@pytest.fixture
def run(monkeypatch):
    fake = FakeRun()
    monkeypatch.setattr(http_client.subprocess, "run", fake)
    monkeypatch.setattr(http_client.time, "sleep", lambda _seconds: None)
    return fake


def _unquote(value):
    escapes = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}
    return re.sub(r"\\(.)", lambda m: escapes[m.group(1)], value)


@given("curl이 항상 실패한다")
def given_failing(run):
    run.returncode = 22


@when(parsers.re(r'주소 "(?P<url>[^"]*)"에 헤더 "(?P<name>[^"]*)"을 "(?P<value>[^"]*)"로 요청하면'))
def when_request(run, url, name, value):
    http_client.get_text(url, headers={name: value})


@when(parsers.re(r'주소 "(?P<url>[^"]*)"에 헤더 "(?P<name>[^"]*)"를 특수문자 값으로 요청하면'))
def when_request_tricky(run, url, name):
    http_client.get_text(url, headers={name: TRICKY_VALUE})


@when(parsers.re(r'비밀 값 "(?P<secret>[^"]*)"가 든 주소로 요청하면'))
def when_failing_request(ctx, run, secret):
    try:
        http_client.get_text(f"https://example.test/?k={secret}", secrets=(secret,), retries=1)
    except http_client.HttpError as error:
        ctx["error"] = str(error)


@then(parsers.re(r'curl 명령행 인자에 "(?P<text>[^"]*)"가 없다'))
def then_not_in_command(run, text):
    assert not any(text in argument for argument in run.command)


@then(parsers.re(r'curl 설정에 주소 "(?P<url>[^"]*)"가 들어간다'))
def then_config_url(run, url):
    assert f'url = "{url}"' in run.stdin.decode().splitlines()


@then(parsers.re(r'curl 설정에 헤더 "(?P<header>[^"]*)"가 들어간다'))
def then_config_header(run, header):
    assert f'header = "{header}"' in run.stdin.decode().splitlines()


@then("curl 설정은 한 줄에 하나의 항목만 가진다")
def then_one_item_per_line(run):
    lines = run.stdin.decode().splitlines()
    assert len(lines) == 2 and all(re.match(r'(url|header) = ".*"$', line) for line in lines)


@then("curl 설정의 헤더 값을 해석하면 원래 값과 같다")
def then_roundtrip(run):
    header_line = next(l for l in run.stdin.decode().splitlines() if l.startswith("header"))
    quoted = re.match(r'header = "(.*)"$', header_line).group(1)
    assert _unquote(quoted) == f"X-Test: {TRICKY_VALUE}"


@then(parsers.re(r'오류 메시지에 "(?P<text>[^"]*)"가 없다'))
def then_error_masked(ctx, text):
    assert text not in ctx["error"]


@when(parsers.re(r'서비스키 "(?P<key>[^"]*)"로 만든 축제 API 주소로 요청하면'))
def when_failing_api_request(ctx, run, key):
    try:
        http_client.get_text(build_url(key, 1, 1000), secrets=(key,), retries=1)
    except http_client.HttpError as error:
        ctx["error"] = str(error)


@then(parsers.re(r'오류 메시지에 서비스키 "(?P<key>[^"]*)"의 원문도 인코딩한 값도 디코딩한 값도 없다'))
def then_key_forms_masked(ctx, key):
    decoded = urllib.parse.unquote(key)
    for form in (key, decoded, urllib.parse.quote(decoded, safe="")):
        assert form not in ctx["error"]
