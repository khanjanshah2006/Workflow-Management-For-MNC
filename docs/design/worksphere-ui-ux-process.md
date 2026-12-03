# WorkSphere UI/UX Design Process

This note records how the WorkSphere UI/UX moved from an early rough idea to the current Claude Artifact. The prompt examples are documented reconstructions, not exact historical transcripts.

## The actual order

### 1. Initial idea and requirements

The starting idea was a workflow management system for an MNC. The product needed secure sign-in, role-based access, project and task work, leave management, support tickets, client progress, executive reporting and platform administration.

The role list comes from the requirements and application code: Employee, Team Lead, Project Manager, HR Manager, Client, MNC Executive, IT Support, System Administrator and Admin. Admin and System Administrator are both platform administrator roles in the requirements, so they do not automatically need two separate visual dashboards.

### 2. Stitch made the first rough design

Stitch was used first to make a rough visual direction. The exported bundle contained 11 static HTML screens in separate folders:

- Landing Page — Desktop
- Employee Sign-in
- Client Portal Sign-in
- Employee Home
- Team Lead Home
- HR Manager / Leave Policies
- Project Manager / Alpha ERP Modernization
- Client / Project Progress
- MNC Executive / Portfolio
- IT Support / Ticket Queue
- System Administrator / User Accounts

This export was useful as a visual starting point. It showed the overall layout, role-based sidebars, authentication surfaces and main dashboard ideas. It was not a finished application: the files were static HTML, contained placeholder links, and did not include a native Figma file or a working prototype.

The HR and Project Manager files need careful names. Their document titles say Home, but their visible content is a Leave Policies page and a project detail page. This record therefore does not claim that separate generic HR Home or Project Manager Home screens were designed.

### 3. The Figma design came from the Stitch rough design

After the rough Stitch design was made, the user made the Figma design from that rough direction. Figma was the intermediate editable design step. It did not come after the Claude Artifact.

The Figma work was used to organize the visual language, screen layout and reusable design parts before the later Claude refinement. A native Figma file or public Figma link is not currently stored in this repository, so this documentation does not mark the Figma deliverable as present.

### 4. Claude was used to enhance the design

After the Figma design existed, the design was improved through several small prompts to Claude. The prompts focused on making the screens clearer, more consistent and more complete while keeping the confirmed product scope. The reconstructed prompt sequence is in [Reconstructed Claude Prompts](worksphere-reconstructed-prompts.md).

The final result of that refinement is the current Claude Artifact. It is the latest visual result of the design work, but its link or export is not yet stored in this repository. Until that link is added, the repository treats it as an external reference and does not call it a downloadable repository artifact.

## Scope of this design record

The UI/UX work is limited to the main entry and role experiences:

- Landing and sign-in surfaces.
- Employee and client authentication.
- The main role-based dashboard or workspace for each distinct visual reference.
- The shared layout ideas that are visible across those screens.

It does not claim every transition, modal, dropdown, loading state, notification state or placeholder route. A drawer shown inside the IT Support screen is recorded as part of that screen, not as another dashboard. MFA is supported by the product requirements and application routes, but the Stitch export did not contain a separate MFA screen, so no MFA design is claimed here without a verified reference.

## Screen and role boundary

| Product role | Main requirement area | Confirmed visual reference | What this record claims |
| --- | --- | --- | --- |
| Employee | Tasks, profile, leave and support | Employee Home | One Employee home/workspace reference |
| Team Lead | Team tasks, review and leave triage | Team Lead Home | One Team Lead home/workspace reference |
| Project Manager | Projects, milestones and project risk | Alpha ERP Modernization | A PM project detail reference, not a generic PM home |
| HR Manager | Organization and leave policies | Leave Policies | An HR leave-policy reference, not a generic HR home |
| Client | Project progress and deliverables | Client Project Progress | A client project-progress reference, not a separate generic client home |
| MNC Executive | Organization-wide oversight and reports | Executive Portfolio | One executive portfolio reference |
| IT Support | Support ticket triage | Ticket Queue | One queue/detail-state reference |
| System Administrator | Accounts, access, security and backups | User Accounts | One platform administration reference |
| Admin | Platform administration rights | No separate Stitch screen | Covered as a requirements/code role; no extra visual screen is invented |

The requirements still remain the source of truth for what each role can do. This design record only describes the distinct screens that are actually evidenced by the available design material.

## Initial visual direction

The rough Stitch export established a consistent direction that was carried into the later design work:

- Warm off-white canvas with white content surfaces.
- Teal as the main action and active-navigation color.
- Bordered cards and compact role-specific sidebars.
- A shared top header and dashboard shell.
- Instrument Serif for large display and headline text.
- IBM Plex Sans for interface text.
- IBM Plex Mono for IDs, dates, counts and compact metadata.
- Material Symbols Outlined for icons.

These details are taken from the shared HTML configuration in the Stitch export. They are starting tokens for the design, not a claim that every final Claude Artifact value is identical.

## What is still missing from the repository

- The native Figma file or a verified Figma link.
- A verified link or export for the final Claude Artifact.
- A user guide.
- A demo video.

The process documentation is complete enough to explain the design history, but these missing deliverables should stay marked as missing until their actual files or links are added.
