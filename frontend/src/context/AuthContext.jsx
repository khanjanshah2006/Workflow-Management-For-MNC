import React, { createContext, useContext, useState, useEffect } from "react";
import { QueryClientContext } from "@tanstack/react-query";
import { authApi } from "../api/authApi";
import {
  setStoredToken,
  getStoredToken,
  restoreSessionFromCookie,
  sendLogoutBeacon,
} from "../api/client";
import { setSession, clearSession, normalizeRole } from "../auth/session";
import { clearPendingMfa } from "../auth/pendingMfa";
import { submitPasswordLogin } from "../auth/loginFlow";

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(() => {
    if (typeof localStorage === "undefined") return null;
    try {
      const saved = localStorage.getItem("wms_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const [token, setToken] = useState(() => getStoredToken() || null);
  const [isLoading, setIsLoading] = useState(true);

  // Cached server data (React Query) belongs to whoever is signed in. It is
  // emptied on every sign-in and sign-out so the next user never sees it.
  // useContext (not useQueryClient) so the provider can render without a
  // QueryClientProvider, e.g. in tests.
  const queryClient = useContext(QueryClientContext);
  const clearCachedData = () => {
    try {
      queryClient?.clear();
    } catch {
      // ignore
    }
  };

  // Restore and verify active session on boot
  useEffect(() => {
    let isMounted = true;

    const initAuth = async () => {
      // The access token lives in memory only, so after a reload it is gone:
      // restore the session from the HttpOnly refresh cookie instead.
      const existingToken = getStoredToken() || (await restoreSessionFromCookie());
      if (!existingToken && typeof localStorage !== "undefined") {
        localStorage.removeItem("wms_user");
        if (isMounted) setUser(null);
      }
      if (existingToken) {
        setToken(existingToken);
        try {
          // Query GET /api/v1/auth/me to confirm token validity
          const meResponse = await authApi.getMe();
          const verifiedUser = meResponse?.user || meResponse;
          if (isMounted && verifiedUser) {
            const normalizedUser = {
              account_id: verifiedUser.account_id || "",
              email: verifiedUser.email || "",
              user_type: verifiedUser.user_type || "",
              role: verifiedUser.role || verifiedUser.user_type || "",
              is_active: Boolean(verifiedUser.is_active),
              emp_id: verifiedUser.emp_id ?? null,
              led_team_ids: Array.isArray(verifiedUser.led_team_ids) ? verifiedUser.led_team_ids : [],
              team_ids: Array.isArray(verifiedUser.team_ids) ? verifiedUser.team_ids : [],
              active_elevated_roles: Array.isArray(verifiedUser.active_elevated_roles) ? verifiedUser.active_elevated_roles : [],
              must_change_password: Boolean(verifiedUser.must_change_password),
            };
            setUser(normalizedUser);
            setSession({ access_token: existingToken, user: normalizedUser });
            localStorage.setItem("wms_user", JSON.stringify(normalizedUser));
          }
        } catch (err) {
          // If token rejected with 401, clear credentials
          if (err?.status === 401) {
            clearSession();
            setStoredToken("");
            if (typeof localStorage !== "undefined") {
              localStorage.removeItem("wms_user");
            }
            if (isMounted) {
              setUser(null);
              setToken(null);
            }
          }
        }
      }
      if (isMounted) {
        setIsLoading(false);
      }
    };

    initAuth();

    // Prevent bfcache or Back navigation after sign-out from displaying cached authenticated pages (D-12).
    const handlePageShow = (event) => {
      if (event?.persisted && !getStoredToken()) {
        clearSession();
        setStoredToken("");
        clearCachedData();
        setUser(null);
        setToken(null);
        if (typeof window !== "undefined" && window.location.pathname !== "/login") {
          window.location.replace("/login");
        }
      }
    };
    const handleStorage = (event) => {
      if (event?.key === "wms_user" && !event.newValue) {
        clearSession();
        setStoredToken("");
        clearCachedData();
        setUser(null);
        setToken(null);
      }
    };
    if (typeof window !== "undefined") {
      window.addEventListener("pageshow", handlePageShow);
      window.addEventListener("storage", handleStorage);
    }

    return () => {
      isMounted = false;
      if (typeof window !== "undefined") {
        window.removeEventListener("pageshow", handlePageShow);
        window.removeEventListener("storage", handleStorage);
      }
    };
  }, []);

  /**
   * Finishes a sign-in from a token response (password login without MFA,
   * POST /api/v1/auth/mfa/login or POST /api/v1/auth/mfa/verify with a setup token):
   * stores the access token, queries GET /api/v1/auth/me and stores the user.
   * @param {Object} data Token response with access_token and optional user
   * @returns {Promise<Object|null>} the normalized user
   */
  const completeSignIn = async (data) => {
    const accessToken = data?.access_token || data?.token;

    if (!accessToken) {
      throw new Error("Authentication failed: No access token returned.");
    }

    clearPendingMfa();
    clearCachedData();
    setToken(accessToken);
    // Install the new token in the session store before asking who signed in:
    // the API client prefers the session's token, so with an older session
    // still active GET /auth/me would otherwise answer for the previous user.
    setSession({ access_token: accessToken, user: null });

    let authenticatedUser = data.user || null;
    try {
      const meResponse = await authApi.getMe();
      authenticatedUser = meResponse?.user || meResponse || authenticatedUser;
    } catch (meError) {
      console.warn("GET /api/v1/auth/me check completed with fallback user:", meError?.message);
    }

    const normalizedUser = authenticatedUser
      ? {
          account_id: authenticatedUser.account_id || "",
          email: authenticatedUser.email || "",
          user_type: authenticatedUser.user_type || "",
          role: authenticatedUser.role || authenticatedUser.user_type || "",
          is_active: Boolean(authenticatedUser.is_active),
          emp_id: authenticatedUser.emp_id ?? null,
          led_team_ids: Array.isArray(authenticatedUser.led_team_ids) ? authenticatedUser.led_team_ids : [],
          team_ids: Array.isArray(authenticatedUser.team_ids) ? authenticatedUser.team_ids : [],
          active_elevated_roles: Array.isArray(authenticatedUser.active_elevated_roles) ? authenticatedUser.active_elevated_roles : [],
          must_change_password: Boolean(authenticatedUser.must_change_password),
        }
      : null;

    setUser(normalizedUser);
    setSession({
      access_token: accessToken,
      refresh_token: data.refresh_token,
      token_type: data.token_type,
      expires_in: data.expires_in,
      user: normalizedUser,
    });

    if (normalizedUser && typeof localStorage !== "undefined") {
      localStorage.setItem("wms_user", JSON.stringify(normalizedUser));
    }

    return normalizedUser;
  };

  /**
   * Submits login credentials to POST /api/v1/auth/login.
   * - Tokens returned: completes the sign-in and resolves { type: "authenticated", user }.
   * - mfa_required / mfa_setup_required: keeps the mfa_token in memory only (never in
   *   storage) and resolves { type, route } so the caller can open the MFA screen.
   * Rejects with the ApiError for 401 / 423 / 429 and other failures.
   */
  const login = async (credentials) => {
    setIsLoading(true);
    try {
      const { outcome, data } = await submitPasswordLogin(credentials);

      if (outcome.type !== "authenticated") {
        return { type: outcome.type, route: outcome.route };
      }

      const authenticatedUser = await completeSignIn(data);
      return { type: "authenticated", user: authenticatedUser };
    } finally {
      setIsLoading(false);
    }
  };

  /**
   * Re-reads GET /api/v1/auth/me, e.g. after the user changed their password.
   */
  const refreshUser = async () => {
    const meResponse = await authApi.getMe();
    const fresh = meResponse?.user || meResponse;
    if (!fresh) return null;
    setUser((prev) => {
      const next = {
        ...(prev || {}),
        ...fresh,
        role: fresh.role || fresh.user_type || prev?.role || "",
        must_change_password: Boolean(fresh.must_change_password),
      };
      if (typeof localStorage !== "undefined") {
        localStorage.setItem("wms_user", JSON.stringify(next));
      }
      return next;
    });
    return fresh;
  };

  /**
   * Clears credentials and calls POST /api/v1/auth/logout.
   */
  const logout = async () => {
    // Sign out locally at once; the server call that clears the refresh cookie
    // runs in the background so a slow (or sleeping) API never blocks sign-out.
    clearPendingMfa();
    setUser(null);
    setToken(null);
    clearSession();
    setStoredToken("");
    clearCachedData();
    if (typeof localStorage !== "undefined") {
      localStorage.removeItem("wms_user");
    }
    sendLogoutBeacon();
  };

  /**
   * Validates if the user possesses one of the allowed roles.
   */
  const hasRole = (allowedRoles = []) => {
    if (!user) return false;
    const currentNorm = normalizeRole(user.user_type || user.role || "");
    return allowedRoles.some((roleItem) => {
      const targetNorm = normalizeRole(roleItem);
      return targetNorm === currentNorm;
    });
  };

  const role = user?.user_type || user?.role || null;
  const isAuthenticated = Boolean(token && user);

  return (
    <AuthContext.Provider
      value={{
        user,
        role,
        token,
        isAuthenticated,
        isLoading,
        login,
        completeSignIn,
        refreshUser,
        logout,
        hasRole,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
};

export default AuthContext;
