"""The contract-test rig: a fake Claude server and fake Power BI MCP servers, wired as the app wires them.

Nothing here ships in the app. The fakes misbehave on purpose, so tests can prove the governance holds.

- `fake_pbi_mcp.py` + `RigGovernance`: small invented tools for the checkpoint limit suite.
- `fake_real_mcp.py` + `companion.powerbi.policy.PowerBIGovernance`: Microsoft's real request shape (T-29).
"""
