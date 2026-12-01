/* Landing page copy, taken from the design's Landing board. Example people and projects illustrate the product. */

export const FLOW = [
  { n: "1", who: "Priya Menon · Project Manager · Berlin", title: "Plans the milestone and staffs it", body: 'Sets "Ledger cutover" for 18 Dec, adds the Alpha Core Team, and chooses what Acme can see.', ref: "MILESTONE 3 OF 5", time: "2 Nov", card: "Ledger cutover · 23 tasks", status: "Planned", tone: "neutral" },
  { n: "2", who: "Daniel Okafor · Team Lead · Berlin", title: "Assigns with workload in view", body: "Picks Sarah for TASK-1042 because the hint shows 6 open tasks against Mateo's 7.", ref: "TASK-1042", time: "18 Nov", card: "Assigned to Sarah Lin", status: "To do", tone: "neutral" },
  { n: "3", who: "Sarah Lin · Software Engineer · Bengaluru", title: "Works it and submits", body: "Posts progress, flags a blocker with a reason when one appears, and submits three files with a note.", ref: "TASK-1042", time: "3 Dec 14:20 IST", card: '3 files · "Two suspense accounts need a decision"', status: "In review", tone: "review" },
  { n: "4", who: "Daniel Okafor · Team Lead · Berlin", title: "Approves, or returns it with feedback", body: "Approval moves the card to Done and updates Priya's numbers. A rejection carries its reason back to Sarah.", ref: "TASK-1042", time: "4 Dec 15:10 CET", card: "Approved, milestone now 17 of 23", status: "Done", tone: "done" },
];

export const ROLES = [
  { key: "emp", label: "Employee", icon: "person", person: "Sarah Lin", where: "Software Engineer, Bengaluru",
    line: "Opens to her own tasks, ordered by what is due first, with her leave balance and tickets beside them.",
    sees: ["Her tasks, board or list", "Her leave balance and requests", "Her support tickets", "Feedback on rejected work"], not: ["Teammates' tasks", "Anyone's workload numbers", "Project budgets or risk"],
    homeTitle: "My tasks · today", home: [["TASK-1057 Reconcile FY24 opening balances", "Critical · due Fri 11 Dec", "5 of 8"], ["TASK-1046 Tax code mapping, DE", "Returned with feedback", "Resubmit"], ["Annual leave", "9–13 Dec pending", "5 days left"]] },
  { key: "tl", label: "Team Lead", icon: "people", person: "Daniel Okafor", where: "Alpha Core Team, Berlin",
    line: "Opens to his team: what is waiting for review, what is late, and who is out when deadlines land.",
    sees: ["His team's tasks and workload", "Review queue", "Leave requests with deadline clashes", "Coverage matrix"], not: ["Other teams' task detail", "HR records", "System settings"],
    homeTitle: "Alpha Core Team · today", home: [["Waiting for your review", "Oldest sent 3 Dec", "2"], ["Leave request, Sarah Lin", "Clashes with TASK-1057", "1"], ["Overdue", "TASK-1049, Mateo", "2 days"]] },
  { key: "pm", label: "Project Manager", icon: "project", person: "Priya Menon", where: "Alpha ERP Modernization, Berlin",
    line: "Opens to her projects: milestones, staffing, risks, and what the client can see.",
    sees: ["Her projects end to end", "Milestones and status changes", "Tasks rejected repeatedly", "Workload elsewhere as totals"], not: ["Task detail in others' projects", "Individual performance", "HR records"],
    homeTitle: "Risk · Alpha ERP Modernization", home: [["Milestone 3 · Ledger cutover", "Due 18 Dec, 1 blocked", "17 / 23"], ["Rejected twice or more", "TASK-1046, TASK-1033", "2"], ["Visible to Acme", "Milestones, 2 deliverables", "On"]] },
  { key: "hr", label: "HR Manager", icon: "policy", person: "Helen Ross", where: "People Operations, Austin",
    line: "Opens to people and policy: records, departments, teams and leave rules for each country.",
    sees: ["Employee records", "Departments and teams", "Leave policies by region", "Team Lead assignments"], not: ["Task content or reviews", "Project risk", "Audit log"],
    homeTitle: "People · this week", home: [["Leave policy, Germany", "30 days annual, updated 1 Oct", "DE"], ["New starters", "Engineering, Bengaluru", "3"], ["Teams without a lead", "Delivery", "1"]] },
  { key: "ex", label: "MNC Executive", icon: "chart", person: "Rahul Mehta", where: "Executive, Bengaluru",
    line: "Opens to the portfolio: project status across departments and the reports he takes to the board.",
    sees: ["Org-wide dashboards", "Department drill-down", "PDF and CSV reports", "Report history"], not: ["Edit controls of any kind", "Individual task threads", "System settings"],
    homeTitle: "Portfolio · read-only", home: [["Projects active", "Engineering and Delivery", "3 of 8"], ["Milestones at risk", "Alpha, Vendor Portal", "2"], ["Last report", "Q4 status, PDF", "4 Dec"]] },
  { key: "it", label: "IT Support", icon: "ticket", person: "Omar Haddad", where: "IT Support, Bengaluru",
    line: "Opens to the ticket queue with SLA timers, and nothing else in the business.",
    sees: ["Support tickets and SLAs", "Internal notes", "Escalation to admin", "Reporter contact"], not: ["Projects and tasks", "Leave requests", "HR records"],
    homeTitle: "Ticket queue", home: [["TCK-2291 Laptop won't dock", "Sarah Lin · Sev 3", "3h 12m"], ["TCK-2288 VPN drops in Berlin", "Escalated to admin", "Sev 2"], ["Waiting on reporter", "2 tickets", "2"]] },
  { key: "ad", label: "System Admin", icon: "shield", person: "Lena Fischer", where: "Platform, Berlin",
    line: "Opens to the platform: accounts, roles, audit, settings and backups. No business data at all.",
    sees: ["Accounts and roles", "Audit log and alerts", "Time-limited elevated access", "Backups and settings"], not: ["Task or project content", "Leave details", "Client deliverables"],
    homeTitle: "Platform · now", home: [["Security alert", "7 failed sign-ins, one account", "14:58"], ["Elevated access, Omar Haddad", "Ends automatically", "42:17"], ["Last backup", "Nightly, completed", "02:00"]] },
  { key: "cl", label: "Client", icon: "building", person: "Alice Carter", where: "Acme Corp",
    line: "Opens to her one project, showing only what Priya chose to share.",
    sees: ["Progress and milestones", "Deliverables to accept or return", "Exportable progress summary", "The team Priya lists"], not: ["Internal tasks and comments", "Anyone's workload", "Other clients"],
    homeTitle: "Alpha ERP Modernization", home: [["Progress", "Ledger cutover due 18 Dec", "61%"], ["GL mapping workbook v3", "Waiting for your review", "New"], ["Progress summary", "PDF, updated today", "Export"]] },
];

export const LOAD = [
  { team: "Alpha Core Team", v: "17", w: "68%", mine: true },
  { team: "Vendor Portal squad", v: "22", w: "88%" },
  { team: "Payroll DE team", v: "9", w: "36%" },
  { team: "Austin facilities", v: "11", w: "44%" },
];

export const AUDIT = [
  { t: "15:40:02 CET", who: "system", what: "Elevated access for Omar Haddad expired" },
  { t: "15:10:44 CET", who: "d.okafor", what: "Approved TASK-1042 · Alpha ERP Modernization" },
  { t: "14:58:19 CET", who: "system", what: "Alert: 7 failed sign-ins for r.mehta in 4 min" },
  { t: "14:02:07 CET", who: "l.fischer", what: "Granted elevated access to o.haddad for 60 min" },
];

export const SECURITY = [
  { t: "MFA for everyone, required for admins", icon: "key", b: "Authenticator codes with backup codes. Admin sign-in cannot skip it." },
  { t: "Anomaly alerts", icon: "risk", b: "Repeated failed sign-ins, odd hours and bulk exports raise an alert for the admin in real time." },
  { t: "Backups you can see", icon: "report", b: 'Nightly backups with history and a "Run now" button. Every run is logged.' },
];

export const MILESTONES = [
  ["Discovery", "Done", "done"],
  ["Data model", "Done", "done"],
  ["Ledger cutover", "In progress", "active"],
  ["AP and procurement", "Jan", "todo"],
  ["Go-live", "Mar", "todo"],
];

export const PORTAL_TOGGLES = [
  ["Milestones and dates", true],
  ["Deliverables for review", true],
  ["Team names and roles", true],
  ["Internal tasks and comments", false],
];

export const EXEC = [
  { l: "Active projects", v: "3 of 8", c: "1 on hold, 1 planned, 2 completed, 1 cancelled" },
  { l: "Milestones at risk", v: "2", c: "Alpha ERP (blocked on client), Vendor Portal (scope)" },
  { l: "Tasks done this quarter", v: "412", c: "Engineering 287, Delivery 125" },
];
