import React, { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createDepartment } from "../../../api/teamApi.js";

/**
 * Small "+ New department" form for HR and Admin on Department Teams.
 * Departments used to be creatable only through the API.
 * @param {{ onCreated?: (dept: object) => void, startOpen?: boolean }} props
 */
export default function NewDepartmentForm({ onCreated, startOpen = false }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(startOpen);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");

  const mutation = useMutation({
    mutationFn: createDepartment,
    onSuccess: async (dept) => {
      await queryClient.invalidateQueries({ queryKey: ["departments"] });
      setName("");
      setDescription("");
      setError("");
      setOpen(false);
      onCreated?.(dept);
    },
    onError: (err) => setError(err?.message || "The department wasn't created. Try again."),
  });

  if (!open) {
    return (
      <button type="button" className="dt-new-dept-toggle" onClick={() => setOpen(true)}>
        + New department
      </button>
    );
  }

  const submit = (e) => {
    e.preventDefault();
    if (name.trim().length < 2) {
      setError("Enter a department name (at least 2 characters).");
      return;
    }
    mutation.mutate({ name, description });
  };

  return (
    <form className="dt-new-dept-form" onSubmit={submit} aria-label="New department">
      <label>
        <span>Department name</span>
        <input value={name} maxLength={100} onChange={(e) => setName(e.target.value)} disabled={mutation.isPending} autoFocus />
      </label>
      <label>
        <span>Description <em>(optional)</em></span>
        <textarea value={description} maxLength={500} rows={2} onChange={(e) => setDescription(e.target.value)} disabled={mutation.isPending} />
      </label>
      {error && <p className="dt-new-dept-error" role="alert">{error}</p>}
      <div className="dt-new-dept-actions">
        <button type="button" className="dt-btn-cancel" onClick={() => setOpen(false)} disabled={mutation.isPending}>
          Cancel
        </button>
        <button type="submit" className="dt-btn-primary" disabled={mutation.isPending}>
          {mutation.isPending ? "Creating…" : "Create department"}
        </button>
      </div>
    </form>
  );
}
