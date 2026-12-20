import re
from pathlib import Path

from pytest_bdd import given, parsers, scenarios, then

scenarios("workflow.feature")

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "update-festivals.yml"


def _runs_on_values(text):
    """주석이 아닌 runs-on 줄의 값을 모두 돌려준다."""
    return [
        match.group(1).strip()
        for match in re.finditer(r"^\s*runs-on:\s*(.+?)\s*$", text, re.MULTILINE)
    ]


def _labels(value):
    """`[a, b]` 또는 `a` 형태의 runs-on 값을 라벨 목록으로 바꾼다."""
    return [label.strip().strip("\"'") for label in value.strip("[]").split(",")]


@given("축제 데이터 갱신 워크플로를 읽는다", target_fixture="workflow_text")
def workflow_text():
    return WORKFLOW.read_text(encoding="utf-8")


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
