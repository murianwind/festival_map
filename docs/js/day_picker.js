/**
 * 좁은 화면에서 달력·휴가 기간을 담는 왼쪽 서랍. 날짜를 고르면 자동으로 닫힌다.
 * 처음 연 화면 너비와 관계없이 만들어 두고, 화면이 넓어지면 열린 서랍을 닫는다.
 * 브라우저(window.FestivalDayPicker)와 Node(require) 양쪽에서 쓴다.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.FestivalDayPicker = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";
  const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];
  const OPEN_CLASS = "day-picker-open";

  function buttonLabel(day, holidayName) {
    if (!day) return "날짜 선택";
    const d = new Date(day + "T00:00:00Z");
    const holiday = holidayName ? ` ${holidayName}` : "";
    return `${d.getUTCMonth() + 1}월 ${d.getUTCDate()}일 ${WEEKDAYS[d.getUTCDay()]}${holiday}`;
  }

  /**
   * @param {{toggle:HTMLElement, backdrop:HTMLElement, body:HTMLElement, media:MediaQueryList}} s
   *   toggle: '#dayPickerToggle' 버튼, backdrop: '#dayPicker' 반투명 배경, media: 좁은 화면 조건
   */
  function createDayPicker({ toggle, backdrop, body, media }) {
    function open() {
      body.classList.add(OPEN_CLASS);
      backdrop.setAttribute("aria-hidden", "false");
      toggle.setAttribute("aria-expanded", "true");
    }

    function close() {
      body.classList.remove(OPEN_CLASS);
      backdrop.setAttribute("aria-hidden", "true");
      toggle.setAttribute("aria-expanded", "false");
    }

    function isOpen() {
      return body.classList.contains(OPEN_CLASS);
    }

    toggle.addEventListener("click", () => (isOpen() ? close() : open()));
    backdrop.addEventListener("click", close);
    media.addEventListener("change", () => { if (!media.matches) close(); });

    return {
      open, close, isOpen,
      setButtonLabel: (day, holidayName) => {
        toggle.textContent = buttonLabel(day, holidayName); // textContent라 별도 escape 불필요
      },
    };
  }

  return { createDayPicker };
});
