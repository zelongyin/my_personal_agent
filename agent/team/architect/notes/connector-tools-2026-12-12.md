# Connector tool definitions: Slack reads and Google Sheets (2026-12-12)

For the back end, which cannot see connector tools from a ~/pa session. Captured by headless runs in `~/life` that held
only ToolSearch, so no connector tool was called for this part. The definitions are a model's verbatim copy of what
ToolSearch loaded (sonnet), not taken from the event stream: trust the parameter names, check anything odd on first use.

## Names

- Google Sheets, six tools: reads `get_spreadsheet`, `get_values`; writes `insert_dimension`, `update_formulas`,
  `update_spreadsheet`, `update_values`. Full names are `mcp__claude_ai_Google_Sheets__<name>`.
- Slack, eighteen tools, twelve of them reads: `slack_get_reactions`, `slack_list_channel_members`, `slack_read_canvas`,
  `slack_read_channel`, `slack_read_file`, `slack_read_thread`, `slack_read_user_profile`, `slack_search_channels`,
  `slack_search_emojis`, `slack_search_public`, `slack_search_public_and_private`, `slack_search_users`. Full names are
  `mcp__claude_ai_Slack__<name>`.

## What one real Slack read showed (shape only, every value masked by code)

- `slack_search_public_and_private` with `after`, `channel_types: "im,mpim"`, `sort: "timestamp"`, `limit: 3`,
  `include_context: false`, no keywords: accepted, returned JSON with two keys, `results` (one string of text, 1,130
  characters for three results) and `pagination_info` (a short string).
- `slack_read_channel` with a `channel_id` from that search and `limit: 3`: JSON with `messages` (one string, 447
  characters) and `pagination_info`.
- So the payload is JSON whose message lists are text inside a string, not arrays of objects: the piece parses text.
  The layout inside those strings is not recorded here. The auto-mode check refused a second read meant to show it, and
  it was not worked around. Learn it from the piece's own first run through `core.connector.read`, whose payload code
  keeps.
- DMs: `channel_types` takes `public_channel`, `private_channel`, `mpim`, `im`; `im,mpim` searches only DMs and group
  DMs. `slack_read_channel` also accepts a user id as `channel_id`. Search takes Slack modifiers in `filters`
  (`from:`, `in:`, `after:`), and `after`/`before` as Unix timestamps.
- Cost of that two-call run on haiku: $0.005.

## Google Sheets: not read

No Sheets call was made, so the result shape is unverified. The two reads map to `spreadsheets.get` and
`spreadsheets.values.get` in Google's REST API, so expect that API's JSON (`sheets[].properties.title` for tab names,
and `range`, `majorDimension`, `values` rows for a range). Ranges are A1 notation with the tab name, `Sheet1!A1:B10`.
A spreadsheet id comes from Drive's `search_files`, as `apps/gdocs` already does for Docs.

## Google Sheets definitions

### mcp__claude_ai_Google_Sheets__get_spreadsheet
Returns the spreadsheet content for the given spreadsheet.
Returns titles, sheet names, grid properties, and other metadata for the given spreadsheet ID. Also returns full grid data if requested.

Corresponds to spreadsheets.get in the REST API:
https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets/get

Schema:
- `spreadsheetId` (string, required): The ID of the spreadsheet to request.
- `includeGridData` (boolean, optional): True if grid data should be returned. Defaults to false.
- `fields` (array of strings, optional): Field masks specifying which properties to return (e.g. `["sheets.properties.sheetId", "sheets.properties.title"]`).
- `commentsIncluded` (boolean, optional): If true, comments will be included in the response. Defaults to false.
- `ranges` (array of strings, optional): The A1 or R1C1 ranges to retrieve from the spreadsheet. If not specified, the entire spreadsheet is returned.

```json
{
  "properties": {
    "commentsIncluded": {
      "description": "Optional. If true, comments will be included in the response. By default, comments are not included.",
      "type": "boolean"
    },
    "fields": {
      "description": "Optional. A field mask to specify which properties to return of the Spreadsheets API, see https://developers.google.com/workspace/sheets/api/guides/field-masks for more on how to use the field masks. IMPORTANT: Use hierarchical paths based on the response JSON structure of the Sheets API. - For example, to get the sheet title and ID, use 'sheets.properties.sheetId' and 'sheets.properties.title' instead of 'title,sheetId'. - Only include the fields you need. - To get tables, use: 'sheets.tables' or 'sheets.properties'. - To get sheet titles and IDs, use: 'sheets.properties.sheetId' and 'sheets.properties.title'.",
      "items": {
        "type": "string"
      },
      "type": "array"
    },
    "includeGridData": {
      "description": "True if grid data should be returned.",
      "type": "boolean"
    },
    "ranges": {
      "description": "Optional. The [A1 notation or R1C1 notation](https://developers.google.com/workspace/sheets/api/guides/concepts) of the ranges to retrieve from the spreadsheet. If not specified, the entire spreadsheet is returned.",
      "items": {
        "type": "string"
      },
      "type": "array"
    },
    "spreadsheetId": {
      "description": "Required. The ID of the spreadsheet to request.",
      "type": "string"
    }
  },
  "required": [
    "spreadsheetId"
  ],
  "type": "object"
}
```

### mcp__claude_ai_Google_Sheets__get_values
Returns a range of values from a spreadsheet.

Corresponds to spreadsheets.values.get in the REST API:
https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/get

Schema:
- `spreadsheetId` (string, required): The ID of the spreadsheet to retrieve data from.
- `range` (string, required): The A1 notation or R1C1 notation of the range to retrieve values from (e.g. `"Sheet1!A1:B10"`).

```json
{
  "properties": {
    "range": {
      "description": "Required. The [A1 notation or R1C1 notation](https://developers.google.com/workspace/sheets/api/concepts) of the range to retrieve values from.",
      "type": "string"
    },
    "spreadsheetId": {
      "description": "Required. The ID of the spreadsheet to retrieve data from.",
      "type": "string"
    }
  },
  "required": [
    "spreadsheetId",
    "range"
  ],
  "type": "object"
}
```

## Slack definitions (six of the twelve reads)

### mcp__claude_ai_Slack__slack_read_channel
Reads messages from a Slack channel in reverse chronological order (newest first). To read DM history, use a user_id as channel_id. Read-only.

Use slack_read_thread with message_ts to read thread replies. Use slack_search_channels to find a channel ID by name. Use slack_search_public to search across channels. If 'channel_not_found', try slack_search_channels first.

```json
{
  "properties": {
    "channel_id": {
      "description": "ID of the Channel, private group, or IM channel to fetch history for. Can also be a user_id to read DM history.",
      "type": "string"
    },
    "cursor": {
      "description": "Paginate through collections of data by setting the cursor parameter to a next_cursor attribute returned by a previous request",
      "type": "string"
    },
    "latest": {
      "description": "End of time range of messages to include in results (timestamp)",
      "type": "string"
    },
    "limit": {
      "description": "Number of messages to return, between 1 and 100. Default value is 100.",
      "type": "integer"
    },
    "oldest": {
      "description": "Start of time range of messages to include in results (timestamp)",
      "type": "string"
    },
    "response_format": {
      "description": "Level of detail: 'detailed' (default, includes reactions + thread info) or 'concise'.",
      "type": "string"
    }
  },
  "required": ["channel_id"],
  "type": "object"
}
```

### mcp__claude_ai_Slack__slack_read_thread
Reads messages from a specific Slack thread (parent message + all replies). Read-only.

Requires channel_id and message_ts of the parent message. Use slack_search_public or slack_read_channel to find these values. Use slack_search_public with "is:thread" to find threads by content. Use slack_send_message with thread_ts to reply to a thread.

```json
{
  "properties": {
    "channel_id": {
      "description": "Channel, private group, or IM channel to fetch thread replies for",
      "type": "string"
    },
    "cursor": {
      "description": "Paginate through collections of data by setting the cursor parameter to a next_cursor attribute returned by a previous request",
      "type": "string"
    },
    "latest": {
      "description": "End of time range of messages to include in results. Slack ts format string (e.g. \"1234567890.123456\").",
      "type": "string"
    },
    "limit": {
      "description": "Number of messages to return, between 1 and 1000. Default value is 100.",
      "type": "integer"
    },
    "message_ts": {
      "description": "Timestamp of the parent message (e.g. \"1234567890.123456\"). Must be a string in Slack ts format with a decimal point.",
      "type": "string"
    },
    "oldest": {
      "description": "Start of time range of messages to include in results. Slack ts format string (e.g. \"1234567890.123456\").",
      "type": "string"
    },
    "response_format": {
      "description": "Level of detail: 'detailed' (default, includes reactions + thread info) or 'concise'.",
      "type": "string"
    }
  },
  "required": ["channel_id", "message_ts"],
  "type": "object"
}
```

### mcp__claude_ai_Slack__slack_search_public_and_private
Searches for messages, files in ALL Slack channels, including public channels, private channels, DMs, and group DMs. Current logged in user's user_id is U03GSJ1CL5P.

---
Split your search query into 3 fields:

1. `keywords` — Lexical terms that must appear in content. Each element should be a single word or "quoted phrase". All AND'd. Use nouns identifying subject matter. People/channels/dates go in filters.

2. `filters` — Slack search modifiers to constrain results. See the `filters` field.

3. `natural_language_query` — User's question in conversational tone. Preserve original phrasing; on follow-ups incorporate prior context. Don't include filter-like content. Pass "" for filter-only queries with no semantic content.

Require at least one of `keywords` or `filters`.
❌ Semantic search is not available for this user.

<examples>
User: What's the latest on Project Unicorn?
> keywords: ["Project", "Unicorn"], natural_language_query: What's the latest on Project Unicorn?

User: What did <@U0123456ABC> talk about last week?
> keywords: [], filters: from:<@U0123456ABC> after:2025-06-12

User: Find the budget spreadsheet shared in <#C024BE7LR>
> keywords: ["\"budget spreadsheet\""], filters: in:<#C024BE7LR>
> natural_language_query: Where is the budget spreadsheet shared in <#C024BE7LR>?
</examples>

Strategy: Decompose complex requests into parallel searches. Use keywords for subject terms, filters for people/channels/dates. If 0 results, broaden by removing filters or simplify [cut]

```json
{
  "properties": {
    "after": {
      "description": "Only messages after this Unix timestamp (inclusive)",
      "type": "string"
    },
    "before": {
      "description": "Only messages before this Unix timestamp (inclusive)",
      "type": "string"
    },
    "channel_types": {
      "description": "Comma-separated list of channel types to include in the search. Defaults to 'public_channel,private_channel,mpim,im' (all channel types including private channels, group DMs, and DMs). Mix and match channel types by providing a comma-separated list of any combination of `public_channel`, `private_channel`, `mpim`, `im`. To search only DMs and group DMs, pass `im,mpim` here instead of adding an `is:dm` filter; you don't need both.",
      "type": "string"
    },
    "content_types": {
      "description": "Content types to include, a comma-separated list of any combination of messages, files. Here's more info about the content types: messages: Slack messages from channels accessible to the acting user\nfiles: Files of all types accessible to the acting user\n",
      "type": "string"
    },
    "context_channel_id": {
      "description": "Context channel ID to support boosting the search results for a channel when applicable",
      "type": "string"
    },
    "cursor": {
      "description": "The cursor returned by the API. Omit this parameter for the first request, and use this to get the next page of results",
      "type": "string"
    },
    "filters": {
      "description": "Slack search modifiers (e.g., 'from:<@U123> in:<#C456> after:2025-01-01'). Use for people, channels, dates, and content type constraints.\nModifiers:\n  in:<#C123456> | in:@username | from:<@U123456> | from:username | with:<@U123456> | creator:@user\n  has:pin | has:link | has:file | has:reaction | has::emoji: (anyone's reaction) | hasmy::emoji: (your reaction) | is:thread | is:saved | is:todos (to-dos) | is:dm\n  before:YYYY-MM-DD | after:YYYY-MM-DD | on:YYYY-MM-DD | during:month\n  Same modifier repeated = OR (except with/has = AND).",
      "type": "string"
    },
    "include_bots": {
      "description": "Include bot messages (default: false)",
      "type": "boolean"
    },
    "include_context": {
      "description": "Include surrounding context messages for each result (default: true). Ignored when response_format is 'concise', which never shows context. Set to false to reduce response size.",
      "type": "boolean"
    },
    "keywords": {
      "description": "Array of lexical search terms. Each element MUST be a single word (no spaces) OR an exact phrase in quotes. All elements are AND'd (every element must match). Use the author test: only include words the author would naturally write.",
      "items": {"type": "string"},
      "type": "array"
    },
    "limit": {
      "description": "Number of results to return, up to a max of 20. Defaults to 20.",
      "type": "integer"
    },
    "max_context_length": {
      "description": "Max character length for each context message. Longer messages are truncated.",
      "type": "integer"
    },
    "natural_language_query": {
      "description": "The user's question restated in conversational tone. Used for semantic reranking. Do not include filter-like content (people, channels, dates) — those belong in filters. Pass an empty string when the query is purely structural (only filters, no semantic question).",
      "type": "string"
    },
    "only_my_channels": {
      "description": "Limit results to channels the user is a member of. Set to true when the user asks to search only their own or joined channels. Default: false.",
      "type": "boolean"
    },
    "response_format": {
      "description": "Level of detail (default: 'detailed'). Options: 'detailed', 'concise'",
      "enum": ["detailed", "concise"],
      "type": "string"
    },
    "sort": {
      "description": "Sort order: 'score' (relevance, default) or 'timestamp' (newest first unless sort_dir is 'asc').",
      "enum": ["score", "timestamp"],
      "type": "string"
    },
    "sort_dir": {
      "description": "Sort direction (default: 'desc'). Options: 'asc', 'desc'",
      "enum": ["asc", "desc"],
      "type": "string"
    }
  },
  "required": [],
  "type": "object"
}
```

### mcp__claude_ai_Slack__slack_search_channels
Search for Slack channels by name or description. Returns channel names, IDs, topics, purposes, and archive status.

Keyword tips: use terms matching channel names/descriptions (e.g., "engineering", "\"project alpha\""). Names are typically lowercase with hyphens.

Use slack_read_channel to read messages from a known channel. Use slack_search_public to search message content across channels.
---
Split your search query into 2 fields:

1. `keywords` — Lexical terms that must appear in the channel's name or attributes. Each element should be a single word or "quoted phrase". All AND'd.

2. `natural_language_query` — User's question in conversational tone for semantic re-ranking. Preserve original phrasing; on follow-ups incorporate prior context.

Require `natural_language_query` + `keywords`.

❌ Semantic search is not available for this user.

Strategy: Use keywords for subject terms. If 0 results, broaden by simplifying keywords.
---

```json
{
  "properties": {
    "channel_types": {
      "description": "Comma-separated list of channel types to include in the search. Defaults to public_channel. Mix and match channel types by providing a comma-separated list of any combination of public_channel, private_channel. Example: public_channel,private_channel; Second Example: public_channel",
      "type": "string"
    },
    "cursor": {
      "description": "The cursor returned by the API. Omit this parameter for the first request, and use this to get the next page of results",
      "type": "string"
    },
    "include_archived": {
      "description": "Include archived channels in the search results",
      "type": "boolean"
    },
    "keywords": {
      "description": "Array of lexical search terms. Each element MUST be a single word (no spaces) OR an exact phrase in quotes. All elements are AND'd (every element must match). Use the author test: only include words the author would naturally write.",
      "items": {"type": "string"},
      "type": "array"
    },
    "limit": {
      "description": "Number of results to return, up to a max of 20. Defaults to 20.",
      "type": "integer"
    },
    "natural_language_query": {
      "description": "The user's question restated in conversational tone. Used for semantic reranking. Do not include filter-like content (people, channels, dates) — those belong in filters. Pass an empty string when the query is purely structural (only filters, no semantic question).",
      "type": "string"
    },
    "response_format": {
      "description": "Level of detail (default: 'detailed'). Options: 'detailed', 'concise'",
      "enum": ["detailed", "concise"],
      "type": "string"
    }
  },
  "required": [],
  "type": "object"
}
```

### mcp__claude_ai_Slack__slack_search_users
Search for Slack users by name, email, or profile attributes (department, role, title).
Current logged in user's Slack user_id is U03GSJ1CL5P.

Keyword tips: full names ("\"John Smith\""), partial names ("John"), emails ("john@company.com"), departments/roles ("engineering"). Combine terms as separate keywords (["John", "engineering"]); prefix with - to exclude (["engineering", "-intern"]).

Use slack_read_user_profile for detailed info on a known user ID. Use slack_search_public with from: filter to find messages by a user.
---
Split your search query into 2 fields:

1. `keywords` — Lexical terms that must appear in the user's name or attributes. Each element should be a single word or "quoted phrase". All AND'd.

2. `natural_language_query` — User's question in conversational tone for semantic re-ranking. Preserve original phrasing; on follow-ups incorporate prior context.

Require `natural_language_query` + `keywords`.

❌ Semantic search is not available for this user.

Strategy: Use keywords for subject terms. If 0 results, broaden by simplifying keywords.
---

```json
{
  "properties": {
    "cursor": {
      "description": "The cursor returned by the API. Omit this parameter for the first request, and use this to get the next page of results",
      "type": "string"
    },
    "keywords": {
      "description": "Array of lexical search terms. Each element MUST be a single word (no spaces) OR an exact phrase in quotes. All elements are AND'd (every element must match). Use the author test: only include words the author would naturally write.",
      "items": {"type": "string"},
      "type": "array"
    },
    "limit": {
      "description": "Number of results to return, up to a max of 20. Defaults to 20.",
      "type": "integer"
    },
    "natural_language_query": {
      "description": "The user's question restated in conversational tone. Used for semantic reranking. Do not include filter-like content (people, channels, dates) — those belong in filters. Pass an empty string when the query is purely structural (only filters, no semantic question).",
      "type": "string"
    },
    "response_format": {
      "description": "Level of detail (default: 'detailed'). Options: 'detailed', 'concise'",
      "enum": ["detailed", "concise"],
      "type": "string"
    }
  },
  "required": [],
  "type": "object"
}
```

### mcp__claude_ai_Slack__slack_read_user_profile
Retrieves detailed profile information for a Slack user: contact info, status, timezone, organization, and role. Read-only. Defaults to current user if user_id not provided.

Use slack_search_users to find a user ID by name or email.

```json
{
  "properties": {
    "include_locale": {
      "description": "Include user's locale information. Default: false",
      "type": "boolean"
    },
    "response_format": {
      "description": "Level of detail in response. 'detailed' includes all fields, 'concise' shows essential info. Default: detailed'",
      "enum": ["detailed", "concise"],
      "type": "string"
    },
    "user_id": {
      "description": "Slack user ID to look up (e.g., 'U0ABC12345'). Defaults to current user if not provided",
      "type": "string"
    }
  },
  "required": [],
  "type": "object"
}
```
