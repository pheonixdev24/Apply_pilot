import { useCallback, useEffect, useState } from "react";

import { api } from "../services/api";
import type { Profile } from "../services/types";

export function useProfile() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setProfile(await api.getProfile());
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load the profile.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { profile, loading, error, refresh };
}
