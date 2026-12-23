const assert = require("node:assert/strict");
const { Given, When, Then } = require("@cucumber/cucumber");
const { createDayPicker } = require("../../../docs/js/day_picker.js");

/** addEventListener·setAttribute만 흉내 내는 요소. */
function fakeElement() {
  const listeners = {};
  return {
    attributes: {},
    textContent: "",
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    setAttribute(name, value) { this.attributes[name] = value; },
    fire(type) { (listeners[type] || []).forEach((fn) => fn()); },
  };
}

function fakeMedia(matches) {
  const media = fakeElement();
  media.matches = matches;
  return media;
}

function build(world, mobile) {
  const classes = new Set();
  world.body = { classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c) } };
  world.toggle = fakeElement();
  world.media = fakeMedia(mobile);
  world.picker = createDayPicker({
    toggle: world.toggle, backdrop: fakeElement(), body: world.body, media: world.media,
  });
}

Given("넓은 화면에서 날짜 선택 서랍을 만든다", function () {
  build(this, false);
});

Given("좁은 화면에서 날짜 선택 서랍을 만든다", function () {
  build(this, true);
});

When("화면이 좁아진다", function () {
  this.media.matches = true;
  this.media.fire("change");
});

When("화면이 넓어진다", function () {
  this.media.matches = false;
  this.media.fire("change");
});

When("날짜 선택 버튼을 누르면", function () {
  this.toggle.fire("click");
});

Then("날짜 선택 서랍이 열려 있다", function () {
  assert.equal(this.picker.isOpen(), true);
  assert.equal(this.toggle.attributes["aria-expanded"], "true");
});

Then("날짜 선택 서랍이 닫혀 있다", function () {
  assert.equal(this.picker.isOpen(), false);
  assert.equal(this.toggle.attributes["aria-expanded"], "false");
});
