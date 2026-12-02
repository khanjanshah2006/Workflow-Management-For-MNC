/** Rules for the "Change password" form (matches the API: at least 8 characters). */
export const MIN_PASSWORD_LENGTH = 8;

/**
 * Validates the change-password form. Returns an object of field errors
 * (empty when the form is valid).
 */
export function validatePasswordChange({ currentPassword, newPassword, confirmPassword }) {
  const errors = {};
  if (!currentPassword) errors.currentPassword = "Enter your current password.";
  if (!newPassword || newPassword.length < MIN_PASSWORD_LENGTH) {
    errors.newPassword = `Use at least ${MIN_PASSWORD_LENGTH} characters.`;
  } else if (newPassword === currentPassword) {
    errors.newPassword = "Choose a password different from the current one.";
  }
  if (confirmPassword !== newPassword) errors.confirmPassword = "The passwords don't match.";
  return errors;
}
