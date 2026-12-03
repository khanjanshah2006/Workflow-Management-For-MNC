import { apiClient } from "./client.js";

/**
 * Employee directory API (US-04).
 *
 * GET   /api/v1/employees?skip=&limit=&search=&dept_id=&status=   (X-Total-Count header)
 * GET   /api/v1/employees/{id}
 * POST  /api/v1/employees                                         (HR / Admin)
 * PATCH /api/v1/employees/{id}/status  { status: "ACTIVE" | "INACTIVE" }
 */

/**
 * @param {{ skip?: number, limit?: number, search?: string, deptId?: number|string, status?: string }} params
 * @returns {Promise<{ items: Array<Object>, total: number }>}
 */
export async function listEmployees({ skip = 0, limit = 20, search = "", deptId = "", status = "" } = {}) {
  const query = new URLSearchParams({ skip: String(skip), limit: String(limit) });
  if (search && search.trim()) query.set("search", search.trim());
  if (deptId !== "" && deptId !== null && deptId !== undefined) query.set("dept_id", String(deptId));
  if (status) query.set("status", status);

  const result = await apiClient.get(`/api/v1/employees?${query.toString()}`, { includeHeaders: true });
  const items = Array.isArray(result?.data) ? result.data : [];
  const header = result?.headers?.get?.("X-Total-Count");
  const parsed = header !== null && header !== undefined ? parseInt(header, 10) : NaN;
  return { items, total: Number.isNaN(parsed) ? items.length : parsed };
}

/**
 * Count employees matching filters without loading the list (limit=1, reads X-Total-Count).
 * @param {{ deptId?: number|string, status?: string }} params
 * @returns {Promise<number>}
 */
export async function countEmployees({ deptId = "", status = "" } = {}) {
  const { total } = await listEmployees({ skip: 0, limit: 1, deptId, status });
  return total;
}

/** @param {number|string} employeeId */
export async function getEmployee(employeeId) {
  return apiClient.get(`/api/v1/employees/${encodeURIComponent(employeeId)}`);
}

/**
 * @param {{ full_name: string, email: string, designation: string, dept_id?: number, date_of_joining: string, phone?: string }} payload
 */
export async function createEmployee(payload) {
  return apiClient.post("/api/v1/employees", payload);
}

/**
 * @param {number|string} employeeId
 * @param {"ACTIVE"|"INACTIVE"} status
 */
export async function updateEmployeeStatus(employeeId, status) {
  return apiClient.patch(`/api/v1/employees/${encodeURIComponent(employeeId)}/status`, { status });
}

/**
 * HR edit of name, phone, job title and department (G-13). dept_id 0 clears the department.
 * @param {number|string} employeeId
 * @param {{ full_name?: string, phone?: string, designation?: string, dept_id?: number }} patch
 */
export async function updateEmployee(employeeId, patch) {
  return apiClient.patch(`/api/v1/employees/${encodeURIComponent(employeeId)}`, patch);
}

export const employeesApi = { listEmployees, countEmployees, getEmployee, createEmployee, updateEmployeeStatus, updateEmployee };
export default employeesApi;
