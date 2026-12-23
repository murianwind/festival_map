/**
 * Esc 키 처리. 한 번에 가장 위에 열린 것 하나만 닫는다: 날짜 선택 서랍 → 기타 축제 목록 → 상세 카드.
 * 브라우저(window.FestivalEscape)와 Node(require) 양쪽에서 쓴다.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.FestivalEscape = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  /**
   * @param {{dayPicker:{isOpen:()=>boolean, close:()=>void}, sidebar:{isOpen:()=>boolean, close:()=>void},
   *          detail:{hide:()=>void}, mapView:({clearActive:()=>void}|null)}} s
   */
  function closeTopmost({ dayPicker, sidebar, detail, mapView }) {
    if (dayPicker.isOpen()) dayPicker.close();
    else if (sidebar.isOpen()) sidebar.close();
    else {
      // 상세 카드의 닫기 버튼과 같게 핀 강조도 지운다
      detail.hide();
      if (mapView) mapView.clearActive();
    }
  }

  return { closeTopmost };
});
