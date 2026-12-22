// Signs the release build with the Mac's release key (ADR-0016). The key lives outside the repository; the build
// reads it from the user's gradle properties. Without them the release build keeps the template's debug key, and
// the publish command refuses that APK. If the template no longer has the places this edits, the prebuild stops
// instead of quietly shipping a debug-key build.
const { withAppBuildGradle } = require("expo/config-plugins");

const MARK = "JE_UPLOAD_STORE_FILE";
const RELEASE_CONFIG = `
        release {
            if (findProperty('JE_UPLOAD_STORE_FILE')) {
                storeFile file(findProperty('JE_UPLOAD_STORE_FILE'))
                storePassword findProperty('JE_UPLOAD_STORE_PASSWORD')
                keyAlias findProperty('JE_UPLOAD_KEY_ALIAS')
                keyPassword findProperty('JE_UPLOAD_KEY_PASSWORD')
            }
        }`;
const DEBUG_LINE = "signingConfig signingConfigs.debug";
const RELEASE_LINE = "signingConfig findProperty('JE_UPLOAD_STORE_FILE') ? signingConfigs.release : signingConfigs.debug";

function fail(what) {
  throw new Error(`withReleaseSigning: ${what} not found in android/app/build.gradle (the Expo template changed)`);
}

// [start, end) of the first `header {` block at or after `from`, braces balanced; null if none
function findBlock(text, header, from = 0, to = text.length) {
  const re = new RegExp(`\\b${header}\\s*\\{`, "g");
  re.lastIndex = from;
  const m = re.exec(text);
  if (!m || m.index >= to) return null;
  let depth = 0;
  for (let i = m.index + m[0].length - 1; i < to; i++) {
    if (text[i] === "{") depth++;
    if (text[i] === "}" && --depth === 0) return { start: m.index, open: m.index + m[0].length, end: i + 1 };
  }
  return null;
}

function addReleaseSigning(gradle) {
  if (gradle.includes(MARK)) return gradle;
  const signing = findBlock(gradle, "signingConfigs");
  if (!signing) fail("signingConfigs");
  const types = findBlock(gradle, "buildTypes");
  if (!types) fail("buildTypes");
  const release = findBlock(gradle, "release", types.open, types.end);
  if (!release) fail("buildTypes release");
  const body = gradle.slice(release.start, release.end);
  if (!body.includes(DEBUG_LINE)) fail("the release signingConfig line");
  const edits = [
    { at: release.start, end: release.end, text: body.replace(DEBUG_LINE, RELEASE_LINE) },
    { at: signing.open, end: signing.open, text: RELEASE_CONFIG },
  ].sort((a, b) => b.at - a.at); // the later place first, so the earlier offset stays right
  return edits.reduce((out, e) => out.slice(0, e.at) + e.text + out.slice(e.end), gradle);
}

const withReleaseSigning = (config) =>
  withAppBuildGradle(config, (c) => {
    if (c.modResults.language !== "groovy") fail("a groovy build.gradle");
    c.modResults.contents = addReleaseSigning(c.modResults.contents);
    return c;
  });

module.exports = withReleaseSigning;
module.exports.addReleaseSigning = addReleaseSigning;
