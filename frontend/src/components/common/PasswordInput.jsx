import React, { useState } from "react";

/**
 * Password field with a Show/Hide toggle, so people can check what they typed.
 * Accepts the usual input props (id, value, onChange, autoComplete, className…).
 */
export default function PasswordInput({ className = "form-input", ...inputProps }) {
  const [visible, setVisible] = useState(false);
  return (
    <span className="password-input">
      <input {...inputProps} type={visible ? "text" : "password"} className={className} />
      <button
        type="button"
        className="password-input-toggle"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? "Hide password" : "Show password"}
        aria-pressed={visible}
      >
        {visible ? "Hide" : "Show"}
      </button>
    </span>
  );
}
