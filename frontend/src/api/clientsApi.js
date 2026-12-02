import { apiClient } from "./client.js";

/** GET /api/v1/clients: client companies (Admin, HR, PM). */
export function listClients() {
  return apiClient.get("/api/v1/clients");
}

/** POST /api/v1/clients: add a client company. */
export function createClient({ company_name, contact_person, email, phone }) {
  return apiClient.post("/api/v1/clients", {
    company_name: company_name.trim(),
    contact_person: contact_person.trim(),
    email: email.trim(),
    ...(phone && phone.trim() ? { phone: phone.trim() } : {}),
  });
}

/** GET /api/v1/project-managers: PMs who can own a project (Admin, PM). */
export function listProjectManagers() {
  return apiClient.get("/api/v1/project-managers");
}

export const clientsApi = { listClients, createClient, listProjectManagers };
export default clientsApi;
