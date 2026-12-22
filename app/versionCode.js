// The Android build number is the build time: minutes since 2026-01-01 00:00 UTC (spec app-auto-update 「정한 것」 6).
// Nobody bumps it by hand, cards building at different times never collide, and a later build is always bigger.
const EPOCH = Date.UTC(2026, 0, 1);

function versionCodeAt(date) {
  return Math.floor((date.getTime() - EPOCH) / 60000);
}

module.exports = { versionCodeAt };
