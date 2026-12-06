// node --experimental-strip-types test/opening-hook-contract.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const root = join(import.meta.dirname, "..");
const read = (path) => readFileSync(join(root, path), "utf8");

const hookModule = await import(pathToFileURL(join(root, "src", "openingHook.ts")).href);
const {
  OPENING_HOOK_HOLD_FRAMES,
  OPENING_HOOK_FADE_FRAMES,
  OPENING_HOOK_TOTAL_FRAMES,
  resolveOpeningHookDisplay,
  openingHookOpacity,
} = hookModule;

assert.equal(OPENING_HOOK_HOLD_FRAMES, 45);
assert.equal(OPENING_HOOK_FADE_FRAMES, 15);
assert.equal(OPENING_HOOK_TOTAL_FRAMES, 60);
assert.equal(OPENING_HOOK_TOTAL_FRAMES / 30, 2);

for (let frame = 0; frame < OPENING_HOOK_HOLD_FRAMES; frame += 1) {
  assert.equal(openingHookOpacity(frame), 1, `frame ${frame} stays fully visible`);
}
assert.ok(openingHookOpacity(52) > 0 && openingHookOpacity(52) < 1);
let previous = openingHookOpacity(OPENING_HOOK_HOLD_FRAMES);
for (let frame = OPENING_HOOK_HOLD_FRAMES + 1; frame < OPENING_HOOK_TOTAL_FRAMES; frame += 1) {
  const opacity = openingHookOpacity(frame);
  assert.ok(opacity < previous && opacity > 0, `frame ${frame} fades out`);
  previous = opacity;
}
assert.equal(openingHookOpacity(OPENING_HOOK_TOTAL_FRAMES), 0);
assert.equal(openingHookOpacity(120), 0);
assert.equal(openingHookOpacity(Number.NaN), 0);
assert.equal(openingHookOpacity(-1), 0);

const badgeHook = {
  region_label: " 수원 영통 ",
  price_label: " 9.48억 ",
  badge: " 신고가 ",
  change_label: "",
  line: "9.48억 신고가",
};
assert.deepEqual(resolveOpeningHookDisplay(badgeHook), {
  regionLabel: "수원 영통",
  priceLabel: "9.48억",
  badge: "신고가",
  changeLabel: "",
});

assert.deepEqual(
  resolveOpeningHookDisplay({
    region_label: "수원 영통",
    price_label: "9.48억",
    badge: "",
    change_label: " 직전 대비 +8,000만 ",
    line: "9.48억 직전 대비 +8,000만",
  }),
  {
    regionLabel: "수원 영통",
    priceLabel: "9.48억",
    badge: "",
    changeLabel: "직전 대비 +8,000만",
  }
);

assert.deepEqual(
  resolveOpeningHookDisplay({
    region_label: "수원 영통",
    price_label: "9.48억",
    badge: "신고가",
    change_label: "직전 대비 +8,000만",
    line: "ignored when price_label is set",
  }),
  {
    regionLabel: "수원 영통",
    priceLabel: "9.48억",
    badge: "신고가",
    changeLabel: "직전 대비 +8,000만",
  }
);

assert.deepEqual(resolveOpeningHookDisplay({ line: "9.48억 신고가" }), {
  regionLabel: "",
  priceLabel: "9.48억 신고가",
  badge: "",
  changeLabel: "",
});

for (const missing of [null, undefined, {}, [], "9.48억", 9.48, { price_label: "  ", badge: "" }]) {
  assert.equal(resolveOpeningHookDisplay(missing), null);
}

assert.deepEqual(resolveOpeningHookDisplay({ price_label: 948, badge: "신고가" }), {
  regionLabel: "",
  priceLabel: "",
  badge: "신고가",
  changeLabel: "",
});

const shortsSource = read("src/ShortsVideo.tsx");
const sceneSource = read("src/SceneComponent.tsx");
const rootSource = read("src/Root.tsx");
const timingSource = read("src/timing.ts");
const css = read("src/style.css");

assert.match(shortsSource, /OpeningHookOverlay/);
assert.match(shortsSource, /resolveOpeningHookDisplay\(opening_hook\)/);
assert.match(shortsSource, /openingHookOpacity\(frame\)/);
assert.match(shortsSource, /openingHookActive=\{hookDisplay !== null\}/);

const returnIndex = shortsSource.indexOf("return (");
const transitionIndex = shortsSource.indexOf("<TransitionSeries>", returnIndex);
const overlayIndex = shortsSource.indexOf("<OpeningHookOverlay", returnIndex);
assert.ok(transitionIndex > returnIndex, "overlay must stay outside TransitionSeries");
assert.ok(overlayIndex > transitionIndex, "overlay is painted after the scene sequence");
assert.doesNotMatch(shortsSource, /getTotalFrames\([^)]*opening_hook/);
assert.match(timingSource, /export const FPS = 30/);
assert.doesNotMatch(timingSource, /opening_hook/);
assert.match(rootSource, /durationInFrames: getTotalFrames\(\(props\?\.scenes/);

assert.match(
  sceneSource,
  /const isHookScene = isGrowth && scene\.scene_id === 1 && !openingHookActive;/
);
assert.match(sceneSource, /가격보다 먼저 볼 것/);
assert.match(sceneSource, /거래유형/);
assert.match(sceneSource, /OPENING_HOOK_TOTAL_FRAMES/);
assert.match(sceneSource, /concealGrowthBodyForHook/);

const overlayRule = css.match(/\.opening-hook-overlay\s*\{[^}]+\}/);
assert.ok(overlayRule, "opening hook overlay rule exists");
assert.match(overlayRule[0], /top:\s*384px/);
assert.match(overlayRule[0], /height:\s*1152px/);
assert.match(overlayRule[0], /pointer-events:\s*none/);
assert.match(overlayRule[0], /overflow:\s*hidden/);

const badgeRule = css.match(/\.opening-hook-badge\s*\{[^}]+\}/);
assert.ok(badgeRule, "opening hook badge rule exists");
assert.match(badgeRule[0], /#dc2626/);

const legacyBadge = css.match(/\.growth-hook-badge\s*\{[^}]+\}/);
assert.ok(legacyBadge, "growth placeholder badge style stays in place");
assert.match(legacyBadge[0], /#facc15/);

const priceRule = css.match(/\.opening-hook-price\s*\{[^}]+\}/);
assert.ok(priceRule, "opening hook price rule exists");
assert.match(priceRule[0], /font-size:\s*168px/);
