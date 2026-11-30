import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { LogoMark } from "../../components/ui/Icon";
import { useLightTheme } from "../../components/ui/useTheme";

const OFFICES = [
  { city: "Bengaluru", tz: "Asia/Kolkata" },
  { city: "Berlin", tz: "Europe/Berlin" },
  { city: "Austin", tz: "America/Chicago" },
];

function timeIn(tz) {
  try {
    return new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date());
  } catch {
    return "";
  }
}

/** Split sign-in layout from the design: brand panel with office clocks on the left, the form on the right. */
export default function AuthFrame({ children }) {
  useLightTheme();
  const [, tick] = useState(0);
  useEffect(() => {
    const id = setInterval(() => tick((n) => n + 1), 30000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="login-page-container">
      <aside className="auth-brand">
        <Link to="/" className="auth-brand-logo">
          <LogoMark size={26} />
          <span>WorkSphere</span>
        </Link>
        <div className="auth-brand-body">
          <p className="auth-brand-line">Delivery that holds together across offices and time zones.</p>
          <div className="auth-clocks" role="group" aria-label="Office times now">
            {OFFICES.map((o) => (
              <span key={o.city}>
                {o.city} <strong>{timeIn(o.tz)}</strong>
              </span>
            ))}
          </div>
        </div>
        <p className="auth-brand-note">
          Sign-ins are protected with two-step verification and recorded in the audit log. Never share your code with anyone, including IT.
        </p>
      </aside>
      <main className="auth-main">{children}</main>
    </div>
  );
}
