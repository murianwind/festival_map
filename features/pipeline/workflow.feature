Feature: 수집 워크플로 실행 환경
  data.go.kr이 해외 클라우드 IP(GitHub 클라우드 러너)의 접속을 받지 않아,
  수집은 국내 IP인 집 PC의 self-hosted 러너에서 실행한다.

  Scenario: 수집 잡은 집 PC의 self-hosted 러너에서 실행된다
    Given 축제 데이터 갱신 워크플로를 읽는다
    Then 잡을 실행하는 러너 지정은 하나다
    And 러너 라벨은 "self-hosted, home-pc"이다

  Scenario: 매일 새벽 스케줄과 수동 실행은 그대로 유지된다
    Given 축제 데이터 갱신 워크플로를 읽는다
    Then 스케줄 "0 20 * * *"가 있다
    And 수동 실행(workflow_dispatch)을 받는다
