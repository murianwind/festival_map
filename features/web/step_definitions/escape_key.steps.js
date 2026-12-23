const assert = require("node:assert/strict");
const { Given, When, Then } = require("@cucumber/cucumber");
const { closeTopmost } = require("../../../docs/js/escape_key.js");

function panel(open) {
  return { open, isOpen() { return this.open; }, close() { this.open = false; } };
}

function screen(world, { dayPicker = false, sidebar = false, map = true } = {}) {
  world.dayPicker = panel(dayPicker);
  world.sidebar = panel(sidebar);
  world.detail = { open: true, hide() { this.open = false; } };
  world.mapView = map ? { active: true, clearActive() { this.active = false; } } : null;
}

Given("상세 카드가 열려 있고 핀이 강조돼 있다", function () {
  screen(this);
});

Given("지도 없이 상세 카드가 열려 있다", function () {
  screen(this, { map: false });
});

Given("날짜 선택 서랍과 상세 카드가 열려 있고 핀이 강조돼 있다", function () {
  screen(this, { dayPicker: true });
});

Given("기타 축제 목록과 상세 카드가 열려 있고 핀이 강조돼 있다", function () {
  screen(this, { sidebar: true });
});

When("Esc를 누르면", function () {
  closeTopmost({ dayPicker: this.dayPicker, sidebar: this.sidebar, detail: this.detail, mapView: this.mapView });
});

Then("상세 카드가 닫힌다", function () {
  assert.equal(this.detail.open, false);
});

Then("상세 카드는 열려 있다", function () {
  assert.equal(this.detail.open, true);
});

Then("핀 강조가 지워진다", function () {
  assert.equal(this.mapView.active, false);
});

Then("핀 강조는 그대로다", function () {
  assert.equal(this.mapView.active, true);
});

Then("날짜 선택 서랍이 닫힌다", function () {
  assert.equal(this.dayPicker.open, false);
});

Then("기타 축제 목록이 닫힌다", function () {
  assert.equal(this.sidebar.open, false);
});
