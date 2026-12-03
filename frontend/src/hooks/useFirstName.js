import { useQuery } from "@tanstack/react-query";
import { getMyProfile } from "../api/profileApi.js";

/**
 * The signed-in person's first name for greetings. The session user may not carry
 * a name, so fall back to the cached profile (same query HR and PM homes use)
 * (R2-57, G-55).
 * @param {Object|null} user
 */
export function useFirstName(user) {
  const known = (user?.full_name || "").trim();
  const profile = useQuery({
    queryKey: ["profile", "me"],
    queryFn: getMyProfile,
    enabled: !known && Boolean(user),
    retry: false,
    staleTime: 5 * 60 * 1000,
  });
  const full = known || profile.data?.full_name || "";
  return full.split(" ")[0] || "";
}
