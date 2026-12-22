// The build number is the build time (spec app-auto-update 「정한 것」 6): minutes since 2026-01-01 00:00 UTC.
const { versionCodeAt } = require("./versionCode");

test("counts minutes since 2026-01-01 UTC, rounded down", () => {
  expect(versionCodeAt(new Date("2026-12-22T05:05:30Z"))).toBe(511505);
  expect(versionCodeAt(new Date("2026-01-01T00:01:00Z"))).toBe(1);
  expect(versionCodeAt(new Date("2026-01-01T00:01:59Z"))).toBe(1);
});

test("a later build always gets a bigger number", () => {
  const a = versionCodeAt(new Date("2026-12-22T05:05:00Z"));
  const b = versionCodeAt(new Date("2026-12-22T05:06:00Z"));
  expect(b).toBeGreaterThan(a);
});

test("stays under Android's limit for a long time", () => {
  expect(versionCodeAt(new Date("2100-01-01T00:00:00Z"))).toBeLessThan(2_100_000_000);
});
