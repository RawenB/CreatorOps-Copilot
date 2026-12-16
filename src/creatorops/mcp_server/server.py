"""MCP server: the chatbot's tools for any MCP client (Claude Desktop, Cursor...). All read-only.

Run (stdio): uv run python -m creatorops.mcp_server.server
"""

from mcp.server.mcpserver import MCPServer

from creatorops.tools import compliance, contracts, policies, sql

mcp = MCPServer("creatorops")


@mcp.tool()
def search_policies(query: str, platform: str | None = None, as_of: str | None = None) -> dict:
    """Search platform policies (Instagram/Meta, TikTok, YouTube), advertising rules (FTC, UK ASA/CAP,
    EU DSA) and the agency's internal procedures.

    platform: "instagram", "tiktok" or "youtube". as_of: "YYYY-MM-DD" for the rules valid at that date.
    """
    return policies.search_policies(query, platform=platform, as_of=as_of)


@mcp.tool()
def compare_policy_versions(topic: str, platform: str | None = None) -> dict:
    """Show what changed between the two latest versions of a policy (e.g. "branded content")."""
    return policies.compare_policy_versions(topic, platform=platform)


@mcp.tool()
def find_clause(clause_type: str, contract_id: str | None = None, query: str | None = None) -> dict:
    """Find a type of clause in the contracts.

    clause_type: exclusivity, non_compete, term_renewal, termination, ip_license, payment,
    governing_law or confidentiality. contract_id: optional, like "C003".
    """
    return contracts.find_clause(clause_type, contract_id=contract_id, query=query)


@mcp.tool()
def explain_schema() -> dict:
    """Tables, columns and join keys of the analytics database."""
    return sql.explain_schema()


@mcp.tool()
def run_sql(query: str) -> dict:
    """Run ONE read-only SQLite SELECT on the analytics database. Call explain_schema first."""
    return sql.run_sql(query)


@mcp.tool()
def check_post_compliance(
    caption: str,
    platform: str,
    is_paid: bool,
    paid_label_on: bool | None = None,
    brand_category: str | None = None,
    age_restricted: bool | None = None,
) -> dict:
    """Check a caption before posting (disclosure, paid label, prohibited categories, age limit).

    is_paid: paid OR gifted. brand_category: e.g. alcohol, tobacco, beauty.
    """
    return compliance.check_post_compliance(
        caption, platform, is_paid, paid_label_on, brand_category, age_restricted
    )


if __name__ == "__main__":
    mcp.run()
