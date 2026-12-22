// app.json stays the source of the app's settings; this adds what is worked out at build time (spec app-auto-update).
const { versionCodeAt } = require("./versionCode");

module.exports = ({ config }) => ({
  ...config,
  android: { ...config.android, versionCode: versionCodeAt(new Date()) },
  plugins: [...(config.plugins ?? []), "./plugins/withReleaseSigning"],
});
