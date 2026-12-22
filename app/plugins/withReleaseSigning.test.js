// The release build is signed with the Mac's release key when its gradle properties are set (ADR-0016).
// TEMPLATE is the signing part of the build.gradle `expo prebuild` writes today (SDK 58).
const { addReleaseSigning } = require("./withReleaseSigning");

const TEMPLATE = `
        versionCode 1
        versionName "1.0.0"

        buildConfigField "String", "REACT_NATIVE_RELEASE_LEVEL", "\\"\${findProperty('reactNativeReleaseLevel') ?: 'stable'}\\""
    }
    signingConfigs {
        debug {
            storeFile file('debug.keystore')
            storePassword 'android'
            keyAlias 'androiddebugkey'
            keyPassword 'android'
        }
    }
    buildTypes {
        debug {
            signingConfig signingConfigs.debug
        }
        release {
            // Caution! In production, you need to generate your own keystore file.
            // see https://reactnative.dev/docs/signed-apk-android.
            signingConfig signingConfigs.debug
            def enableShrinkResources = findProperty('android.enableShrinkResourcesInReleaseBuilds') ?: 'false'
            shrinkResources enableShrinkResources.toBoolean()
            minifyEnabled enableMinifyInReleaseBuilds
            proguardFiles getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro"
            def enablePngCrunchInRelease = findProperty('android.enablePngCrunchInReleaseBuilds') ?: 'true'
            crunchPngs enablePngCrunchInRelease.toBoolean()
        }
    }
`;

function block(text, header) {
  // the body of the first `header {` block, braces balanced
  const start = text.indexOf(header + " {");
  let depth = 0;
  for (let i = text.indexOf("{", start); i < text.length; i++) {
    if (text[i] === "{") depth++;
    if (text[i] === "}" && --depth === 0) return text.slice(start, i + 1);
  }
  throw new Error("no block " + header);
}

test("defines a release signing config read from the gradle properties", () => {
  const out = addReleaseSigning(TEMPLATE);
  const signing = block(out, "signingConfigs");
  const release = block(signing, "release");
  expect(release).toContain("if (findProperty('JE_UPLOAD_STORE_FILE'))");
  expect(release).toContain("storeFile file(findProperty('JE_UPLOAD_STORE_FILE'))");
  expect(release).toContain("storePassword findProperty('JE_UPLOAD_STORE_PASSWORD')");
  expect(release).toContain("keyAlias findProperty('JE_UPLOAD_KEY_ALIAS')");
  expect(release).toContain("keyPassword findProperty('JE_UPLOAD_KEY_PASSWORD')");
  expect(block(signing, "debug")).toContain("storeFile file('debug.keystore')");
});

test("the release build type uses the release key only when it is set", () => {
  const types = block(addReleaseSigning(TEMPLATE), "buildTypes");
  expect(block(types, "release")).toContain(
    "signingConfig findProperty('JE_UPLOAD_STORE_FILE') ? signingConfigs.release : signingConfigs.debug",
  );
  expect(block(types, "release")).not.toMatch(/signingConfig signingConfigs\.debug\n/);
  expect(block(types, "debug")).toContain("signingConfig signingConfigs.debug");
});

test("running it twice changes nothing more", () => {
  const once = addReleaseSigning(TEMPLATE);
  expect(addReleaseSigning(once)).toBe(once);
});

test("stops the prebuild when the template has no place for it", () => {
  expect(() => addReleaseSigning("android {\n}\n")).toThrow(/withReleaseSigning/);
  const noReleaseType = TEMPLATE.replace(/        release \{[\s\S]*?crunchPngs[^\n]*\n        \}\n/, "");
  expect(() => addReleaseSigning(noReleaseType)).toThrow(/withReleaseSigning/);
});
