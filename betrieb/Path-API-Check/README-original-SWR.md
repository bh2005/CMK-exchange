# Path API Check for Checkmk

Path API Check is a Checkmk add-on for monitoring values returned by HTTP APIs.
It uses a Checkmk special agent to fetch one or more API endpoints and an
agent-based check to evaluate selected values from the returned JSON document.

The add-on is intended for practical API monitoring: health endpoints, counters,
queue sizes, license information, status fields, feature flags, or any other
small JSON response where one or more fields should become Checkmk service
states and metrics.

The current implemented check type is **JSONPath**. Some internal names still
refer to the more general "Path Check" concept, and there are placeholders for
XML/XPath in parts of the code, but the active user-facing service rule and
agent-based check in this package are for JSONPath.

## What You Can Monitor

Typical use cases:

- A health endpoint returns `{"status": "ok"}` and the service should become
  `CRIT` when the status is not `ok`.
- An API returns `{"queue": {"jobs": 42}}` and Checkmk should create a metric
  with WARN/CRIT levels.
- A response contains a list, and the check should count how many elements are
  present.
- A string can have several known states, for example `ready`, `degraded`, or
  `failed`, and each state should map directly to `OK`, `WARN`, or `CRIT`.
- A numeric API value should be converted before evaluation, for example bytes
  to MiB or seconds to minutes.

## Main Features

- Fetch JSON data from HTTP or HTTPS endpoints.
- Configure multiple endpoints in one Checkmk special agent rule.
- Create one Checkmk service per configured service name.
- Use Checkmk host macros such as `$HOSTNAME$` in URLs.
- Support `GET` and `POST` requests.
- Support no authentication, Basic authentication, and Bearer token
  authentication.
- Evaluate one or more JSONPath elements per service.
- Check string values by regular expression.
- Map alternative string patterns directly to `OK`, `WARN`, and `CRIT`.
- Convert values to `integer`, `float`, or `count`.
- Optionally apply calculations to numeric values.
- Optionally create Checkmk metrics for numeric values.
- Optionally configure lower and upper WARN/CRIT levels.
- Configure numeric rendering with Checkmk render functions or a custom
  printf-style format, for example `render.percent` or `%.1f ms`.

## Installation

Install the package files below the Checkmk site-local plugin path:

```text
local/lib/python3/cmk_addons/plugins/path_api_check/
```

The package contains rulesets, server-side call integration, the special agent,
and the agent-based JSONPath check. After installation or changes to rules,
run service discovery for the affected hosts.

Depending on how the files were deployed, you may also need to reload or
restart the Checkmk site components so that new rulesets and checks are loaded
by the web interface and monitoring core.

## Configuration Overview

Configuration is split into two parts:

1. The **Path Check special agent** fetches API data and creates the raw
   monitoring section.
2. The **JsonPath Check service rule** tells Checkmk which fields from the JSON
   response should be evaluated and how the result should be interpreted.

This separation is important: the special agent knows where to fetch the data,
while the service rule knows what the data means.

## Step 1: Configure the Special Agent

Open the Checkmk setup rule:

```text
Setup > Agents > VM, Cloud, Container > Special agents > Path Check
```

Create a rule for the host that should fetch the API data.

### Authentication

Authentication is configured once at rule level and applies to the configured
services in that special agent rule.

Available modes:

- **None**: no authentication header or credentials are sent.
- **Basic**: sends HTTP Basic authentication using username and password.
- **Bearer Token**: sends an `Authorization: Bearer ...` header.

Passwords and tokens are handled through Checkmk password fields and are passed
to the special agent as password-store references.

### Services

Each entry in **Services** describes one endpoint configuration. A service entry
contains:

- **Check Type**: currently `Json-Path`.
- **Service name**:
  - **Prefix**: either automatically add the `JsonPath` prefix or use no prefix.
  - **Names**: one or more service names. If multiple names are configured for
    one endpoint, the same response is written once per service item name.
- **URL**: the endpoint to fetch. HTTP and HTTPS are supported.
- **Request Type**: `GET` or `POST`.

URLs support Checkmk macros. For example:

```text
https://$HOSTNAME$/api/health
```

With automatic prefixing enabled, a service name `Health` becomes the discovered
service item:

```text
JsonPath Health
```

### HTTP Behavior

The special agent fetches the endpoint with a timeout of 10 seconds. For JSON
checks it sends JSON-oriented `Accept` and `Content-Type` headers.

Certificate validation is currently disabled by default in the special agent
implementation. This makes monitoring easier for internal endpoints with
self-signed certificates or host name mismatches, but it also means TLS
certificates are not verified by default.

## Step 2: Discover the Service

After the special agent rule has been created, run service discovery on the
host. Each configured service name appears as a Checkmk service item.

Examples:

```text
JsonPath Health
JsonPath Queue
JsonPath License
```

At this point the service exists, but it still needs a **JsonPath Check** rule
that defines what to evaluate.

## Step 3: Configure the JsonPath Check Rule

Open the Checkmk service monitoring rule:

```text
Setup > Services > Service monitoring rules > JsonPath Check
```

Create a rule matching the discovered service item. A rule contains one or more
**JsonPath Elements**. Each element extracts and evaluates one value from the
JSON response.

An element has:

- **Label name**: display label in the check output.
- **JsonPath expression**: path to the value inside the JSON document.
- **Return value type**: how the extracted value should be interpreted.

One service rule can contain multiple elements. This is useful when one API
response contains several related values, for example `message_count` and
`failure_count`.

## JSONPath Syntax

The built-in JSONPath evaluator supports a deliberately small and predictable
subset:

- Root marker `$`
- Dot notation for object keys
- Bracket notation for object keys
- Numeric list indexes

Examples:

```text
$.status
$.queue.jobs
$.items[0].id
$['message_count']
$['items'][1]['state']
```

The evaluator does not implement the full JSONPath specification. Filters,
wildcards, recursive descent, slices, and complex expressions are not supported.
Use direct paths to concrete values.

## Return Value Types

### String

Use **String** when the selected JSON value should be treated as text.

Without a comparison, the value is shown as `OK`.

With **Comparison** enabled, configure:

- **Matching string (regex)**: regular expression expected to match the value.
- **Status on match**: service state when the regex matches.
- **Status on not-match**: service state when the regex does not match.

Example JSON:

```json
{
  "status": "UP"
}
```

Rule element:

```text
Label name: Status
JsonPath expression: $.status
Return value type: String
Comparison:
  Matching string: ^UP$
  Status on match: OK
  Status on not-match: CRIT
```

Result when the API returns `UP`:

```text
Status: 'UP'
```

Result when the API returns `DOWN`:

```text
Status: 'DOWN' (does not match regex '^UP$')
```

### String Alternative

Use **String (alternative)** when different regex patterns should map directly
to different Checkmk states.

The comparison options are grouped under **Comparison**:

- **Matching string OK (regex)**
- **Matching string WARN (regex)**
- **Matching string CRIT (regex)**

The match order is:

```text
OK -> WARN -> CRIT
```

The first matching pattern wins. Disabled or empty patterns are ignored. If no
pattern matches, the result remains `OK` and the value is displayed.

Example JSON:

```json
{
  "state": "degraded"
}
```

Rule element:

```text
Label name: State
JsonPath expression: $.state
Return value type: String (alternative)
Comparison:
  OK regex: ^ready$
  WARN regex: ^degraded$
  CRIT regex: ^failed$
```

Result:

```text
State: 'degraded' (matched WARN)
```

This mode is useful for APIs that already expose semantic states.

### Integer

Use **Integer** when the selected value should be converted to an integer.

Options:

- **Calculation**: optional expression using the variable `value`.
- **Render format**: printf-style output format, default `%.0f`.
- **Metric id**: optional Checkmk metric name.
- **Levels lower**: optional lower WARN/CRIT thresholds.
- **Levels upper**: optional upper WARN/CRIT thresholds.

Example JSON:

```json
{
  "message_count": 3
}
```

Rule element:

```text
Label name: Messages
JsonPath expression: $['message_count']
Return value type: Integer
Metric id: message_count
Levels upper: WARN 10, CRIT 20
Render format: %.0f
```

### Float

Use **Float** when the selected value should be converted to a floating-point
number.

Options are the same as for Integer, but the default render format is `%.1f`.

Example JSON:

```json
{
  "latency_seconds": 0.184
}
```

Rule element:

```text
Label name: Latency
JsonPath expression: $.latency_seconds
Return value type: Float
Calculation: value * 1000
Metric id: latency_ms
Levels upper: WARN 250.0, CRIT 500.0
Render format: %.1f ms
```

The calculation is applied after the value was converted to a number and before
levels are checked.

### Count Elements

Use **Count Elements** when the selected JSON value is a list or another value
whose length should be monitored.

Example JSON:

```json
{
  "jobs": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
```

Rule element:

```text
Label name: Jobs
JsonPath expression: $.jobs
Return value type: Count Elements
Metric id: jobs
Levels upper: WARN 10, CRIT 20
Render format: %.0f
```

The check evaluates `len(value)` for the selected JSON value.

## Numeric Calculations

For `Integer`, `Float`, and `Count Elements`, you can configure a calculation.
The expression may use:

- the variable `value`
- numbers
- parentheses
- arithmetic operators `+`, `-`, `*`, `/`

Examples:

```text
value / 1024 / 1024
value * 1000
(value - 32) * 5 / 9
```

The expression is validated before evaluation and executed without Python
builtins. It is intended for simple arithmetic conversions, not for complex
logic.

## Numeric Rendering

For `Integer`, `Float`, and `Count Elements`, the rendered output can be
configured with **Render function**. Rendering only affects the displayed value
in the check output. Calculations, levels, and metrics still use the numeric
value after optional calculation.

The available render choices are:

- **render.date**: interprets the value as Unix time in seconds and displays a
  date.
- **render.timespan**: interprets the value as seconds and displays a duration.
- **render.disksize**: interprets the value as bytes and displays a disk-size
  value.
- **render.filesize**: interprets the value as bytes and displays a precise file
  size.
- **render.bytes**: interprets the value as bytes and displays a generic size
  using binary units.
- **render.iobandwidth**: interprets the value as bytes per second and displays
  an IO data rate.
- **render.percent**: interprets the value as an actual percentage number. Use
  `50` for fifty percent, not `0.5`.
- **render format only**: uses a custom printf-style numeric format such as
  `%.0f`, `%.1f ms`, or `%.2f requests/s`.

Prefer the Checkmk render functions when the value has a standard unit. This
keeps the output consistent with other Checkmk checks. Use **render format
only** for custom units or labels that are not covered by the built-in render
functions.

## Metrics and Levels

For numeric value types you can optionally create Checkmk metrics.

Metric IDs must match:

```text
^[a-z_][a-z0-9_]*$
```

Valid examples:

```text
queue_jobs
latency_ms
failure_count
```

Invalid examples:

```text
QueueJobs
latency-ms
1st_value
```

Upper levels are useful for values where high is bad, such as queue length,
latency, or error count.

Lower levels are useful for values where low is bad, such as available workers,
remaining licenses, or free slots.

If no levels are configured, the numeric value is displayed and the metric is
created if a metric ID is set, but no WARN/CRIT threshold is applied.

## Complete Examples

### Health Status

API response:

```json
{
  "status": "ok"
}
```

Special agent service:

```text
Name: Health
URL: https://api.example.org/health
Request Type: GET
```

JsonPath Check rule:

```text
Element:
  Label name: Status
  JsonPath expression: $.status
  Return value type: String
  Comparison:
    Matching string: ^ok$
    Status on match: OK
    Status on not-match: CRIT
```

### Queue Counters

API response:

```json
{
  "message_count": 4,
  "failure_count": 1
}
```

JsonPath Check rule with two elements:

```text
Element 1:
  Label name: Messages
  JsonPath expression: $['message_count']
  Return value type: Integer
  Metric id: message_count
  Levels upper: WARN 100, CRIT 200

Element 2:
  Label name: Failures
  JsonPath expression: $['failure_count']
  Return value type: Integer
  Metric id: failure_count
  Levels upper: WARN 1, CRIT 5
```

### License Availability

API response:

```json
{
  "license": {
    "available": 7,
    "state": "valid"
  }
}
```

JsonPath Check rule:

```text
Element 1:
  Label name: License state
  JsonPath expression: $.license.state
  Return value type: String
  Comparison:
    Matching string: ^valid$
    Status on match: OK
    Status on not-match: CRIT

Element 2:
  Label name: Available licenses
  JsonPath expression: $.license.available
  Return value type: Integer
  Metric id: available_licenses
  Levels lower: WARN 5, CRIT 2
```

### API State Mapping

API response:

```json
{
  "mode": "maintenance"
}
```

JsonPath Check rule:

```text
Element:
  Label name: Mode
  JsonPath expression: $.mode
  Return value type: String (alternative)
  Comparison:
    OK regex: ^active$
    WARN regex: ^maintenance$
    CRIT regex: ^failed|offline$
```

## Troubleshooting

### Service is not discovered

Check the special agent rule:

- Is the rule assigned to the correct host?
- Is at least one service name configured?
- Does the URL contain macros that expand correctly?
- Is the selected request type accepted by the endpoint?

### Service output says "No data from special agent"

The check did not receive a section entry for the service item. Verify that the
service name in the JsonPath Check rule matches the discovered service item.
Also verify that the special agent still produces output for that item.

### Service output says "Request error"

The special agent could not fetch the URL. Typical reasons are DNS problems,
connection timeouts, refused connections, authentication failures, or proxy and
firewall issues.

### Service output says "Path evaluation failed"

The JSON response was fetched, but the configured JSONPath expression could not
be resolved. Check the actual JSON structure and keep the expression within the
supported subset.

### Service output says "Value type conversion failed"

The selected value could not be converted to the configured return value type.
For example, this happens when `Integer` is selected but the JSON value contains
non-numeric text.

### Regex does not behave as expected

String comparisons use Python regular expressions via `re.search`. If you want
to match the complete value, anchor the expression:

```text
^ok$
```

Without anchors, a pattern may match only part of the value.

## Notes for Developers

The add-on is located in:

```text
local/lib/python3/cmk_addons/plugins/path_api_check/
```

Important files:

- `rulesets/datasource_path_check.py`: Checkmk rule for configuring the special
  agent.
- `server_side_calls/special_agent.py`: Converts the rule configuration into
  special agent command-line arguments.
- `special_agents/agent_path_check.py`: Fetches HTTP endpoints and writes the
  `jsonpath_check` section.
- `agent_based/jsonpath_check.py`: Parses the section, validates parameters with
  Pydantic, evaluates JSONPath expressions, and yields Checkmk results and
  metrics.
- `rulesets/ruleset_jsonpath_check.py`: Checkmk service rule for JSONPath
  evaluation.
- `rulesets/ruleset_path_check.py`: Shared return-value form specification used
  by the JSONPath ruleset.
- `libexec/agent_path_check`: Executable wrapper for the special agent.

### Special Agent Output

The special agent writes JSON objects into the `jsonpath_check` section. Each
object contains fields similar to:

```json
{
  "item": "JsonPath Health",
  "check_type": "check_json",
  "url": "https://api.example.org/health",
  "request_type": "GET",
  "status_code": 200,
  "content_type": "application/json",
  "body": "{\"status\":\"ok\"}",
  "error": null
}
```

The agent-based check indexes section data by `item`. The Checkmk service item
therefore has to match the `item` value emitted by the special agent.

### Rule Parameter Shape

The service rule uses a list of `path_elements`. A typical stored parameter
structure looks like this:

```python
{
    "path_elements": [
        {
            "name": "Status",
            "path_expr": "$.status",
            "value_type": (
                "string",
                {
                    "comparison": {
                        "string_expected": "^ok$",
                        "state_string_match": 0,
                        "state_string_not_match": 2,
                    }
                },
            ),
        }
    ]
}
```

The `comparison` dictionary is intentionally grouped below the selected string
return value type. This mirrors the Checkmk ruleset form and is validated by the
Pydantic models in `agent_based/jsonpath_check.py`.

For `String (alternative)`, the shape is:

```python
{
    "value_type": (
        "string_alternative",
        {
            "comparison": {
                "string_ok": "^ready$",
                "string_warn": "^degraded$",
                "string_crit": "^failed$",
            }
        },
    )
}
```

For numeric values, options such as `calculation`, `render_function`, `metric`,
`levels_lower`, and `levels_upper` are stored next to each other inside the
selected value type options.

With a Checkmk render function, the stored shape is:

```python
{
    "value_type": (
        "float",
        {
            "render_function": ("render_percent", "render_percent"),
            "metric": "used_percent",
            "levels_upper": ("fixed", (80.0, 90.0)),
        },
    )
}
```

With **render format only**, the format string is stored below the
`render_format` choice:

```python
{
    "value_type": (
        "float",
        {
            "render_function": (
                "render_format",
                {
                    "render_format": "%.1f ms",
                },
            ),
            "metric": "latency_ms",
        },
    )
}
```

### JSONPath Evaluator

The JSONPath evaluator in `agent_based/jsonpath_check.py` is intentionally small.
It tokenizes direct path expressions and walks dictionaries and lists. This keeps
runtime behavior predictable inside the Checkmk check, but it also means that
advanced JSONPath features require code changes before they can be documented as
supported user functionality.

### Compatibility Notes

The server-side call code contains compatibility handling for older saved rules,
including service name migration and older authentication placement. Keep that
in mind when changing the ruleset shape.

Authentication is currently configured at special-agent rule level, while
service entries describe endpoint-specific details such as service name, URL,
check type, and request type.
