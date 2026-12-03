import { useState, useEffect, useRef, useMemo } from "react";
import { Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { profileApi } from "../../api/profileApi";
import { useAuth } from "../../hooks/useAuth";
import ProposeSkillModal from "./ProposeSkillModal";
import MySkillRequestsList from "./MySkillRequestsList";
import {
  PROFICIENCY_LABELS,
} from "../skills/skillRequestUtils";
import "./profile.css";
import Icon from "../../components/ui/Icon";
import {
  isMissingEmployeeProfileError,
  shouldRetryProfileQuery,
  buildAccountFallbackSummary,
} from "./profileState";

const ROLE_NAMES = {
  EMPLOYEE: "Employee",
  TEAM_LEAD: "Team Lead",
  PM: "Project Manager",
  HR: "HR Manager",
  IT_SUPPORT: "IT Support",
  MNC_EXECUTIVE: "Executive",
  ADMIN: "Admin",
  SYSTEM_ADMIN: "System Admin",
};

/**
 * Validates telephone number according to international and domestic standards (E.164).
 * Requires 7 to 15 digits, allowing standard punctuation (+, spaces, hyphens, parentheses, dots).
 *
 * @param {string} phone
 * @returns {string|null} Error message or null if valid
 */
export function validatePhoneNumber(phone) {
  // Phone is optional: people can save a bio or emergency contact without one.
  if (phone === null || phone === undefined) return null;
  const str = String(phone).trim();
  if (!str) return null;

  // Basic format check (only allows digits, +, spaces, hyphens, parentheses, and dots)
  const phonePattern = /^\+?[0-9\s\-().]{7,25}$/;
  if (!phonePattern.test(str)) {
    return "Please enter a valid phone number (e.g. +91 98765 43210).";
  }

  // Count raw digits (must be 7-15 digits per ITU E.164 standard)
  const digitsOnly = str.replace(/\D/g, "");
  if (digitsOnly.length < 7 || digitsOnly.length > 15) {
    return "Phone number must contain between 7 and 15 digits.";
  }

  return null;
}

/**
 * Formats ISO date string into readable display format (e.g., "Mar 15, 2023").
 * Supports both "YYYY-MM-DD" and full ISO timestamps.
 *
 * @param {string} dateStr
 * @returns {string}
 */
export function formatJoiningDate(dateStr) {
  if (!dateStr) return "—";
  try {
    const cleanStr = String(dateStr).split("T")[0];
    const [year, month, day] = cleanStr.split("-");
    if (!year || !month || !day) return String(dateStr);
    const date = new Date(Number(year), Number(month) - 1, Number(day));
    if (isNaN(date.getTime())) return String(dateStr);
    return date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  } catch {
    return String(dateStr);
  }
}

/**
 * Generates 1-2 letter uppercase initials from full name.
 * @param {string} name
 * @returns {string}
 */
export function getInitials(name) {
  if (!name || typeof name !== "string") return "EM";
  const parts = name.trim().split(/\s+/);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }
  return name.trim().slice(0, 2).toUpperCase();
}

/**
 * ProfilePage (US-03 / Issue #39: Employee Self-Service Profile Page)
 *
 * Features:
 * - Read-only display of Employee code, Department, Designation, Joining date, Email.
 * - "Edit Profile" toggle for Phone, Emergency contact, and Bio.
 * - Phone number validation before submitting.
 * - Updates editable fields via PUT /api/v1/profile/me.
 * - Success and error toasts on submission.
 * - Loading skeleton, Error state with retry, and Empty state.
 */
export default function ProfilePage() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const phoneInputRef = useRef(null);

  // Edit toggle state (Requirement 2)
  const [isEditing, setIsEditing] = useState(false);

  // Form input state for editable fields (Phone, Emergency contact, Bio)
  const [formData, setFormData] = useState({
    phone: "",
    emergency_contact: "",
    bio: "",
  });

  // Validation errors
  const [fieldErrors, setFieldErrors] = useState({});

  // Workload visibility state (US-35 / D-11)
  const [workloadVis, setWorkloadVis] = useState({
    team_lead: true,
    pm: true,
    hr: true,
    mnc_executive: true,
  });

  // Toast state: { type: 'success' | 'error', title: string, message: string, id: number } | null
  const [toast, setToast] = useState(null);
  const toastTimerRef = useRef(null);

  const showToast = (type, title, message) => {
    if (toastTimerRef.current) {
      clearTimeout(toastTimerRef.current);
    }
    setToast({ type, title, message, id: Date.now() });
    toastTimerRef.current = setTimeout(
      () => {
        setToast(null);
      },
      type === "error" ? 6000 : 4500
    );
  };

  const dismissToast = () => {
    if (toastTimerRef.current) {
      clearTimeout(toastTimerRef.current);
    }
    setToast(null);
  };

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    };
  }, []);

  // 1. Fetch current employee profile: GET /api/v1/profile/me
  const {
    data: profile,
    isLoading,
    isError,
    error,
    refetch,
    isFetching,
  } = useQuery({
    queryKey: ["profile", "me"],
    queryFn: profileApi.getMyProfile,
    retry: shouldRetryProfileQuery,
  });

  // Synchronize form data when profile loads or updates (only when not actively editing)
  useEffect(() => {
    if (profile && !isEditing) {
      setFormData({
        phone: profile.phone || "",
        emergency_contact: profile.emergency_contact || "",
        bio: profile.bio || "",
      });
    }
    if (profile?.workload_visibility) {
      setWorkloadVis({
        team_lead: profile.workload_visibility.team_lead !== false,
        pm: profile.workload_visibility.pm !== false,
        hr: profile.workload_visibility.hr !== false,
        mnc_executive: profile.workload_visibility.mnc_executive !== false,
      });
    }
  }, [profile, isEditing]);

  const visibilityMutation = useMutation({
    mutationFn: (payload) => profileApi.updateWorkloadVisibility(payload),
    onSuccess: (updatedData) => {
      queryClient.setQueryData(["profile", "me"], updatedData);
      queryClient.invalidateQueries({ queryKey: ["profile", "me"] });
      showToast(
        "success",
        "Workload Privacy Updated",
        "Your workload percentage visibility preferences have been saved."
      );
    },
    onError: (err) => {
      const message = err?.message || err?.data?.detail || "Failed to update workload visibility.";
      showToast("error", "Update Failed", message);
    },
  });

  // Focus phone input when entering edit mode
  useEffect(() => {
    if (isEditing && phoneInputRef.current) {
      phoneInputRef.current.focus();
    }
  }, [isEditing]);

  // 2. Mutation for updating profile: PUT /api/v1/profile/me (Requirement 4)
  const updateMutation = useMutation({
    mutationFn: (payload) => profileApi.updateMyProfile(payload),
    onSuccess: (updatedData) => {
      // Invalidate and optimistically update React Query cache
      queryClient.setQueryData(["profile", "me"], updatedData);
      queryClient.invalidateQueries({ queryKey: ["profile", "me"] });

      setIsEditing(false);
      setFieldErrors({});

      // Show success toast (Requirement 5)
      showToast(
        "success",
        "Profile Updated",
        "Your contact information and bio have been successfully saved."
      );
    },
    onError: (err) => {
      // Show error toast (Requirement 6)
      const message =
        err?.message ||
        err?.data?.detail ||
        "An unexpected error occurred while saving your profile. Please try again.";
      showToast("error", "Update Failed", message);
    },
  });

  // 3. Fetch current employee skills: GET /api/v1/profile/me/skills (US-34)
  const {
    data: skills = [],
    isLoading: isLoadingSkills,
    isError: isErrorSkills,
    error: skillsError,
    refetch: _refetchSkills,
  } = useQuery({
    queryKey: ["profile", "skills"],
    queryFn: profileApi.getMySkills,
    retry: 1,
    enabled: Boolean(profile),
  });

  // 4. Fetch current employee skill requests: GET /api/v1/profile/me/skill-requests (US-34)
  const {
    data: skillRequests = [],
    isLoading: isLoadingSkillRequests,
    isError: isErrorSkillRequests,
    error: skillRequestsError,
    refetch: refetchSkillRequests,
  } = useQuery({
    queryKey: ["profile", "skill-requests"],
    queryFn: profileApi.getMySkillRequests,
    retry: 1,
    enabled: Boolean(profile),
  });

  // Modal state for proposing skill changes (ADD / UPDATE / REMOVE)
  const [isSkillModalOpen, setIsSkillModalOpen] = useState(false);
  const [skillModalMode, setSkillModalMode] = useState("ADD");
  const [selectedSkillForModal, setSelectedSkillForModal] = useState(null);

  // Set of skill IDs that currently have a PENDING request
  const pendingSkillIds = useMemo(() => {
    const ids = new Set();
    if (Array.isArray(skillRequests)) {
      skillRequests.forEach((req) => {
        if (req?.status === "PENDING" && req.skill_id) {
          ids.add(Number(req.skill_id));
        }
      });
    }
    return ids;
  }, [skillRequests]);

  // Reopen a rejected proposal with its earlier values (walkthrough bug 55).
  const handleResubmit = (req) => {
    const action = String(req.action || "").toUpperCase();
    const prior = {
      skill_id: req.skill_id,
      name: req.skill_name || req.proposed_skill_name,
      proposed_skill_name: req.proposed_skill_name || req.skill_name || "",
      proficiency: req.proficiency,
      years_of_experience: req.years_of_experience,
      resubmit: true,
    };
    setSkillModalMode(action === "UPDATE" ? "UPDATE" : "ADD");
    setSelectedSkillForModal(prior);
    setIsSkillModalOpen(true);
  };

  const handleAddSkillClick = () => {
    setSkillModalMode("ADD");
    setSelectedSkillForModal(null);
    setIsSkillModalOpen(true);
  };

  const handleProposeChange = (skillItem) => {
    setSkillModalMode("UPDATE");
    setSelectedSkillForModal(skillItem);
    setIsSkillModalOpen(true);
  };

  const handleProposeRemoval = (skillItem) => {
    setSkillModalMode("REMOVE");
    setSelectedSkillForModal(skillItem);
    setIsSkillModalOpen(true);
  };

  const handleSkillProposalSuccess = (createdRequest, mode) => {
    queryClient.invalidateQueries({ queryKey: ["profile", "skill-requests"] });
    queryClient.invalidateQueries({ queryKey: ["profile", "skills"] });
    queryClient.invalidateQueries({ queryKey: ["profile", "me"] });
    const actionLabel = mode === "REMOVE" ? "removal" : mode === "UPDATE" ? "change" : "addition";
    showToast(
      "success",
      "Proposal Submitted",
      `Your skill ${actionLabel} proposal has been submitted to your Team Lead and HR.`
    );
  };

  const handleSkillProposalError = (err) => {
    const errMsg = err?.data?.detail || err?.message || "";
    const isConflict =
      err?.status === 409 ||
      errMsg.toLowerCase().includes("pending request already exists");
    if (isConflict) {
      showToast(
        "error",
        "Duplicate Proposal",
        "A pending proposal already exists for this skill."
      );
    }
  };

  const handleStartEdit = () => {
    if (profile) {
      setFormData({
        phone: profile.phone || "",
        emergency_contact: profile.emergency_contact || "",
        bio: profile.bio || "",
      });
    }
    setFieldErrors({});
    setIsEditing(true);
  };

  const handleCancelEdit = () => {
    if (profile) {
      setFormData({
        phone: profile.phone || "",
        emergency_contact: profile.emergency_contact || "",
        bio: profile.bio || "",
      });
    }
    setFieldErrors({});
    setIsEditing(false);
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));

    // Clear field-level error upon typing
    if (fieldErrors[name]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (updateMutation.isPending) return;

    // Validate phone number before submitting (Requirement 3)
    const errors = {};
    const phoneError = validatePhoneNumber(formData.phone);
    if (phoneError) {
      errors.phone = phoneError;
    }

    if (formData.emergency_contact && formData.emergency_contact.length > 100) {
      errors.emergency_contact = "Emergency contact must not exceed 100 characters.";
    }

    if (formData.bio && formData.bio.length > 500) {
      errors.bio = "Bio must not exceed 500 characters.";
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      if (errors.phone && phoneInputRef.current) {
        phoneInputRef.current.focus();
      }
      return;
    }

    setFieldErrors({});

    // Submit PUT API (Requirement 4)
    updateMutation.mutate({
      phone: formData.phone.trim(),
      emergency_contact: formData.emergency_contact.trim(),
      bio: formData.bio.trim(),
    });
  };

  // RBAC Client Guard (Client role has no internal employee profile)
  if (user?.role === "CLIENT") {
    return (
      <section className="page profile-page-container">
        <div className="profile-header-row">
          <div className="profile-header-info">
            <div className="page-eyebrow">WORKSPACE / EMPLOYEE SELF-SERVICE</div>
            <h1>Employee Profile</h1>
          </div>
        </div>

        <div className="placeholder-panel">
          <div className="placeholder-symbol"><Icon name="lock" size={14} /></div>
          <h2>Access Restricted</h2>
          <p>
            Client portal accounts do not have an internal employee profile.
          </p>
          <span className="status-label" style={{ marginTop: 24 }}>
            RBAC Protected · Internal Employees Only
          </span>
        </div>
      </section>
    );
  }

  // Unauthenticated 401 State
  if (!isLoading && isError && error?.status === 401) {
    return (
      <section className="page profile-page-container">
        <div className="profile-header-row">
          <div className="profile-header-info">
            <div className="page-eyebrow">WORKSPACE / EMPLOYEE SELF-SERVICE</div>
            <h1>Employee Profile</h1>
            <p className="page-description">
              View your organizational profile and manage your personal contact information.
            </p>
          </div>
        </div>

        <div className="placeholder-panel">
          <div className="placeholder-symbol"><Icon name="lock" size={14} /></div>
          <h2>Authentication Required</h2>
          <p>
            You must be signed in to view and manage your employee profile.
          </p>
          <div style={{ marginTop: 20 }}>
            <Link to="/login" className="btn-primary" style={{ textDecoration: "none" }}>
              Go to Sign In →
            </Link>
          </div>
          <span className="status-label" style={{ marginTop: 24 }}>
            RBAC Protected · Active Session Required
          </span>
        </div>
      </section>
    );
  }

  const isMissingProfile =
    !isLoading && ((isError && isMissingEmployeeProfileError(error)) || (!isError && !profile));
  const accountSummary = buildAccountFallbackSummary(user);

  const departmentName =
    (typeof profile?.department === "string" ? profile.department : null) ||
    profile?.department?.name ||
    profile?.department?.description ||
    "Not assigned";
  const initials = getInitials(profile?.full_name);
  const isActive = (profile?.status || "ACTIVE").toUpperCase() === "ACTIVE";

  return (
    <section className="page profile-page-container">
      {/* Toast Notification Element (Requirements 5 & 6) */}
      {toast && (
        <div className="profile-toast-container" aria-live="polite">
          <div
            className={`profile-toast profile-toast-${toast.type}`}
            role={toast.type === "error" ? "alert" : "status"}
          >
            <span className="profile-toast-icon" aria-hidden="true">
              <Icon name={toast.type === "success" ? "check" : "risk"} size={14} />
            </span>
            <div className="profile-toast-content">
              <div className="profile-toast-title">{toast.title}</div>
              <div className="profile-toast-message">{toast.message}</div>
            </div>
            <button
              type="button"
              className="profile-toast-close"
              onClick={dismissToast}
              aria-label="Dismiss notification"
            >
              ×
            </button>
          </div>
        </div>
      )}

      {/* Page Header */}
      <div className="profile-header-row">
        <div className="profile-header-info">
          <div className="page-eyebrow">WORKSPACE / EMPLOYEE SELF-SERVICE</div>
          <h1>My Profile</h1>
          <p className="page-description">
            Review organizational assignment details and maintain your self-service contact records.
          </p>
        </div>

        {/* Global Refresh Button */}
        {!isLoading && !isError && (
          <button
            type="button"
            className="btn-secondary"
            onClick={() => refetch()}
            disabled={isFetching || updateMutation.isPending}
            title="Refresh profile data from server"
          >
            {isFetching ? "Refreshing..." : "↻ Refresh"}
          </button>
        )}
      </div>

      {/* Loading Skeletons */}
      {isLoading && (
        <div className="profile-skeleton-card" aria-busy="true" aria-label="Loading profile details">
          <div style={{ display: "flex", gap: "20px", alignItems: "center", marginBottom: "28px" }}>
            <div className="profile-skeleton-line" style={{ width: "72px", height: "72px", borderRadius: "50%" }} />
            <div style={{ display: "flex", flexDirection: "column", gap: "10px", flex: 1 }}>
              <div className="profile-skeleton-line" style={{ width: "240px", height: "24px" }} />
              <div className="profile-skeleton-line" style={{ width: "160px", height: "16px" }} />
            </div>
          </div>
          <div className="profile-sections-grid">
            <div className="profile-skeleton-line" style={{ height: "300px" }} />
            <div className="profile-skeleton-line" style={{ height: "300px" }} />
          </div>
        </div>
      )}

      {/* Error State with Retry (Non-401 / Non-404 errors) */}
      {!isLoading && isError && !isMissingEmployeeProfileError(error) && (
        <div className="profile-error-banner" role="alert">
          <div className="profile-error-banner-content">
            <span className="profile-error-banner-icon" aria-hidden="true"><Icon name="risk" size={14} /></span>
            <div>
              <strong>Unable to load employee profile</strong>
              <div style={{ fontSize: "12.5px", marginTop: "2px" }}>
                {error?.message || "Could not retrieve your employee profile. Please verify your connection."}
              </div>
            </div>
          </div>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => refetch()}
          >
            Try Again
          </button>
        </div>
      )}

      {/* Account-Only Fallback State (Accounts created without a linked HR Employee row) */}
      {isMissingProfile && (
        <>
          <div className="profile-hero-card">
            <div className="profile-hero-identity">
              <div className="profile-avatar-large" aria-hidden="true">
                {accountSummary.initials}
              </div>
              <div className="profile-hero-details">
                <h2>{accountSummary.displayName}</h2>
                <div className="profile-hero-sub">
                  <span>{accountSummary.roleLabel}</span>
                  <span className="profile-hero-sub-sep" aria-hidden="true">•</span>
                  <span>{accountSummary.email}</span>
                </div>
                <div className="profile-badges-row">
                  <span
                    className={`profile-status-badge ${
                      accountSummary.isActive ? "profile-status-active" : "profile-status-inactive"
                    }`}
                  >
                    <span className="profile-status-dot" aria-hidden="true" />
                    {accountSummary.isActive ? "ACTIVE" : "INACTIVE"}
                  </span>
                  <span className="profile-code-chip" title="No HR employee record linked">
                    Account Only
                  </span>
                </div>
              </div>
            </div>

            <div className="profile-hero-actions">
              <Link to="/account/security" className="btn-secondary" style={{ textDecoration: "none" }}>
                <span aria-hidden="true"><Icon name="shield" size={14} /></span> Security Settings
              </Link>
              {accountSummary.isAdmin && (
                <Link to="/admin/users" className="btn-primary" style={{ textDecoration: "none" }}>
                  <span aria-hidden="true"><Icon name="key" size={14} /></span> User Admin
                </Link>
              )}
              {accountSummary.isHr && (
                <Link to="/hr/employees" className="btn-primary" style={{ textDecoration: "none" }}>
                  <span aria-hidden="true"><Icon name="people" size={14} /></span> Employees
                </Link>
              )}
              {!accountSummary.isAdmin && !accountSummary.isHr && (
                <Link to="/dashboard" className="btn-primary" style={{ textDecoration: "none" }}>
                  <span aria-hidden="true"><Icon name="home" size={14} /></span> Dashboard
                </Link>
              )}
            </div>
          </div>

          <div className="profile-sections-grid">
            <div className="profile-card">
              <div className="profile-card-header">
                <div className="profile-card-title-group">
                  <h3>
                    <span aria-hidden="true"><Icon name="shield" size={14} /></span> Account Information
                  </h3>
                  <p className="profile-card-subtitle">
                    Managed by System Administration
                  </p>
                </div>
                <span className="profile-readonly-note">Set by an administrator</span>
              </div>

              <div className="profile-card-body">
                <div className="profile-field">
                  <label className="profile-field-label">Corporate Email</label>
                  <div className="profile-field-readonly-box">
                    <span>{accountSummary.email}</span>
                    <span className="profile-field-readonly-tag">Login ID</span>
                  </div>
                </div>

                <div className="profile-field">
                  <label className="profile-field-label">System Role</label>
                  <div className="profile-field-readonly-box">
                    <span>{accountSummary.roleLabel}</span>
                    <span className="profile-field-readonly-tag">{accountSummary.roleCode}</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="profile-card">
              <div className="profile-card-header">
                <div className="profile-card-title-group">
                  <h3>
                    <span aria-hidden="true"><Icon name="person" size={14} /></span> Employee Record Status
                  </h3>
                  <p className="profile-card-subtitle">
                    HR Directory &amp; Organizational Assignment
                  </p>
                </div>
              </div>

              <div className="profile-card-body">
                <p style={{ margin: 0, fontSize: "13.5px", lineHeight: 1.6, color: "var(--ws-text-2)" }}>
                  This login account is active, but it does not have a linked HR employee profile yet
                  (for example, accounts provisioned directly through User Administration).
                </p>
                <p style={{ margin: 0, fontSize: "13.5px", lineHeight: 1.6, color: "var(--ws-text-2)" }}>
                  Contact Human Resources if you need an employee code, department assignment, or self-service
                  skill &amp; contact fields enabled for this account.
                </p>
                <div>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => refetch()}
                    disabled={isFetching}
                  >
                    {isFetching ? "Checking..." : "↻ Check Again"}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Main Profile View & Edit Form */}
      {!isLoading && !isError && profile && (
        <>
          {/* Profile Hero Summary Card */}
          <div className="profile-hero-card">
            <div className="profile-hero-identity">
              <div className="profile-avatar-large" aria-hidden="true">
                {initials}
              </div>
              <div className="profile-hero-details">
                <h2>{profile.full_name || "Employee"}</h2>
                <div className="profile-hero-sub">
                  <span>{profile.designation || "Designation unspecified"}</span>
                  <span className="profile-hero-sub-sep" aria-hidden="true">•</span>
                  <span>{departmentName}</span>
                </div>
                <div className="profile-badges-row">
                  <span
                    className={`profile-status-badge ${
                      isActive ? "profile-status-active" : "profile-status-inactive"
                    }`}
                  >
                    <span className="profile-status-dot" aria-hidden="true" />
                    {profile.status || "ACTIVE"}
                  </span>
                  <span className="profile-code-chip" title="Employee Identification Code">
                    {profile.emp_code}
                  </span>
                </div>
              </div>
            </div>

            {/* Editing starts from the "Edit" button on the contact card; this only cancels. */}
            {isEditing && (
              <div className="profile-hero-actions">
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={handleCancelEdit}
                  disabled={updateMutation.isPending}
                >
                  Cancel Editing
                </button>
              </div>
            )}
          </div>

          {/* Form wrapper for editable fields */}
          <form onSubmit={handleSubmit} noValidate>
            <div className="profile-sections-grid">
              {/* ============================================================== */}
              {/* SECTION 1: READ-ONLY ORGANIZATIONAL FIELDS (Requirement 1)      */}
              {/* ============================================================== */}
              <div className="profile-card">
                <div className="profile-card-header">
                  <div className="profile-card-title-group">
                    <h3>
                      <span aria-hidden="true"><Icon name="building" size={14} /></span> Organizational Information
                    </h3>
                    <p className="profile-card-subtitle">
                      Managed by Human Resources & Administration
                    </p>
                  </div>
                  <span className="profile-readonly-note">Set by HR</span>
                </div>

                <div className="profile-card-body">
                  {/* 1. Employee Code */}
                  <div className="profile-field">
                    <label className="profile-field-label" htmlFor="read-emp-code">
                      Employee Code
                    </label>
                    <div
                      id="read-emp-code"
                      className="profile-field-readonly-box profile-field-code"
                      aria-readonly="true"
                    >
                      <span>{profile.emp_code}</span>
                    </div>
                  </div>

                  {/* 2. Department */}
                  <div className="profile-field">
                    <label className="profile-field-label" htmlFor="read-dept">
                      Department
                    </label>
                    <div
                      id="read-dept"
                      className="profile-field-readonly-box"
                      aria-readonly="true"
                    >
                      <span>{departmentName}</span>
                    </div>
                  </div>

                  {/* 3. Designation */}
                  <div className="profile-field">
                    <label className="profile-field-label" htmlFor="read-designation">
                      Designation
                    </label>
                    <div
                      id="read-designation"
                      className="profile-field-readonly-box"
                      aria-readonly="true"
                    >
                      <span>{profile.designation || "—"}</span>
                    </div>
                  </div>

                  {/* 4. Joining Date */}
                  <div className="profile-field">
                    <label className="profile-field-label" htmlFor="read-doj">
                      Joining Date
                    </label>
                    <div
                      id="read-doj"
                      className="profile-field-readonly-box"
                      aria-readonly="true"
                    >
                      <span>{formatJoiningDate(profile.date_of_joining)}</span>
                    </div>
                  </div>

                  {/* Role, teams and who they report to */}
                  <div className="profile-field">
                    <span className="profile-field-label">Role</span>
                    <div className="profile-field-readonly-box" aria-readonly="true">
                      <span>{ROLE_NAMES[profile.role] || profile.role || "—"}</span>
                    </div>
                  </div>
                  <div className="profile-field">
                    <span className="profile-field-label">Team</span>
                    <div className="profile-field-readonly-box" aria-readonly="true">
                      <span>
                        {Array.isArray(profile.teams) && profile.teams.length
                          ? profile.teams.map((t) => t.name).join(", ")
                          : "Not in a team yet"}
                      </span>
                    </div>
                  </div>
                  <div className="profile-field">
                    <span className="profile-field-label">Reports to</span>
                    <div className="profile-field-readonly-box" aria-readonly="true">
                      <span>{profile.manager?.full_name || "—"}</span>
                    </div>
                  </div>

                  {/* 5. Email */}
                  <div className="profile-field">
                    <label className="profile-field-label" htmlFor="read-email">
                      Official Email
                    </label>
                    <div
                      id="read-email"
                      className="profile-field-readonly-box"
                      aria-readonly="true"
                    >
                      <span>{profile.email}</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* ============================================================== */}
              {/* SECTION 2: EDITABLE PERSONAL & CONTACT FIELDS (Requirements 2-4)*/}
              {/* ============================================================== */}
              <div className="profile-card">
                <div className="profile-card-header">
                  <div className="profile-card-title-group">
                    <h3>
                      <span aria-hidden="true"><Icon name="person" size={14} /></span> Personal & Contact Details
                    </h3>
                    <p className="profile-card-subtitle">
                      {isEditing
                        ? "Editing personal contact info and biography"
                        : "Self-service contact and communication details"}
                    </p>
                  </div>
                  {!isEditing && (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={handleStartEdit}
                      style={{ fontSize: "12px", padding: "5px 12px" }}
                    >
                      Edit
                    </button>
                  )}
                </div>

                <div className="profile-card-body">
                  {/* 1. Phone Field */}
                  <div className="profile-field">
                    <label className="profile-field-label" htmlFor="profile-phone">
                      Phone Number {isEditing && <span style={{ color: "var(--ws-danger-fg)" }}>*</span>}
                    </label>
                    {isEditing ? (
                      <>
                        <input
                          ref={phoneInputRef}
                          id="profile-phone"
                          name="phone"
                          type="tel"
                          className={`profile-input ${fieldErrors.phone ? "profile-input-error" : ""}`}
                          placeholder="+91 98765 43210"
                          value={formData.phone}
                          onChange={handleChange}
                          disabled={updateMutation.isPending}
                          aria-invalid={Boolean(fieldErrors.phone)}
                          aria-describedby={fieldErrors.phone ? "phone-error-msg" : "phone-hint-msg"}
                          maxLength={50}
                          required
                        />
                        <div className="profile-field-footer">
                          {fieldErrors.phone ? (
                            <span id="phone-error-msg" className="profile-field-error-msg" role="alert">
                              {fieldErrors.phone}
                            </span>
                          ) : (
                            <span id="phone-hint-msg" className="profile-field-hint">
                              Optional. Include the country code, e.g. +91 98765 43210
                            </span>
                          )}
                        </div>
                      </>
                    ) : (
                      <div className="profile-field-readonly-box">
                        <span>
                          {profile.phone ? (
                            <a
                              href={`tel:${profile.phone}`}
                              style={{ color: "var(--ws-accent)", textDecoration: "none" }}
                            >
                              {profile.phone}
                            </a>
                          ) : (
                            <span style={{ color: "var(--ws-text-3)", fontStyle: "italic" }}>
                              Not provided
                            </span>
                          )}
                        </span>
                      </div>
                    )}
                  </div>

                  {/* 2. Emergency Contact Field */}
                  <div className="profile-field">
                    <label className="profile-field-label" htmlFor="profile-emergency-contact">
                      Emergency Contact
                    </label>
                    {isEditing ? (
                      <>
                        <input
                          id="profile-emergency-contact"
                          name="emergency_contact"
                          type="text"
                          className={`profile-input ${
                            fieldErrors.emergency_contact ? "profile-input-error" : ""
                          }`}
                          placeholder="e.g. Asha Iyer (Mother) +91 98765 43210"
                          value={formData.emergency_contact}
                          onChange={handleChange}
                          disabled={updateMutation.isPending}
                          aria-invalid={Boolean(fieldErrors.emergency_contact)}
                          aria-describedby={
                            fieldErrors.emergency_contact ? "emergency-error-msg" : "emergency-hint-msg"
                          }
                          maxLength={100}
                        />
                        <div className="profile-field-footer">
                          {fieldErrors.emergency_contact ? (
                            <span
                              id="emergency-error-msg"
                              className="profile-field-error-msg"
                              role="alert"
                            >
                              {fieldErrors.emergency_contact}
                            </span>
                          ) : (
                            <span id="emergency-hint-msg" className="profile-field-hint">
                              Name, relationship, and contact telephone
                            </span>
                          )}
                        </div>
                      </>
                    ) : (
                      <div className="profile-field-readonly-box">
                        <span>
                          {profile.emergency_contact ? (
                            profile.emergency_contact
                          ) : (
                            <span style={{ color: "var(--ws-text-3)", fontStyle: "italic" }}>
                              Not provided
                            </span>
                          )}
                        </span>
                      </div>
                    )}
                  </div>

                  {/* 3. Bio Field */}
                  <div className="profile-field">
                    <label className="profile-field-label" htmlFor="profile-bio">
                      Professional Bio
                    </label>
                    {isEditing ? (
                      <>
                        <textarea
                          id="profile-bio"
                          name="bio"
                          className={`profile-textarea ${fieldErrors.bio ? "profile-input-error" : ""}`}
                          placeholder="Brief summary of your professional background, domain expertise, skills, or personal interests..."
                          value={formData.bio}
                          onChange={handleChange}
                          disabled={updateMutation.isPending}
                          aria-invalid={Boolean(fieldErrors.bio)}
                          aria-describedby={fieldErrors.bio ? "bio-error-msg" : "bio-hint-msg"}
                          maxLength={500}
                          rows={4}
                        />
                        <div className="profile-field-footer">
                          {fieldErrors.bio ? (
                            <span id="bio-error-msg" className="profile-field-error-msg" role="alert">
                              {fieldErrors.bio}
                            </span>
                          ) : (
                            <span id="bio-hint-msg" className="profile-field-hint">
                              Visible across team collaboration views
                            </span>
                          )}
                          <span className="profile-char-count">
                            {(formData.bio || "").length}/500
                          </span>
                        </div>
                      </>
                    ) : (
                      <div
                        className="profile-field-readonly-box"
                        style={{ minHeight: "80px", alignItems: "flex-start", whiteSpace: "pre-wrap" }}
                      >
                        {profile.bio ? (
                          <span>{profile.bio}</span>
                        ) : (
                          <span style={{ color: "var(--ws-text-3)", fontStyle: "italic" }}>
                            No biography provided yet. Click "Edit" to add one.
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                </div>

                {/* Form Footer Action Buttons (Visible only when in edit mode) */}
                {isEditing && (
                  <div className="profile-card-footer">
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={handleCancelEdit}
                      disabled={updateMutation.isPending}
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      id="save-profile-btn"
                      className="btn-primary btn-save-profile"
                      disabled={updateMutation.isPending}
                    >
                      {updateMutation.isPending ? (
                        <>
                          <span className="profile-spinner" aria-hidden="true" />
                          <span>Saving Changes...</span>
                        </>
                      ) : (
                        "Save Changes"
                      )}
                    </button>
                  </div>
                )}
              </div>
            </div>
          </form>

          {/* ============================================================== */}
          {/* SECTION 3: SKILLS & PROFICIENCIES (US-34 / Issue #161)         */}
          {/* ============================================================== */}
          <div className="profile-skills-card" data-testid="profile-skills-section">
            <div className="profile-skills-header">
              <div className="profile-skills-title-group">
                <h3>
                  <span aria-hidden="true"><Icon name="star" size={14} /></span> Skills & Proficiencies
                </h3>
                <p className="profile-skills-subtitle">
                  Official organizational skill competencies verified by Team Leads and Human Resources.
                </p>
              </div>
              <button
                type="button"
                className="btn-primary"
                onClick={handleAddSkillClick}
                data-testid="propose-new-skill-btn"
                style={{
                  fontSize: "12.5px",
                  padding: "6px 14px",
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "6px",
                }}
              >
                <span>+</span> Add Skill
              </button>
            </div>

            {/* Loading state for skills */}
            {isLoadingSkills && (
              <div style={{ textAlign: "center", padding: "24px 0", color: "var(--ws-text-2)", fontSize: "13.5px" }}>
                Loading skills...
              </div>
            )}

            {/* Error state for skills */}
            {isErrorSkills && (
              <div className="skill-alert-banner skill-alert-error" style={{ margin: "12px 0" }}>
                <span className="skill-alert-icon"><Icon name="risk" size={14} /></span>
                <div className="skill-alert-body">
                  <strong>Unable to load employee skills</strong>
                  <p>{skillsError?.message || "Server error occurred while loading skills."}</p>
                </div>
              </div>
            )}

            {/* Empty state for skills */}
            {!isLoadingSkills && !isErrorSkills && skills.length === 0 && (
              <div
                style={{
                  padding: "24px",
                  textAlign: "center",
                  background: "var(--ws-canvas)",
                  borderRadius: "8px",
                  border: "1px dashed #cbd5e1",
                  color: "var(--ws-text-2)",
                  fontSize: "13.5px",
                }}
                data-testid="no-skills-empty"
              >
                No skills assigned to your profile yet. Click <strong>"+ Add Skill"</strong> above to propose a new skill rating.
              </div>
            )}

            {/* Table of assigned skills */}
            {!isLoadingSkills && !isErrorSkills && skills.length > 0 && (
              <div className="profile-table-container">
                <table className="profile-skills-table" aria-label="Assigned employee skills">
                  <thead>
                    <tr>
                      <th>Skill</th>
                      <th>Category</th>
                      <th>Proficiency</th>
                      <th>Experience</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {skills.map((s) => {
                      const isPending = pendingSkillIds.has(Number(s.skill_id));
                      const profKey = (s.proficiency || "INTERMEDIATE").toUpperCase();
                      const profClass = `proficiency-${profKey.toLowerCase()}`;

                      return (
                        <tr key={s.skill_id} data-testid={`skill-row-${s.skill_id}`}>
                          <td className="skill-name-col">
                            <span className="skill-name-text">{s.name}</span>
                            {isPending && (
                              <span
                                className="skill-pending-chip"
                                title="A proposal for this skill is pending review"
                                data-testid={`pending-chip-${s.skill_id}`}
                              >
                                Pending
                              </span>
                            )}
                          </td>
                          <td>
                            <span className="skill-category-tag">{s.category || "General"}</span>
                          </td>
                          <td>
                            <span className={`skill-proficiency-badge ${profClass}`}>
                              {PROFICIENCY_LABELS[profKey] || profKey}
                            </span>
                          </td>
                          <td>{s.years_of_experience ?? 0} yrs</td>
                          <td className="skill-actions-cell">
                            <div className="skill-row-actions">
                              <button
                                type="button"
                                className="skill-btn-action"
                                onClick={() => handleProposeChange(s)}
                                disabled={isPending}
                                title={
                                  isPending
                                    ? "A proposal for this skill is currently pending review"
                                    : "Propose change"
                                }
                                data-testid={`propose-change-${s.skill_id}`}
                              >
                                Propose change
                              </button>
                              <button
                                type="button"
                                className="skill-btn-action action-danger"
                                onClick={() => handleProposeRemoval(s)}
                                disabled={isPending}
                                title={
                                  isPending
                                    ? "A proposal for this skill is currently pending review"
                                    : "Propose removal"
                                }
                                data-testid={`propose-removal-${s.skill_id}`}
                              >
                                Propose removal
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {/* My Skill Proposals List underneath the skills table (Requirement 4.B) */}
            <MySkillRequestsList
              requests={skillRequests}
              isLoading={isLoadingSkillRequests}
              isError={isErrorSkillRequests}
              error={skillRequestsError}
              onRefresh={refetchSkillRequests}
              onResubmit={handleResubmit}
            />
          </div>

          {/* ============================================================== */}
          {/* SECTION 4: WORKLOAD VISIBILITY CONTROLS (US-35 / D-11)         */}
          {/* ============================================================== */}
          <div className="profile-skills-card" style={{ marginTop: "20px" }} data-testid="profile-workload-visibility-section">
            <div className="profile-skills-header">
              <div className="profile-skills-title-group">
                <h3>
                  <span aria-hidden="true"><Icon name="lock" size={14} /></span> Workload Visibility Preferences
                </h3>
                <p className="profile-skills-subtitle">
                  Control which organizational roles can view your cross-project workload percentage and active allocation metrics. Your own view and emergency system admin oversight remain enabled.
                </p>
              </div>
              <button
                type="button"
                className="btn-primary"
                disabled={visibilityMutation.isPending}
                onClick={() => visibilityMutation.mutate(workloadVis)}
                data-testid="save-workload-visibility-btn"
              >
                {visibilityMutation.isPending ? "Saving..." : "Save Visibility"}
              </button>
            </div>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
                gap: "12px",
                padding: "16px 20px",
              }}
            >
              {[
                { key: "team_lead", label: "Team Lead", desc: "Your active team leads" },
                { key: "pm", label: "Project Manager", desc: "PMs on projects you are staffed on" },
                { key: "hr", label: "HR Manager", desc: "Human Resources directory & capacity checks" },
                { key: "mnc_executive", label: "Senior Management", desc: "MNC executive capacity reporting" },
              ].map((item) => (
                <label
                  key={item.key}
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    gap: "10px",
                    padding: "12px",
                    border: "1px solid var(--ws-border)",
                    borderRadius: "var(--ws-radius-m)",
                    background: "var(--ws-canvas)",
                    cursor: visibilityMutation.isPending ? "not-allowed" : "pointer",
                  }}
                >
                  <input
                    type="checkbox"
                    checked={Boolean(workloadVis[item.key])}
                    disabled={visibilityMutation.isPending}
                    onChange={(e) =>
                      setWorkloadVis((prev) => ({ ...prev, [item.key]: e.target.checked }))
                    }
                    data-testid={`workload-vis-${item.key}`}
                    style={{ marginTop: "3px" }}
                  />
                  <span>
                    <strong style={{ display: "block", fontSize: "13px", color: "var(--ws-text)" }}>
                      {item.label}
                    </strong>
                    <span style={{ fontSize: "12px", color: "var(--ws-text-2)" }}>{item.desc}</span>
                  </span>
                </label>
              ))}
            </div>
          </div>

          {/* Propose Skill Modal (ADD / UPDATE / REMOVE modes) */}
          <ProposeSkillModal
            isOpen={isSkillModalOpen}
            mode={skillModalMode}
            skill={selectedSkillForModal}
            onClose={() => setIsSkillModalOpen(false)}
            onSuccess={handleSkillProposalSuccess}
            onError={handleSkillProposalError}
          />
        </>
      )}
    </section>
  );
}
