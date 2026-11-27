# Open WebUI vs. our native desktop app

- **Status:** v1.0
- **Date:** 2026-11-27
- **Related:** [ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md) (native desktop app) · [ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md) (tiers and file storage) · [Decision log](../decisions.md) rows 10 and 15 · [D-19](../brainstorm/open-questions.md#d-19)

## 1. The short version

- **Open WebUI** is a shared chat website that a company runs on a server. Many people use one installation through their browsers.
- **Our native desktop app** ("Option B" in early discussions) runs in its own Windows window. Each person runs their own copy next to Power BI Desktop, and it edits the model they have open.
- **They solve different problems.** Open WebUI is a good general-purpose company chat portal. The native desktop app is a governed workbench for building Power BI models and reports.
- **Decision:** we build the native desktop app ([ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md)). Until it ships, Open WebUI with Microsoft's Power BI MCP server is acceptable as a personal experiment, but only if the checklist in [section 5](#5-using-open-webui-today-interim-guidance) is followed.

## 2. What each one is

| | Open WebUI | Native desktop app (ours) |
|---|---|---|
| What it is | An open-source, ChatGPT-style chat website | A purpose-built Windows app for Power BI modeling |
| Who maintains it | The Open WebUI project | Us |
| Where it runs | On a server (often Docker), or on someone's PC | On each user's Windows device, or their single-user cloud PC |
| How people use it | A browser tab | A native app window |
| Users per installation | Many | One |
| How it reaches Power BI | Through MCP servers. Native MCP support is HTTP-only, so Microsoft's local modeling server needs a bridge. | Runs Microsoft's modeling MCP server as a local child process connected to the user's open Power BI Desktop |
| How it reaches AI models | Admins connect as many model providers as they like | Exactly one endpoint, locked by policy if required ([ADR-0001](../adr/0001-single-llm-endpoint-no-fallback.md)) |
| SharePoint and OneDrive | A file picker that attaches copies of documents to a chat | Not used for PBIP projects; projects live in git ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)) |
| License | Open WebUI license: free for internal use with its branding intact; rebranding needs an enterprise license | Our own (MIT) |

## 3. Side-by-side

| Area | Open WebUI with Microsoft's MCP server | Native desktop app |
|---|---|---|
| **Reaching each person's Power BI Desktop** | Only if every user runs their own Open WebUI and bridge on their PC. A shared server can't reach anyone's Desktop. | Built in: the app runs next to Desktop. |
| **Live engine** (DAX checked as you work, previews) | Only when the MCP server is connected to an open Desktop | Always; Preview, Compare and Variables included |
| **Editing PBIP projects** | Semantic model only, through a local folder | Semantic model, plus report pages through Studio |
| **Approval before each change** | Depends on version and settings (a recent release appears to add approvals) | Enforced in code for every write |
| **Undo** | None in the tool; git or SharePoint version history only | Snapshot before every write, one-click undo with drift checks |
| **Company standards** | Not checked | Checked; violating writes are blocked |
| **What data reaches the AI** | Whatever the tools return, including query results | Egress tiers: metadata by default, data only if policy allows |
| **AI endpoint control** | A configuration choice on a platform built for many models | One endpoint, no fallback, locked by policy |
| **Network exposure** | A web server: a shared one, or one on each user's PC | No server and no listening port |
| **Isolation between users** | Shared installation; chat histories (with model details) stored on the server | One user per machine; local stores only |
| **Audit trail** | Chat history | Paired decision and outcome events, policy hashes, Windows Event Log |
| **Workbench** (Workshop, model map, Health, Relationship builder) | None; chat only | Yes |
| **Time to first use** | Today | After the build ([delivery plan](../plan/delivery-plan.md)) |
| **Ongoing upkeep** | Upgrades on their release schedule, and our rules on top | Ours: code, packaging, signing, updates |
| **General chat, documents, other tools** | Strong: document chat, many integrations | Not its job |

## 4. Pros and cons

### Open WebUI

| Pros | Cons for this job |
|---|---|
| Exists today, free to start, quick to set up | A shared server can't reach anyone's local Power BI Desktop. Running one per user brings back a local web server, the thing [ADR-0002](../adr/0002-ui-architecture-python-core-webview2.md) removes. |
| A large, active open-source community | Our safety rules would be plugins or settings inside someone else's codebase, exposed to their release changes |
| General-purpose: chat, documents, many tools and models, which makes it a good company AI portal | Chat only: no Workshop, model map or Health view |
| Native MCP support, so it works with Microsoft's Power BI MCP servers | No snapshots, undo, standards checks or egress tiers |
| Accounts and groups, managed centrally | Built to connect many models, so "one endpoint" is a setting, not a guarantee |
| Nothing to install for users when deployed centrally | Chat histories containing model details sit on the shared server |
| | Its license requires keeping its branding unless you buy an enterprise license |

### Native desktop app

| Pros | Cons |
|---|---|
| Purpose-built for Power BI: live engine, Workshop, Health, standards, Studio | It has to be built; nothing exists until it ships |
| Safety enforced in our code: approvals, snapshots, undo, audit, egress tiers | We maintain it: two languages, packaging, signing, updates |
| One locked endpoint with no fallback | Windows only, and it needs an install (or a cloud PC) |
| No server and no port; one user per machine; runs on a laptop or a cloud PC | Single purpose: not a general chat portal |
| We control the roadmap and release cadence | |

Both depend on Microsoft's Power BI Modeling MCP server, generally available since version 1.0.0 (2026-09-25, per its changelog, read 2026-11-27).

## 5. Using Open WebUI today: interim guidance

For anyone using Open WebUI with Microsoft's Power BI Modeling MCP server before our app ships.

**Do**
1. **Branch in git.** Clone the repo and work on your own branch. Don't download from SharePoint and copy back, or there will be two sources of truth.
2. **Open the project in Power BI Desktop, and connect the MCP server to Desktop live,** so DAX is checked as you go.
3. **Use a company-approved AI model only.** Your model's metadata, and real data if you run DAX queries, go to whatever model Open WebUI uses.
4. **Run Open WebUI on your own PC,** not a shared server, so chat histories with model details stay with you.
5. **Turn on tool approvals** if your version has them, at least for anything that writes.
6. **Review the changes in Desktop, then save.**
7. **Merge through a pull request** that someone else reviews. That review is your approval gate and your undo.

**Don't**
- Point the MCP server at a OneDrive or SharePoint sync folder.
- Use a personal API key or an unapproved AI service with company models.
- Run it on a shared Open WebUI server against our files.
- Run DAX queries over sensitive data unless sending that data to the model is approved.
- Edit production files or published Service models.

**Still missing, even when done right:** standards checks, the Health view, snapshots between steps, limits on what data is sent, an audit trail, and report-page editing (Microsoft's server edits the semantic model only). That gap is what the native desktop app is for.

## 6. When to use which

| Situation | Use |
|---|---|
| General questions and document chat across the company | Open WebUI, or any approved company chat portal |
| Quick questions about models already published to the Power BI Service | Microsoft's hosted Power BI MCP server in an approved AI host |
| Experiments before our app ships | Open WebUI and the modeling MCP server, following section 5 |
| Editing semantic models and reports with governance | The native desktop app |

They can coexist. A later idea, not yet planned: offer our governed tools as an MCP server, so tools like Open WebUI get the same safety rules ([idea parking lot](../brainstorm/open-questions.md#idea-parking-lot)).

## Sources

- [Open WebUI: MCP](https://docs.openwebui.com/features/extensibility/mcp.md)
- [Open WebUI: OneDrive and SharePoint](https://docs.openwebui.com/tutorials/integrations/onedrive-sharepoint)
- [Open WebUI: license](https://docs.openwebui.com/license/)
- [Open WebUI: enterprise](https://docs.openwebui.com/enterprise)
- [Open WebUI v0.11.1 release post](https://openwebui.com/blog/v0-11-1-the-model-learns-to-stop-and-ask)
- [Microsoft Power BI Modeling MCP server](https://github.com/microsoft/powerbi-modeling-mcp)
- [Power BI MCP servers overview](https://learn.microsoft.com/en-us/power-BI/developer/mcp/mcp-servers-overview)
- [Power BI Desktop projects overview](https://learn.microsoft.com/power-bi/developer/projects/projects-overview)
- [Community thread: PBIP and OneDrive locking](https://community.fabric.microsoft.com/t5/Developer/Share-your-thoughts-on-Power-BI-Project-files-PBIP-and-Fabric/m-p/4069105)
