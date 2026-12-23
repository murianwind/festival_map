Feature: Esc 키로 닫기
  Esc 한 번에 가장 위에 열린 것 하나만 닫는다.

  Scenario: 상세 카드를 Esc로 닫으면 핀 강조도 지운다
    상세 카드의 닫기 버튼과 같게 동작한다(#17).
    Given 상세 카드가 열려 있고 핀이 강조돼 있다
    When Esc를 누르면
    Then 상세 카드가 닫힌다
    And 핀 강조가 지워진다

  Scenario: 지도가 없어도 상세 카드는 Esc로 닫힌다
    Given 지도 없이 상세 카드가 열려 있다
    When Esc를 누르면
    Then 상세 카드가 닫힌다

  Scenario: 날짜 선택 서랍이 열려 있으면 서랍만 닫는다
    Given 날짜 선택 서랍과 상세 카드가 열려 있고 핀이 강조돼 있다
    When Esc를 누르면
    Then 날짜 선택 서랍이 닫힌다
    And 상세 카드는 열려 있다
    And 핀 강조는 그대로다

  Scenario: 기타 축제 목록이 열려 있으면 목록만 닫는다
    Given 기타 축제 목록과 상세 카드가 열려 있고 핀이 강조돼 있다
    When Esc를 누르면
    Then 기타 축제 목록이 닫힌다
    And 상세 카드는 열려 있다
