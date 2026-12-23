Feature: curl 기반 HTTP 요청
  요청 주소와 인증 헤더는 프로세스 목록에 보이는 명령행 인자로 넘기지 않는다.

  Scenario: 주소와 헤더는 명령행에 나타나지 않는다
    When 주소 "https://example.test/api?serviceKey=SECRET-KEY"에 헤더 "Authorization"을 "KakaoAK KAKAO-SECRET"로 요청하면
    Then curl 명령행 인자에 "SECRET-KEY"가 없다
    And curl 명령행 인자에 "KAKAO-SECRET"가 없다
    And curl 설정에 주소 "https://example.test/api?serviceKey=SECRET-KEY"가 들어간다
    And curl 설정에 헤더 "Authorization: KakaoAK KAKAO-SECRET"가 들어간다

  Scenario: 설정 값의 따옴표와 역슬래시와 줄바꿈은 이스케이프한다
    When 주소 "https://example.test/a"에 헤더 "X-Test"를 특수문자 값으로 요청하면
    Then curl 설정은 한 줄에 하나의 항목만 가진다
    And curl 설정의 헤더 값을 해석하면 원래 값과 같다

  Scenario: 실패 메시지에서는 비밀 값을 가린다
    Given curl이 항상 실패한다
    When 비밀 값 "SECRET-KEY"가 든 주소로 요청하면
    Then 오류 메시지에 "SECRET-KEY"가 없다

  Scenario Outline: 서비스키를 다시 인코딩해 넣은 주소도 실패 메시지에서 가린다
    Secret에 디코딩된 키를 넣으면 주소에는 인코딩한 키가 들어간다.
    Given curl이 항상 실패한다
    When 서비스키 "<키>"로 만든 축제 API 주소로 요청하면
    Then 오류 메시지에 서비스키 "<키>"의 원문도 인코딩한 값도 디코딩한 값도 없다

    Examples:
      | 키               |
      | ab+c/d==         |
      | ab%2Bc%2Fd%3D%3D |
