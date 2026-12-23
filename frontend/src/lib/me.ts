import { createContext, useContext } from "react";

import type { Me, Role } from "./types";

export const ROLE: Record<Role, { name: string; can: string }> = {
  viewer: { name: "Viewer", can: "sees everything, changes nothing" },
  engineer: { name: "Engineer", can: "also shares generation plans" },
  admin: { name: "Administrator", can: "also changes settings and accounts" },
};

/** Who is signed in. `setMe` also takes the renewed sign-in after a shift. */
export const MeContext = createContext<{ me: Me; setMe: (me: Me | null) => void }>({
  me: { username: "", name: "", role: "viewer", allowed: "viewer" },
  setMe: () => undefined,
});
export const useMe = () => useContext(MeContext);
