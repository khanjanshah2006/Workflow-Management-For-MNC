/** Rules for the "Change password" form (matches the API policy). */
export const MIN_PASSWORD_LENGTH = 8;
export const MAX_PASSWORD_BYTES = 72;

/**
 * Validates the change-password form. Returns an object of field errors
 * (empty when the form is valid).
 */
export function validatePasswordChange({ currentPassword, newPassword, confirmPassword }) {
  const errors = {};
  if (!currentPassword) errors.currentPassword = "Enter your current password.";
  if (!newPassword || newPassword.length < MIN_PASSWORD_LENGTH) {
    errors.newPassword = `Use at least ${MIN_PASSWORD_LENGTH} characters.`;
  } else if (new TextEncoder().encode(newPassword).length > MAX_PASSWORD_BYTES) {
    errors.newPassword = `Use at most ${MAX_PASSWORD_BYTES} characters.`;
  } else if (!/[A-Za-z]/.test(newPassword) || !/[0-9]/.test(newPassword)) {
    errors.newPassword = "Use at least one letter and one number.";
  } else if (newPassword === currentPassword) {
    errors.newPassword = "Choose a password different from the current one.";
  }
  if (confirmPassword !== newPassword) errors.confirmPassword = "The passwords don't match.";
  return errors;
}
