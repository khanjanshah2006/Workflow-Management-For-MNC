import React, { useState, useEffect } from "react";
import { canRoleOpenPath, safeReturnPath } from "../../components/layout/navConfig";
import PasswordInput from "../../components/common/PasswordInput";
import { useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { DEMO_USERS } from "../../auth/demoUsers";
import { getHomeRouteForRole } from "../../auth/session";
import {
  classifyLoginError,
  formatThrottleMessage,
  LOCKED_SUBMIT_COOLDOWN_SECONDS,
  SIGN_IN_TIMED_OUT_MESSAGE,
} from "../../auth/loginFlow";
import AuthFrame from "./AuthFrame";
import { localizeUtcInText } from "../../utils/dateTime";
import Icon from "../../components/ui/Icon";
import "./LoginPage.css";

export const LoginPage = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();

  const searchParams = new URLSearchParams(location.search);
  const isExpired = searchParams.get("expired") === "1";
  // Set by the MFA screens when they send the user back here
  const isMfaTimedOut = location.state?.notice === "timeout";
  const incomingLockMessage = location.state?.lockMessage || null;

  const [email, setEmail] = useState(() => location.state?.email || "");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState(null);
  const [lockMessage, setLockMessage] = useState(incomingLockMessage);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Submit cool-downs (epoch ms): 30 s after a 423, Retry-After seconds after a 429
  const [now, setNow] = useState(() => Date.now());
  const [lockCooldownUntil, setLockCooldownUntil] = useState(() =>
    incomingLockMessage ? Date.now() + LOCKED_SUBMIT_COOLDOWN_SECONDS * 1000 : 0
  );
  const [throttledUntil, setThrottledUntil] = useState(0);

  const lockSecondsLeft = Math.max(0, Math.ceil((lockCooldownUntil - now) / 1000));
  const throttleSecondsLeft = Math.max(0, Math.ceil((throttledUntil - now) / 1000));
  const isCoolingDown = lockSecondsLeft > 0 || throttleSecondsLeft > 0;

  useEffect(() => {
    document.title = "Sign in · WorkSphere";
  }, []);

  useEffect(() => {
    if (!isCoolingDown) return undefined;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [isCoolingDown]);

  // Validate form fields
  const validateForm = () => {
    const errors = {};

    if (!email.trim()) {
      errors.email = "Email address is required.";
    } else {
      const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailPattern.test(email.trim())) {
        errors.email = "Please provide a valid corporate email address.";
      }
    }

    if (!password) {
      errors.password = "Password is required.";
    } else if (password.length < 6) {
      errors.password = "Password must be at least 6 characters.";
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isCoolingDown) return;
    setServerError(null);

    if (!validateForm()) {
      return;
    }

    setIsSubmitting(true);
    try {
      // Submitting credentials calls POST /api/v1/auth/login and queries GET /api/v1/auth/me
      const result = await login({
        email: email.trim(),
        password,
      });

      // The page asked for: router state, or ?next= in the URL (G-53).
      const fromState = location.state?.from;
      const requestedFrom = safeReturnPath(
        fromState?.pathname
          ? `${fromState.pathname}${fromState.search || ""}`
          : searchParams.get("next")
      );

      if (result.type !== "authenticated") {
        // MFA challenge or forced enrolment: the mfa_token is held in memory by AuthContext
        navigate(result.route, {
          replace: true,
          state: requestedFrom ? { from: { pathname: requestedFrom } } : undefined,
        });
        return;
      }

      setLockMessage(null);
      // Only return to the requested page if this person may open it; a page
      // left over from someone else's session would just show "403" (G-57).
      const targetPath =
        requestedFrom && canRoleOpenPath(requestedFrom.split("?")[0], result.user)
          ? requestedFrom
          : getHomeRouteForRole(result.user);

      navigate(targetPath, { replace: true });
    } catch (err) {
      const failure = classifyLoginError(err);
      const at = Date.now();
      setNow(at);
      if (failure.type === "locked") {
        setLockMessage(failure.message);
        setLockCooldownUntil(at + failure.cooldownSeconds * 1000);
      } else if (failure.type === "throttled") {
        setLockMessage(null);
        setThrottledUntil(at + failure.retryAfterSeconds * 1000);
      } else {
        setLockMessage(null);
        setServerError(failure.message);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleQuickDemoFill = (demoEmail) => {
    const demo = DEMO_USERS[demoEmail];
    if (demo) {
      setEmail(demo.email);
      setPassword("");
      setFieldErrors({});
      setServerError(null);
    }
  };

  const noticeMessage = isMfaTimedOut
    ? SIGN_IN_TIMED_OUT_MESSAGE
    : isExpired
    ? "Your session expired. Please sign in again."
    : null;

  let submitLabel = "Sign in";
  if (isSubmitting) submitLabel = "Signing in…";
  else if (throttleSecondsLeft > 0) submitLabel = `Try again in ${throttleSecondsLeft}s`;
  else if (lockSecondsLeft > 0) submitLabel = `Sign In (${lockSecondsLeft}s)`;

  return (
    <AuthFrame>
      <div className="login-card">
        <div className="login-header">
          <h1>Sign in</h1>
          <p>Use your work email. Your admin created your account.</p>
        </div>

        {noticeMessage && !serverError && !lockMessage && throttleSecondsLeft === 0 && (
          <div className="login-error-banner" role="alert">
            <Icon name="risk" size={16} />
            <span>{noticeMessage}</span>
          </div>
        )}

        {lockMessage && (
          <div className="login-error-banner login-lock-banner" role="alert" data-testid="login-lock-banner">
            <Icon name="lock" size={16} />
            <span>{localizeUtcInText(lockMessage)}</span>
          </div>
        )}

        {throttleSecondsLeft > 0 && (
          <div className="login-error-banner" role="alert" aria-live="polite" data-testid="login-throttle-banner">
            <Icon name="audit" size={16} />
            <span>{formatThrottleMessage(throttleSecondsLeft)}</span>
          </div>
        )}

        {serverError && (
          <div className="login-error-banner" role="alert">
            <Icon name="risk" size={16} />
            <span>{serverError}</span>
          </div>
        )}

        <form className="login-form" onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label className="form-label" htmlFor="email">
              Work email
            </label>
            <input
              id="email"
              type="email"
              className={`form-input ${fieldErrors.email ? "form-input-error" : ""}`}
              placeholder="e.g. employee@worksphere.com"
              value={email}
              autoComplete="email"
              onChange={(e) => {
                setEmail(e.target.value);
                if (fieldErrors.email) {
                  setFieldErrors((prev) => ({ ...prev, email: undefined }));
                }
              }}
            />
            {fieldErrors.email && (
              <span className="field-error">{fieldErrors.email}</span>
            )}
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="password">
              Password
            </label>
            <PasswordInput
              id="password"
              className={`form-input ${fieldErrors.password ? "form-input-error" : ""}`}
              placeholder="••••••••••••"
              value={password}
              autoComplete="current-password"
              onChange={(e) => {
                setPassword(e.target.value);
                if (fieldErrors.password) {
                  setFieldErrors((prev) => ({ ...prev, password: undefined }));
                }
              }}
            />
            {fieldErrors.password && (
              <span className="field-error">{fieldErrors.password}</span>
            )}
            <details className="login-forgot">
              <summary>Forgot password?</summary>
              <p>
                Ask your administrator or HR to reset it from User Admin. You&apos;ll choose a new
                password the next time you sign in.
              </p>
            </details>
          </div>

          <button
            type="submit"
            className="login-submit-btn"
            disabled={isSubmitting || isCoolingDown}
          >
            {submitLabel}
          </button>
        </form>

        {import.meta.env.DEV && (
          <div className="demo-credentials-section">
            <div className="demo-title">Quick Demo Switcher (Testing / RBAC)</div>
            <div className="demo-buttons-grid">
              {Object.entries(DEMO_USERS).map(([demoEmail, user]) => (
                <button
                  key={demoEmail}
                  type="button"
                  className="demo-btn"
                  onClick={() => handleQuickDemoFill(demoEmail)}
                >
                  <span className="demo-btn-role">{user.role}</span>
                  <span className="demo-btn-email">{user.email}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </AuthFrame>
  );
};

export default LoginPage;
