# How to read JSON and YANG

Reading time: 3 minutes

Imagine a warehouse that ships equipment using a strict printed manifest. The blank form template defines which sections must appear, which lines repeat, and whether a box holds text or a number. Each completed manifest filled out for a shipment must follow that layout cleanly so scanners can read it without guessing. In network automation, **YANG** is the blank template, and **JSON** is the filled-out manifest.

**JSON** (JavaScript Object Notation) is a lightweight text format for structured data. Every JSON document is built from six basic pieces:

- **Objects** inside curly braces `{ }` holding `"key": value` pairs.
- **Arrays** inside square brackets `[ ]` holding ordered lists of items.
- Four simple value types: **strings** in straight double quotes, **numbers** without quotes, **booleans** (`true` or `false`), and **`null`** for an empty value.

```json
{
  "device": "core-r1",
  "mgmt_ip": "192.0.2.11",
  "enabled": true,
  "interfaces": ["GigabitEthernet1", "Loopback0"]
}
```

JSON parsers are unforgiving about punctuation. Three small mistakes break automation scripts all the time:

- **No trailing commas:** putting a comma after the last item in an object or array causes a syntax error and stops the entire file from loading.
- **Double quotes only:** every key name and string value must use straight double quotes, never single quotes, and standard JSON allows no comments.
- **Exact key names and case sensitivity:** even when a JSON file is completely valid, a script fails if it asks for `"management_ip"` when the file uses `"mgmt_ip"`, or asks for `"bytes"` when the payload uses `"octets"`. Value checks are case-sensitive too: comparing `"CRITICAL"` against `"critical"` returns no match.

JSON tells a program how to read brackets and quotes, yet it does not explain what a router interface is supposed to look like. That is the job of **YANG** (Yet Another Next Generation), a data-modeling language that defines the official blueprint for network device configuration and operational state exposed through APIs.

A YANG **module** arranges device data like a tree made of three main parts: **containers** (folders that group related items, like `interfaces`), **lists** (repeating entries identified by a unique **key**, such as each interface named by `name`), and **leafs** (single typed values, such as an IP address, description, or boolean enabled flag).

```networks
title: From YANG blueprint to JSON payload
YANG module | Container: interfaces | Defines the structure and allowed data types
YANG list | Entry keyed by name | Repeats once per interface on the router
YANG leafs | name, ip, enabled | Holds one typed value per field
JSON payload | Filled-in text data | Carries real values matching the YANG tree
caption: YANG specifies what fields exist; JSON carries the actual values cleanly.
```

## Words to know

- **JSON:** a strict plain-text format built from objects, arrays, strings, numbers, booleans, and null.
- **Trailing comma:** an extra comma after the final item in a JSON object or array, which makes the file invalid.
- **Case sensitivity:** treating uppercase and lowercase letters as completely different characters during lookups or comparisons.
- **YANG:** a data-modeling language defining the tree structure and data types of network device configuration and state.
- **Container:** a YANG grouping node that holds related lists, leafs, or sub-containers.
- **Leaf:** a single data field in a YANG model that holds one typed value.

## Check yourself

### Why will a standard JSON parser refuse to load an inventory file that has a comma right before a closing curly brace?

- [ ] JSON objects can only hold two keys
- [x] Standard JSON forbids trailing commas after the last item in an object or array
- [ ] Commas are only allowed inside arrays, never inside objects

Trailing commas violate strict JSON syntax, so the parser rejects the entire document until the extra comma is removed.

### A valid JSON report stores traffic volume under the key octets, but an automation script looks up bytes. What happens?

- [x] The lookup misses the data because scripts must match the exact key name in the JSON
- [ ] The JSON parser automatically renames octets to bytes
- [ ] The JSON file becomes syntactically invalid

Valid syntax alone is not enough. Scripts retrieve fields by exact key name, so mismatches like octets versus bytes cause missing data or errors.

### An event script filters alerts by checking whether severity equals CRITICAL, while the JSON stores critical in lowercase. Why does the script return zero matches?

- [ ] JSON cannot store uppercase letters in strings
- [ ] Lowercase values are treated as null by JSON parsers
- [x] String comparisons are case-sensitive, so CRITICAL and critical do not match

Exact letter case matters in both key names and string values unless the script explicitly normalizes case before comparing.

### What is the role of YANG in network automation?

- [ ] It replaces HTTPS as an encrypted transport protocol
- [x] It defines the blueprint of containers, lists, and leafs that network devices expose via APIs
- [ ] It formats command-line text so humans can read it in a terminal

YANG is a data-modeling language that describes the structure and types of configuration and state data independent of how it is carried.
