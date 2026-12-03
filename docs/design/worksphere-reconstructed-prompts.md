# Reconstructed Claude Prompts

These prompts are reconstructed from the design discussion and the current WorkSphere design record. They are not exact historical messages. They are written here to explain the kind of prompting used after the Stitch rough design and after the Figma design was made.

The order is important: Stitch made the first rough HTML direction, the user made the Figma design from it, and Claude was then used to improve that design into the final Claude Artifact.

## Prompt 1 — Set the base clearly

> I have a rough WorkSphere design made first in Stitch, and I made the Figma design from that rough design. Use this as the base. Please improve the design from here. Do not change the story or say that Figma was made after the final artifact.

## Prompt 2 — Keep the product scope focused

> Keep only the main screens we really need: landing and login, employee login, client login, and the main role-based dashboards. Do not make a screen for every small transition, modal, dropdown or placeholder link. If two screens are really the same type of page, keep one clear screen instead of making a duplicate.

## Prompt 3 — Use the real roles and screen names

> Use the roles from the WorkSphere requirements: Employee, Team Lead, Project Manager, HR Manager, Client, MNC Executive, IT Support, System Administrator and Admin. Keep the screens that are actually shown. The HR screen is Leave Policies and the PM screen is Alpha ERP Modernization, so do not rename them as generic home screens unless there is proof that those home screens exist. Admin and System Administrator can share the platform administration direction when there is no separate visual screen.

## Prompt 4 — Make the visual system consistent

> Keep one simple visual system across the screens. Use the warm off-white background, white surfaces, teal main actions, bordered cards, a shared header and role sidebar. Keep Instrument Serif for the large headings, IBM Plex Sans for normal interface text and IBM Plex Mono for IDs, dates, numbers and small metadata. Use the same spacing, card and button rules everywhere so the screens feel like one WorkSphere product.

## Prompt 5 — Improve the login experience

> Improve the landing and sign-in screens so the first step is clear. Keep the employee sign-in and client portal sign-in as separate experiences because they have different users. Make the email, password, reset access and SSO actions easy to understand. Keep MFA only where the real application requires it; do not invent an MFA screen just because it is common in other products.

## Prompt 6 — Improve the role dashboards

> Make each dashboard show what that role needs first. Employee should see tasks, leave and support. Team Lead should see review work, leave decisions and team workload. Project Manager should see project progress, milestones and risk. HR should see people, teams and leave policies. Client should see project progress and deliverables. Executive should see portfolio status and reports. IT Support should see the ticket queue. System Administrator should see users and platform access. Keep the content readable and do not add screens that are not part of this scope.

## Prompt 7 — Check the final artifact against the evidence

> Do a final review against the Stitch references, the Figma design and the WorkSphere requirements. Check the page names, role permissions, typography, colors, spacing, sidebar and header. Remove anything that is only a placeholder or an unsupported extra screen. Keep the final result polished and human, but record anything that cannot be verified. The result should be the final Claude Artifact based on the Figma design, not a new story about how the design was created.

## How to use this record

This file is for documenting the design-development process and making the work understandable later. It should not be presented as a verbatim chat export. If the original Claude messages or the final artifact link become available, they can be added as evidence and these reconstructed prompts can be updated without changing the true chronology.
