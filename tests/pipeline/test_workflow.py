import ast
import re
from pathlib import Path

from pytest_bdd import given, parsers, scenarios, then

scenarios("workflow.feature")

WORKFLOW_DIR = Path(__file__).resolve().parents[2] / ".github" / "workflows"
WORKFLOW = WORKFLOW_DIR / "update-festivals.yml"
ENTRY_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "fetch_festivals.py"
# 설명에 적히면 워크플로를 바꿀 때 함께 어긋나는 러너 표현(소문자로 비교)
RUNNER_WORDS = ("ubuntu", "windows", "macos", "self-hosted", "home-pc", "집 pc", "클라우드 러너", "runs-on")


def _runs_on_values(text):
    """주석이 아닌 runs-on 줄의 값을 모두 돌려준다."""
    return [
        match.group(1).strip()
        for match in re.finditer(r"^\s*runs-on:\s*(.+?)\s*$", text, re.MULTILINE)
    ]


def _uses_self_hosted(text):
    """주석을 뺀 내용에 self-hosted 라벨이 있는지 본다(한 줄·여러 줄 runs-on 모두)."""
    code = "\n".join(line.split("#", 1)[0] for line in text.splitlines())
    return re.search(r"(?<![\w-])self-hosted(?![\w-])", code) is not None


def _runner_words_in(text):
    """설명에 들어 있는 러너 표현을 대소문자 구분 없이 돌려준다."""
    lowered = text.lower()
    return [word for word in RUNNER_WORDS if word in lowered]


def _labels(value):
    """`[a, b]` 또는 `a` 형태의 runs-on 값을 라벨 목록으로 바꾼다."""
    return [label.strip().strip("\"'") for label in value.strip("[]").split(",")]


@given("축제 데이터 갱신 워크플로를 읽는다", target_fixture="workflow_text")
def workflow_text():
    return WORKFLOW.read_text(encoding="utf-8")


@given("저장소의 모든 워크플로를 읽는다", target_fixture="all_workflows")
def all_workflows():
    return {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(WORKFLOW_DIR.glob("*.y*ml"))
    }


@given("수집 진입점 스크립트의 설명을 읽는다", target_fixture="entry_docstring")
def entry_docstring():
    tree = ast.parse(ENTRY_SCRIPT.read_text(encoding="utf-8"))
    return ast.get_docstring(tree) or ""


@given(parsers.parse('수집 진입점 설명이 "{text}"이다'), target_fixture="entry_docstring")
def given_docstring(text):
    return text


@then("설명에 러너 종류가 적혀 있다")
def docstring_has_runner(entry_docstring):
    assert _runner_words_in(entry_docstring) != []


@then("설명에 러너 종류가 적혀 있지 않다")
def docstring_has_no_runner(entry_docstring):
    assert _runner_words_in(entry_docstring) == []


@then(parsers.parse('설명은 "{name}"을 가리킨다'))
def docstring_points_to_workflow(entry_docstring, name):
    assert name in entry_docstring
    assert (WORKFLOW_DIR / name).is_file()


@then("잡을 실행하는 러너 지정은 하나다")
def single_runs_on(workflow_text):
    assert len(_runs_on_values(workflow_text)) == 1


@then(parsers.parse('러너 라벨은 "{labels}"이다'))
def runner_labels(workflow_text, labels):
    expected = [label.strip() for label in labels.split(",")]
    assert _labels(_runs_on_values(workflow_text)[0]) == expected


@then(parsers.parse('스케줄 "{cron}"가 있다'))
def has_schedule(workflow_text, cron):
    assert re.search(rf'^\s*-\s*cron:\s*"{re.escape(cron)}"\s*$', workflow_text, re.MULTILINE)


@then("수동 실행(workflow_dispatch)을 받는다")
def has_dispatch(workflow_text):
    assert re.search(r"^\s*workflow_dispatch:\s*$", workflow_text, re.MULTILINE)


@then(parsers.parse('self-hosted 러너를 쓰는 워크플로는 "{name}"뿐이다'))
def only_workflow_on_self_hosted(all_workflows, name):
    users = [
        file_name
        for file_name, text in all_workflows.items()
        if _uses_self_hosted(text)
    ]
    assert users == [name]


@then("축제 데이터 갱신 워크플로는 pull_request나 push로 실행되지 않는다")
def not_triggered_by_pr_or_push(all_workflows):
    text = all_workflows[WORKFLOW.name]
    assert not re.search(r"^\s*(pull_request\w*|push):", text, re.MULTILINE)


def _failure_block(text):
    """수집 스크립트가 실패했을 때 실행하는 if 블록 본문."""
    match = re.search(
        r"^(?P<indent>\s*)if ! python3 scripts/fetch_festivals\.py; then\n(?P<body>.*?)^(?P=indent)fi$",
        text,
        re.MULTILINE | re.DOTALL,
    )
    assert match, "수집 실패 처리 블록을 찾지 못함"
    return match.group("body")


@then("수집 실패 처리에서 주소 검색 캐시만 커밋하고 push한다")
def failure_commits_cache(workflow_text):
    body = _failure_block(workflow_text)
    assert re.search(r"^\s*git add data/geocode_cache\.json\s*$", body, re.MULTILINE)
    assert "docs/festivals.json" not in body
    assert "git commit" in body
    assert "git push origin HEAD:main" in body


@then("수집 실패 처리는 실패로 끝난다")
def failure_exits_nonzero(workflow_text):
    lines = [line.strip() for line in _failure_block(workflow_text).splitlines() if line.strip()]
    assert lines[-1] == "exit 1"
