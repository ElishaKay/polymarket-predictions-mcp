import httpx
import json
from typing import Optional, List
from mcp.server.fastmcp import FastMCP
from tabulate import tabulate

mcp = FastMCP(
    name="Polymarket Predictions MCP",
    dependencies=["httpx", "tabulate"]  # Added httpx dependency
)

GAMMA_BASE_URL = "https://gamma-api.polymarket.com"

def format_event(event: dict) -> str:
    """Format a single event with its markets as a table."""
    output = []
    
    # Event details
    output.append(f"## {event.get('title', 'N/A')}")
    output.append("")  # Separator
    output.append(f"Closed: {event.get('closed', 'N/A')} | End Date: {event.get('endDate', 'N/A')} | Volume: {event.get('volume', 'N/A')}")
    output.append("")  # Separator
    output.append(f"{event.get('description', 'N/A')[:100]}...")  # Truncate for brevity
    output.append("")  # Separator
    
    # Markets table
    markets = event.get("markets", [])
    if not markets:
        output.append("No markets available for this event.")
    else:
        market_headers = ["Question", "Options","Closed", "Volume"]
        market_data = []
        for market in markets:
            outcomes = market.get("outcomes", "[]")
            outcome_prices = market.get("outcomePrices", "[]")
            options = dict(zip(json.loads(outcomes), json.loads(outcome_prices)))
            market_data.append([
                market.get("question", "N/A")[:50],  # Truncate for readability
                json.dumps(options),
                str(market.get("closed", "N/A")),
                market.get("volume", "N/A"),
            ])
        output.append("Markets:")
        output.append(tabulate(market_data, headers=market_headers, tablefmt="grid"))
    
    return "\n".join(output)    

def format_markets(data: List[dict]) -> str:
    """Convert JSON list of dictionaries to a text-based table for markets."""
    if not data:
        return "No data available"
    
    headers = ["Question", "Options", "End Date", "Volume", "Closed"]
    table_data = []
    
    for item in data:
        # Handle outcomes and outcome_prices, which may be JSON strings or lists
        outcomes = item.get("outcomes", [])
        outcome_prices = item.get("outcomePrices", [])
        
        # Parse if they are JSON strings
        if isinstance(outcomes, str):
            outcomes = json.loads(outcomes)
        if isinstance(outcome_prices, str):
            outcome_prices = json.loads(outcome_prices)
        
        # Zip outcomes and prices into a formatted string
        options = dict(zip(outcomes, outcome_prices))
        options_str = json.dumps(options)
        
        row = [
            item.get("question", "N/A")[:50],  # Truncate for readability
            options_str,
            item.get("endDate", "N/A"),
            item.get("volume", "N/A"),
            str(item.get("closed", "N/A"))
        ]
        table_data.append(row)
    
    return tabulate(table_data, headers=headers, tablefmt="grid")
    
@mcp.tool()
async def search_events(
    q: str,
    cache: Optional[bool] = False,
    events_status: Optional[str] = None,
    limit_per_type: Optional[int] = 10,
    page: Optional[int] = None,
    events_tag: Optional[List[str]] = None,
    keep_closed_markets: Optional[int] = None,
    sort: Optional[str] = None,
    ascending: Optional[bool] = None,
    search_tags: Optional[bool] = False,
    search_profiles: Optional[bool] = False,
    recurrence: Optional[str] = None,
    exclude_tag_id: Optional[List[int]] = None,
    optimized: Optional[bool] = None
) -> str:
    """
    Search for events on Polymarket using the public search endpoint.

    Args:
        q: Search query string (required)
        cache: Whether to use cached results
        events_status: Filter by event status
        limit_per_type: Number of results per type (default: 10)
        page: Page number for pagination
        events_tag: List of event tags to filter
        keep_closed_markets: Number of closed markets to include
        sort: Field to sort by
        ascending: Sort in ascending order
        search_tags: Include tags in search
        search_profiles: Include profiles in search
        recurrence: Filter by recurrence type
        exclude_tag_id: List of tag IDs to exclude
        optimized: Use optimized search

    Returns:
        Table-formatted string of search results
    """
    params = {
        "q": q,
        "limit_per_type": limit_per_type,
    }
    if cache is not None:
        params["cache"] = str(cache).lower()
    if events_status:
        params["events_status"] = events_status
    if page is not None:
        params["page"] = page
    if events_tag:
        params["events_tag"] = ",".join(events_tag)
    if keep_closed_markets is not None:
        params["keep_closed_markets"] = keep_closed_markets
    if sort:
        params["sort"] = sort
    if ascending is not None:
        params["ascending"] = str(ascending).lower()
    if search_tags is not None:
        params["search_tags"] = str(search_tags).lower()
    if search_profiles is not None:
        params["search_profiles"] = str(search_profiles).lower()
    if recurrence:
        params["recurrence"] = recurrence
    if exclude_tag_id:
        params["exclude_tag_id"] = ",".join(map(str, exclude_tag_id))
    if optimized is not None:
        params["optimized"] = str(optimized).lower()

    async with httpx.AsyncClient() as client:
        response = await client.get(f"{GAMMA_BASE_URL}/public-search", params=params)
        response.raise_for_status()
        out = response.json()
        if not out.get("events"):
            return "No events found."
        return "\n\n".join(format_event(event) for event in out.get("events"))


@mcp.tool()
async def get_events(
    limit: int = 10,
    offset: int = 0,
    order: Optional[str] = "volume,markets.volume",
    ascending: bool = False,
    id: Optional[List[int]] = None,
    slug: Optional[List[str]] = None,
    tag_id: Optional[int] = None,
    closed: Optional[bool] = False
) -> str:
    """
    Fetch a list of events from Polymarket.

    Args:
        limit: Number of events to return (default: 10)
        offset: Offset for pagination (default: 0)
        order: Comma-separated fields to order by
        ascending: Sort in ascending order (default: False)
        id: List of event IDs to filter
        slug: List of event slugs to filter
        tag_id: Tag ID to filter
        closed: Filter for closed events

    Returns:
        Formatted string with event details and markets table
    """
    params = {
        "limit": limit,
        "offset": offset,
        "ascending": str(ascending).lower(),
    }
    if order:
        params["order"] = order
    if id:
        params["id"] = ",".join(map(str, id))
    if slug:
        params["slug"] = ",".join(slug)
    if tag_id is not None:
        params["tag_id"] = tag_id
    if closed is not None:
        params["closed"] = str(closed).lower()

    async with httpx.AsyncClient() as client:
        response = await client.get(f"{GAMMA_BASE_URL}/events", params=params)
        response.raise_for_status()
        events = response.json()
        if not events:
            return "No events found."
        return "\n\n".join(format_event(event) for event in events)


@mcp.tool()
async def get_markets(
    limit: int = 10,
    offset: int = 0,
    order: Optional[str] = "volume",
    ascending: bool = False,
    id: Optional[List[int]] = None,
    slug: Optional[List[str]] = None,
    condition_ids: Optional[List[str]] = None,
    closed: Optional[bool] = False
) -> str:
    """
    Fetch a list of markets from Polymarket.

    Args:
        limit: Number of markets to return (default: 10)
        offset: Offset for pagination (default: 0)
        order: Comma-separated fields to order by
        ascending: Sort in ascending order (default: False)
        id: List of market IDs to filter
        slug: List of market slugs to filter
        condition_ids: List of condition IDs to filter
        closed: Filter for closed markets

    Returns:
        Table-formatted string of the markets list
    """
    params = {
        "limit": limit,
        "offset": offset,
        "ascending": str(ascending).lower(),
    }
    if order:
        params["order"] = order
    if id:
        params["id"] = ",".join(map(str, id))
    if slug:
        params["slug"] = ",".join(slug)
    if condition_ids:
        params["condition_ids"] = ",".join(condition_ids)
    if closed is not None:
        params["closed"] = str(closed).lower()

    async with httpx.AsyncClient() as client:
        response = await client.get(f"{GAMMA_BASE_URL}/markets", params=params)
        response.raise_for_status()
        return format_markets(response.json())



@mcp.prompt()
def analyze_market(market_slug: str) -> str:
    """Prompt template for analyzing a specific market"""
    return f"Analyze the prediction market '{market_slug}' from Polymarket. Fetch details using tools and provide insights on probabilities, volume, and potential outcomes."

if __name__ == "__main__":
    #mcp.run()
    import asyncio
    #print(asyncio.run(get_events()))
    #print(asyncio.run(get_markets()))
    print(asyncio.run(search_events("bnb")))