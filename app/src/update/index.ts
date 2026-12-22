// The one updater of the app (spec app-auto-update). `App.tsx` starts the checks, `UpdateBand` shows its phase.
import { useSyncExternalStore } from "react";

import { deviceDeps } from "./device";
import type { Phase } from "./logic";
import { createUpdater } from "./updater";

export const updater = createUpdater(deviceDeps());

export function useUpdatePhase(): Phase {
  return useSyncExternalStore(updater.subscribe, updater.phase);
}
