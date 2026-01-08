import sys
import traceback

from fastmcp import FastMCP

from tools import (
    gesetze_full_text_search,
    gesetze_read,
    verwaltungsvorschriften_full_text_search,
)

mcp = FastMCP("gesetze-verwaltungsvorschriften-mcp")


mcp.tool()(gesetze_full_text_search)
mcp.tool()(verwaltungsvorschriften_full_text_search)
mcp.tool()(gesetze_read)


def main() -> None:
    print("[GaV MCP] Starting GAVServer on streamable-http...", file=sys.stderr)
    try:
        mcp.run(transport="streamable-http", host="0.0.0.0", port=8009)
        print("[GaV MCP] Finished", file=sys.stderr)
    except Exception as exc:
        print(f"[GaV MCP] Error {exc}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
    finally:
        print("[GaV MCP] Exiting...", file=sys.stderr)


if __name__ == "__main__":
    main()
