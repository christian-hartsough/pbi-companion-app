# 0003. Deployment tiers, one user per machine, and where files live

- **Status:** Accepted
- **Date:** 2026-11-27
- **Deciders:** Project owner
- **Related:** open questions [D-14](../brainstorm/open-questions.md#d-14), [D-15](../brainstorm/open-questions.md#d-15), [D-20](../brainstorm/open-questions.md#d-20), [D-23](../brainstorm/open-questions.md#d-23) · [Brief §17.1](../enterprise/enterprise-readiness-brief.md#171-deployment-tiers) · [Delivery plan §3](../plan/delivery-plan.md#3-future-tier-strict-managed-cloud-pc)

## Context

- **Client-side controls can be defeated.** A user who is a local administrator can modify any desktop app ([brief §3.2](../enterprise/enterprise-readiness-brief.md#32-what-the-client-can-and-cannot-guarantee)). A managed cloud PC moves the app out of the user's reach.
- **Shared hosts don't suit Power BI Desktop.** Desktop is supported on Azure Virtual Desktop and Windows 365. Microsoft community staff also say it isn't designed or supported for several users at once on one machine. Shared hosts also share the local network that Desktop's model engine listens on.
- **Synced folders don't suit PBIP projects.** OneDrive locks files while it syncs, which breaks PBIP saves (confirmed by Microsoft community staff). A multi-file project can open half-synced. Two people's edits can't be merged. And our undo assumes the app is the only thing writing to the files.
- **We evaluated a remote editing service.**
  - .pbix files can't be edited on a server.
  - Editing PBIP files there loses the live engine (no previews, no DAX queries).
  - Editing published models needs XMLA read-write on Premium, Premium Per User or Fabric capacity. A model edited that way can no longer be downloaded as a .pbix, and the edits land on what is often production.
  - One service holding everyone's access concentrates the damage if it is breached.

## Decision

1. **One app, two deployment tiers.**
   - **Standard:** the user's managed Windows 11 device.
   - **Strict (future):** a managed, single-user cloud PC, either Windows 365 or a personal Azure Virtual Desktop host. Users are not administrators. The network allows only the LLM endpoint, the identity provider and the git host. Clipboard and drive sharing back to the user's own device are off.
2. **One user per machine.** Shared multi-session hosts are not supported in any tier. The app will detect them and refuse to start. [Planned; detection method to verify]
3. **PBIP work in progress lives in git** (Azure DevOps or GitHub). Finished .pbix files may live in SharePoint or OneDrive. PBIP folders are not kept in synced folders.
4. **v1 edits local Power BI Desktop models only.** No server-side editing service and no edits to published Service or Fabric models. A git pull-request mode may be revisited later ([D-20](../brainstorm/open-questions.md#d-20)).

## Consequences

**Easier**
- The Strict tier turns client-side controls into hard controls without a separate build.
- Git gives changes that save as one unit, readable diffs and review before merge.

**Harder, and accepted**
- The Strict tier costs a cloud PC per user, sized for Power BI Desktop's memory use.
- Teams that keep PBIP projects in OneDrive must move them to git.
- People who only have shared-host desktops can't use the app until they get a single-user machine.

## Alternatives considered

| Option | Outcome | Why |
|---|---|---|
| Shared multi-session hosts | Rejected | Desktop isn't designed for several users per host, and the local network is shared. |
| PBIP projects in OneDrive or SharePoint sync folders | Rejected | Locks, half-synced projects, no merge, and it breaks single-writer undo. |
| A remote service that edits cloud-stored files | Rejected for v1 | .pbix can't be edited there; PBIP edits lose the live engine; everyone's access sits in one service. |
| Editing published models over XMLA | Rejected for v1 | Production risk, capacity licensing, and no .pbix download afterwards. |
| Laptops only | Rejected as the only option | Leaves the local-administrator weakness without a strong answer. |

## How we will verify it

- **Startup test:** the app refuses to start on a multi-session host.
- **Strict-tier checklist** ([delivery plan §3](../plan/delivery-plan.md#3-future-tier-strict-managed-cloud-pc)): no listening ports, only allowed hosts reachable, clipboard and drive sharing blocked, and a kill-switch drill.
- **User guidance** says PBIP projects go in git, and the app warns when an open project sits in a synced OneDrive or SharePoint folder. [Planned]
