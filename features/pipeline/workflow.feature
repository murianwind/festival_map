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

  Scenario: 집 러너는 외부 PR이 부를 수 없는 수집 워크플로만 쓴다
    Given 저장소의 모든 워크플로를 읽는다
    Then self-hosted 러너를 쓰는 워크플로는 "update-festivals.yml"뿐이다
    And 축제 데이터 갱신 워크플로는 pull_request나 push로 실행되지 않는다

  Scenario: 수집 진입점 설명은 실행 환경을 워크플로 파일에 맡긴다
    러너를 바꿀 때마다 설명이 어긋나지 않도록(#2, #8 재발),
    설명에는 러너 종류를 적지 않고 워크플로 파일을 가리킨다.
    Given 수집 진입점 스크립트의 설명을 읽는다
    Then 설명에 러너 종류가 적혀 있지 않다
    And 설명은 "update-festivals.yml"을 가리킨다

  Scenario Outline: 러너를 적은 설명은 대소문자와 표기가 달라도 걸러낸다
    Given 수집 진입점 설명이 "<설명>"이다
    Then 설명에 러너 종류가 적혀 있다

    Examples:
      | 설명                              |
      | Ubuntu 러너에서 매일 실행한다      |
      | ubuntu latest에서 실행한다         |
      | 집 PC에서 매일 실행한다            |
      | Self-Hosted 러너에서 실행한다      |
      | Windows 러너에서 실행한다          |
      | macOS 러너에서 실행한다            |

  Scenario: 수집이 실패하거나 결과를 버려도 주소 검색 캐시는 저장한다
    이미 받은 주소 검색 결과를 다음 실행의 reset으로 잃지 않는다(#18).
    Given 축제 데이터 갱신 워크플로를 읽는다
    Then 수집 실패 처리에서 주소 검색 캐시만 커밋하고 push한다
    And 수집 실패 처리는 실패로 끝난다
