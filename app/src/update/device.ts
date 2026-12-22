// The phone's side of the update flow (spec app-auto-update): files in the app's cache folder, the installed build
// number, wifi or not, and Android's installer. Native modules only here, so updater.ts is tested without them.
import * as Application from "expo-application";
import { Directory, File, Paths } from "expo-file-system";
import * as IntentLauncher from "expo-intent-launcher";
import * as Network from "expo-network";

import { api } from "../api";
import { parseMemo } from "./logic";
import type { UpdateDeps } from "./updater";

const APK_TYPE = "application/vnd.android.package-archive";
const FLAG_GRANT_READ_URI_PERMISSION = 1; // Android's Intent flag: the installer may read our content:// file
// 「✕」 and a bad file's day: in the document folder like the subtitle choice (the phone may empty the cache)
const MEMO_FILE = "app-update.json";

export function deviceDeps(): UpdateDeps {
  const dir = () => new Directory(Paths.cache, "updates");
  const file = (name: string) => new File(dir(), name);
  const memo = () => new File(Paths.document, MEMO_FILE);

  return {
    // the versionCode of this build; none (not Android) means nothing counts as newer
    installed: async () => Number(Application.nativeBuildVersion) || Number.MAX_SAFE_INTEGER,
    latest: () => api.latestApp(),
    onWifi: async () => (await Network.getNetworkStateAsync()).type === Network.NetworkStateType.WIFI,
    listFiles: async () => {
      const d = dir();
      return d.exists ? d.list().map((e) => e.name) : [];
    },
    deleteFile: async (name) => {
      const f = file(name);
      if (f.exists) f.delete();
    },
    fileFacts: async (name) => {
      const f = file(name);
      if (!f.exists) return null;
      const info = f.info({ md5: true });
      return info.exists && typeof info.size === "number" && info.md5 ? { size: info.size, md5: info.md5 } : null;
    },
    download: async (vc, name) => {
      const d = dir();
      if (!d.exists) d.create({ intermediates: true, idempotent: true });
      await File.downloadFileAsync(api.apkUrl(vc), new File(d, name), { headers: api.authHeaders, idempotent: true });
    },
    rename: async (from, to) => {
      const target = file(to);
      if (target.exists) target.delete();
      file(from).rename(to);
    },
    openInstaller: async (name) => {
      await IntentLauncher.startActivityAsync("android.intent.action.VIEW", {
        data: file(name).contentUri,
        type: APK_TYPE,
        flags: FLAG_GRANT_READ_URI_PERMISSION,
      });
    },
    loadMemo: async () => {
      const f = memo();
      return parseMemo(f.exists ? await f.text() : null);
    },
    saveMemo: async (m) => {
      memo().write(JSON.stringify(m));
    },
    now: () => Date.now(),
  };
}
