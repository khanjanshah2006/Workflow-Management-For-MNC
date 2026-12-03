import { useEffect } from "react";

// One app-wide keyboard handler for every dialog (role="dialog" or "alertdialog"):
// - focus moves into a dialog when it opens, and back to the opener when it closes (G-49);
// - Tab and Shift+Tab stay inside the top-most dialog (G-49);
// - Escape closes the top-most dialog through its own Close/Cancel button (G-50).
// Dialogs keep their own markup; this only adds the behaviour they were missing.

const DIALOG_SELECTOR = '[role="dialog"], [role="alertdialog"]';
const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
const CLOSE_LABEL = /^(close|cancel|dismiss|close dialog|close panel|close drawer|keep|no)\b/i;

function visible(el) {
  return el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden";
}

function topDialog() {
  const all = Array.from(document.querySelectorAll(DIALOG_SELECTOR)).filter(visible);
  return all[all.length - 1] || null;
}

function focusables(dialog) {
  return Array.from(dialog.querySelectorAll(FOCUSABLE)).filter(visible);
}

function closeButton(dialog) {
  const buttons = Array.from(dialog.querySelectorAll("button:not([disabled])")).filter(visible);
  return (
    buttons.find((b) => CLOSE_LABEL.test((b.getAttribute("aria-label") || "").trim())) ||
    buttons.find((b) => CLOSE_LABEL.test((b.textContent || "").trim())) ||
    buttons.find((b) => /close|cancel|dismiss/i.test(b.getAttribute("title") || ""))
  );
}

function focusInto(dialog) {
  if (dialog.contains(document.activeElement)) return;
  const first =
    focusables(dialog).find((el) => el.matches("input, select, textarea")) || focusables(dialog)[0];
  if (first) first.focus();
  else {
    if (!dialog.hasAttribute("tabindex")) dialog.setAttribute("tabindex", "-1");
    dialog.focus();
  }
}

export function useDialogA11y() {
  useEffect(() => {
    const openers = new Map(); // dialog element -> element focused before it opened
    let known = new Set();
    // Some dialogs focus their own field as they mount, so remember the last focus
    // outside any dialog: that's the opener to return to.
    let lastOutside = document.activeElement;
    const onFocusIn = (e) => {
      if (!(e.target instanceof Element) || !e.target.closest(DIALOG_SELECTOR)) lastOutside = e.target;
    };
    document.addEventListener("focusin", onFocusIn, true);

    const sync = () => {
      const now = new Set(Array.from(document.querySelectorAll(DIALOG_SELECTOR)).filter(visible));
      for (const d of now) {
        if (!known.has(d)) {
          openers.set(d, d.contains(document.activeElement) ? lastOutside : document.activeElement);
          // Let the dialog render its fields before focusing.
          requestAnimationFrame(() => d.isConnected && focusInto(d));
        }
      }
      for (const d of known) {
        if (!now.has(d)) {
          const opener = openers.get(d);
          openers.delete(d);
          if (opener && opener.isConnected && !topDialog()) opener.focus?.();
        }
      }
      known = now;
    };

    const observer = new MutationObserver(sync);
    observer.observe(document.body, { childList: true, subtree: true });

    const onKeyDown = (e) => {
      const dialog = topDialog();
      if (!dialog) return;
      if (e.key === "Escape") {
        const btn = closeButton(dialog);
        if (btn) {
          e.preventDefault();
          e.stopPropagation();
          btn.click();
        }
        return;
      }
      if (e.key !== "Tab") return;
      const items = focusables(dialog);
      if (items.length === 0) {
        e.preventDefault();
        return;
      }
      const first = items[0];
      const last = items[items.length - 1];
      const active = document.activeElement;
      if (!dialog.contains(active)) {
        e.preventDefault();
        (e.shiftKey ? last : first).focus();
      } else if (e.shiftKey && active === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", onKeyDown, true);
    sync();
    return () => {
      observer.disconnect();
      document.removeEventListener("keydown", onKeyDown, true);
      document.removeEventListener("focusin", onFocusIn, true);
    };
  }, []);
}
