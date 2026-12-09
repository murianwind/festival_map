"""curl 기반 HTTP GET.

data.go.kr 서버는 TLS 재협상을 요구해 Python urllib/OpenSSL이 멈추는 문제가 있어
(ev_charger_map에서 확인) curl 서브프로세스로 호출한다.
서비스키가 든 주소와 인증 헤더는 프로세스 목록에 보이지 않도록 명령행 인자가 아닌
표준입력의 curl 설정(--config -)으로 넘긴다.
"""
import subprocess
import time


class HttpError(RuntimeError):
    pass


def _mask(text, secrets):
    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    return text


_ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _quote(value):
    """curl 설정 파일의 큰따옴표 문자열 값으로 만든다."""
    return '"' + "".join(_ESCAPES.get(char, char) for char in value) + '"'


def _build_config(url, headers):
    lines = [f"url = {_quote(url)}"]
    lines += [f"header = {_quote(f'{name}: {value}')}" for name, value in (headers or {}).items()]
    return "\n".join(lines) + "\n"


def get_text(url, headers=None, timeout=30, retries=3, secrets=()):
    """본문 문자열을 돌려준다. 실패 메시지에서는 secrets 값을 가린다."""
    command = ["curl", "-sS", "--fail-with-body", "--max-time", str(timeout), "-L", "--config", "-"]
    config = _build_config(url, headers).encode("utf-8")

    last_error = ""
    for attempt in range(1, retries + 1):
        result = subprocess.run(command, input=config, capture_output=True, timeout=timeout + 10)
        if result.returncode == 0:
            return result.stdout.decode("utf-8")
        last_error = (result.stderr or result.stdout).decode("utf-8", "replace")[:300]
        if attempt < retries:
            time.sleep(2 * attempt)
    raise HttpError(_mask(f"GET {url} 실패: {last_error}", secrets))
