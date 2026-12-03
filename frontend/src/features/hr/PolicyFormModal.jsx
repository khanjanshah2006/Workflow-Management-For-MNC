import React, { useState, useEffect } from "react";
import { validatePolicyForm } from "./leavePolicyUtils.js";

import { WsIcon } from "../projects/ws/WsUi.jsx";
/**
 * PolicyFormModal Component (US-18 / S4-FE-3)
 *
 * Reusable modal for creating and editing leave policies:
 * - name: 2–50 chars (stripped)
 * - yearly_quota: integer 0–366 (type="number" min="0" max="366" step="1")
 * - is_paid: Paid/Unpaid toggle
 * - description: ≤ 1000 chars optional note
 * - Server 409 conflict maps directly to the name field error
 */
export default function PolicyFormModal({
  isOpen,
  onClose,
  onSave,
  policy = null,
  isLoading = false,
  serverError = null,
}) {
  const isEdit = Boolean(policy && policy.leave_type_id);

  const [formData, setFormData] = useState({
    name: "",
    yearly_quota: "",
    is_paid: true,
    region: "",
    description: "",
  });

  const [fieldErrors, setFieldErrors] = useState({});

  // Reset or populate formData when modal opens or policy prop changes
  useEffect(() => {
    if (isOpen) {
      if (policy) {
        setFormData({
          name: policy.name || "",
          yearly_quota: policy.yearly_quota !== undefined ? String(policy.yearly_quota) : "",
          is_paid: policy.is_paid !== undefined ? Boolean(policy.is_paid) : true,
          region: policy.region || "",
          description: policy.description || "",
        });
      } else {
        setFormData({
          name: "",
          yearly_quota: "",
          is_paid: true,
          region: "",
          description: "",
        });
      }
      setFieldErrors({});
    }
  }, [isOpen, policy]);

  // Handle server errors (especially 409 Duplicate Name)
  useEffect(() => {
    if (!serverError) return;

    const errMsg = typeof serverError === "string" ? serverError : serverError?.message || "";
    const isConflict =
      serverError?.status === 409 ||
      errMsg.toLowerCase().includes("already exists") ||
      errMsg.toLowerCase().includes("duplicate");

    if (isConflict) {
      setFieldErrors((prev) => ({
        ...prev,
        name: "A policy with this name already exists.",
      }));
    } else if (errMsg) {
      setFieldErrors((prev) => ({
        ...prev,
        general: errMsg,
      }));
    }
  }, [serverError]);

  if (!isOpen) return null;

  const handleChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
    // Clear error for that field as user types
    if (fieldErrors[field]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[field];
        return next;
      });
    }
  };

  const handleBlur = (field) => {
    const result = validatePolicyForm(formData);
    if (result.errors[field]) {
      setFieldErrors((prev) => ({ ...prev, [field]: result.errors[field] }));
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();

    const validation = validatePolicyForm(formData);
    if (!validation.isValid) {
      setFieldErrors(validation.errors);
      return;
    }

    const payload = {
      name: formData.name.trim(),
      yearly_quota: parseInt(formData.yearly_quota, 10),
      is_paid: Boolean(formData.is_paid),
      region: formData.region.trim() || null,
      description: formData.description.trim() || null,
    };

    onSave(payload);
  };

  return (
    <div
      className="lp-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="policy-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget && !isLoading) {
          onClose();
        }
      }}
    >
      <div className="lp-modal-dialog lp-policy-form-modal-dialog">
        <div className="lp-modal-header">
          <div>
            <h2 id="policy-modal-title" className="lp-modal-title">
              {isEdit ? "Edit Leave Policy" : "Create Leave Policy"}
            </h2>
            <p className="lp-modal-subtitle">
              {isEdit
                ? "Update quota, compensation type, or description."
                : "Define a new leave category and annual entitlement."}
            </p>
          </div>
          <button
            type="button"
            className="lp-modal-close-btn"
            onClick={onClose}
            disabled={isLoading}
            aria-label="Close dialog"
          >
            <WsIcon name="close" size={14} strokeWidth={2} />
          </button>
        </div>

        <form onSubmit={handleSubmit} noValidate>
          <div className="lp-modal-body">
            {fieldErrors.general && (
              <div className="lp-form-alert-error" role="alert">
                <WsIcon name="alert" size={14} /> {fieldErrors.general}
              </div>
            )}

            {/* Policy Name */}
            <div className="lp-form-group">
              <label htmlFor="policy-name" className="lp-form-label">
                Policy Name <span className="lp-required-star">*</span>
              </label>
              <input
                id="policy-name"
                type="text"
                className={`lp-form-input ${fieldErrors.name ? "lp-input-error" : ""}`}
                placeholder="e.g. Annual Leave, Paternity Leave"
                value={formData.name}
                onChange={(e) => handleChange("name", e.target.value)}
                onBlur={() => handleBlur("name")}
                maxLength={60}
                disabled={isLoading}
                required
                autoFocus
              />
              <div className="lp-form-field-meta">
                {fieldErrors.name ? (
                  <span className="lp-field-error-msg" role="alert">{fieldErrors.name}</span>
                ) : (
                  <span className="lp-field-hint">2 to 50 characters</span>
                )}
                <span className="lp-char-count">{formData.name.trim().length}/50</span>
              </div>
            </div>

            {/* Yearly Quota */}
            <div className="lp-form-group">
              <label htmlFor="policy-quota" className="lp-form-label">
                Yearly Quota (Days) <span className="lp-required-star">*</span>
              </label>
              <input
                id="policy-quota"
                type="number"
                min="0"
                max="366"
                step="1"
                className={`lp-form-input ${fieldErrors.yearly_quota ? "lp-input-error" : ""}`}
                placeholder="e.g. 20"
                value={formData.yearly_quota}
                onChange={(e) => handleChange("yearly_quota", e.target.value)}
                onBlur={() => handleBlur("yearly_quota")}
                disabled={isLoading}
                required
              />
              <div className="lp-form-field-meta">
                {fieldErrors.yearly_quota ? (
                  <span className="lp-field-error-msg" role="alert">{fieldErrors.yearly_quota}</span>
                ) : (
                  <span className="lp-field-hint">Whole integer between 0 and 366 days</span>
                )}
              </div>
            </div>

            {/* Region / Office Setting */}
            <div className="lp-form-group">
              <label htmlFor="policy-region" className="lp-form-label">
                Region / Office <span className="lp-optional-tag">(Optional)</span>
              </label>
              <input
                id="policy-region"
                type="text"
                list="lp-region-presets"
                className={`lp-form-input ${fieldErrors.region ? "lp-input-error" : ""}`}
                placeholder="e.g. Global, India, United States, EMEA"
                value={formData.region}
                onChange={(e) => handleChange("region", e.target.value)}
                onBlur={() => handleBlur("region")}
                maxLength={100}
                disabled={isLoading}
              />
              <datalist id="lp-region-presets">
                <option value="Global" />
                <option value="India" />
                <option value="United States" />
                <option value="United Kingdom" />
                <option value="EMEA" />
                <option value="APAC" />
                <option value="Bangalore HQ" />
                <option value="New York Office" />
              </datalist>
              <div className="lp-form-field-meta">
                {fieldErrors.region ? (
                  <span className="lp-field-error-msg" role="alert">{fieldErrors.region}</span>
                ) : (
                  <span className="lp-field-hint">Leave blank for company-wide / global eligibility</span>
                )}
              </div>
            </div>

            {/* Paid / Unpaid Toggle */}
            <div className="lp-form-group">
              <label className="lp-form-label">Compensation Type</label>
              <div className="lp-paid-toggle-container">
                <label className="lp-switch-label">
                  <input
                    type="checkbox"
                    className="lp-switch-checkbox"
                    checked={formData.is_paid}
                    onChange={(e) => handleChange("is_paid", e.target.checked)}
                    disabled={isLoading}
                  />
                  <span className="lp-switch-slider"></span>
                  <span className="lp-switch-text">
                    {formData.is_paid ? "Paid Leave" : "Unpaid Leave"}
                  </span>
                </label>
                <span className="lp-toggle-explanation">
                  {formData.is_paid
                    ? "Employee is compensated normally during this absence."
                    : "Absence is recorded without wage compensation."}
                </span>
              </div>
            </div>

            {/* Description */}
            <div className="lp-form-group">
              <label htmlFor="policy-description" className="lp-form-label">
                Description <span className="lp-optional-tag">(Optional)</span>
              </label>
              <textarea
                id="policy-description"
                className={`lp-form-textarea ${fieldErrors.description ? "lp-input-error" : ""}`}
                placeholder="Guidelines, eligibility rules, or documentation required..."
                rows={3}
                value={formData.description}
                onChange={(e) => handleChange("description", e.target.value)}
                onBlur={() => handleBlur("description")}
                maxLength={1000}
                disabled={isLoading}
              />
              <div className="lp-form-field-meta">
                {fieldErrors.description ? (
                  <span className="lp-field-error-msg" role="alert">{fieldErrors.description}</span>
                ) : (
                  <span className="lp-field-hint">Maximum 1000 characters</span>
                )}
                <span className="lp-char-count">{formData.description.length}/1000</span>
              </div>
            </div>
          </div>

          <div className="lp-modal-footer">
            <button
              type="button"
              className="lp-btn lp-btn-secondary"
              onClick={onClose}
              disabled={isLoading}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="lp-btn lp-btn-primary"
              disabled={isLoading}
            >
              {isLoading
                ? isEdit
                  ? "Saving Changes..."
                  : "Creating Policy..."
                : isEdit
                ? "Save Changes"
                : "Create Policy"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
