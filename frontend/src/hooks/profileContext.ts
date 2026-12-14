import { createContext, useContext } from "react";

import type { Profile } from "../services/types";

export interface ProfileState {
  profile: Profile | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
}

export const ProfileContext = createContext<ProfileState>({
  profile: null,
  loading: true,
  error: null,
  refresh: async () => undefined,
});

export function useProfileContext(): ProfileState {
  return useContext(ProfileContext);
}
