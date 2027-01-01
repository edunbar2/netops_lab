# What RESTCONF and NETCONF do

Reading time: 3 minutes

Picture a parts warehouse that serves customers from two order windows using the same catalog. One window is an express web counter where each quick order stands alone. The other is a private phone line with a staging clipboard where you can draft a big order, double-check every line, and commit it all at once. On modern routers and switches, **RESTCONF** and **NETCONF** are those two windows, and **YANG** (the modeling language describing a device’s data) is the shared catalog.

Older automation scripts logged in over SSH and tried to read human-oriented CLI text, a fragile habit called **screen-scraping**. A single software upgrade that shifts a column or rewords a line can break those scripts overnight. RESTCONF and NETCONF solve that problem by trading structured, YANG-modeled data directly with the device, so reading an interface’s description or IP address from a payload is predictable every time.

- **RESTCONF** works like a web API over **HTTPS** on **TCP port 443**. Each request is stateless (stands alone, with no session kept) and uses familiar HTTP methods (`GET` to read, `POST` to create, `PUT` to replace, `PATCH` to update part of a resource, and `DELETE` to remove) against a `/restconf` path. Payloads can be **JSON** or **XML**. Standard HTTP status codes tell you immediately what happened: `200 OK` and `201 Created` confirm success, `401 Unauthorized` points to bad or missing credentials, and `404 Not Found` means the server answered but the requested resource path does not exist.
- **NETCONF** runs inside a persistent **SSH** session on **TCP port 830** and exchanges **XML** messages called **Remote Procedure Calls (RPCs)**. Unlike RESTCONF, NETCONF natively exposes separate **datastores**, including the active `running` configuration, the saved `startup` configuration, and on supporting platforms a `candidate` datastore where you can stage changes, validate them, and commit them cleanly.

```networks
title: Two model-driven paths to the same router
Automation host | 192.0.2.50 | Sends structured API requests
RESTCONF | HTTPS (TCP 443) | JSON or XML | Stateless HTTP methods
NETCONF | SSH (TCP 830) | XML RPCs | Running and candidate datastores
Router YANG models | Shared data tree | Interfaces, routing, and system settings
caption: Both protocols read and edit the router’s YANG data models using different transports.
```

Having normal SSH CLI access working does not mean either protocol is ready. On IOS XE devices, RESTCONF requires both the **HTTPS server** and the **RESTCONF** service to be enabled, along with valid authentication credentials (usually a privilege level 15 user for configuration writes). NETCONF requires its own `netconf-yang` service to be enabled and **TCP port 830** permitted by any access list along the management path.

## Words to know

- **YANG:** the modeling language that defines the structure and types of device configuration and state data.
- **Screen-scraping:** parsing human-readable CLI text with scripts, which breaks easily when output formatting changes.
- **RESTCONF:** a stateless, HTTP-based protocol over HTTPS (TCP 443) that accesses YANG data using JSON or XML.
- **NETCONF:** a session-oriented protocol over SSH (TCP 830) that manages YANG data using XML RPCs and datastores.
- **RPC (Remote Procedure Call):** a structured request message sent by a NETCONF client asking the device to perform an operation.
- **Datastore:** a named store of configuration data on a device, such as running, startup, or candidate.
- **Candidate datastore:** a staging copy of configuration where edits can be validated before committing to running.

## Check yourself

### Which transport protocol, default TCP port, and message encoding does NETCONF use?

- [ ] HTTPS on TCP port 443 using JSON
- [x] SSH on TCP port 830 using XML
- [ ] UDP on port 161 using plain text

NETCONF runs over SSH on TCP port 830 and encodes its Remote Procedure Calls and YANG payloads in XML.

### Which RESTCONF HTTP method updates only part of an existing resource?

- [ ] GET
- [ ] DELETE
- [x] PATCH

RESTCONF uses GET to read, POST to create, PUT to replace, PATCH to modify part of a resource, and DELETE to remove it.

### How does a RESTCONF exchange differ from a NETCONF session?

- [x] RESTCONF sends stateless HTTPS requests carrying JSON or XML, whereas NETCONF runs XML RPCs inside a persistent SSH session
- [ ] RESTCONF requires screen-scraping CLI output, whereas NETCONF sends plain text over UDP
- [ ] RESTCONF uses TCP port 830 with candidate datastores, whereas NETCONF runs over HTTPS on TCP port 443

Both protocols access YANG-modeled data, but RESTCONF uses stateless web-style HTTPS calls while NETCONF keeps an SSH session open for XML Remote Procedure Calls and datastore operations.

### Why do engineers value a NETCONF candidate datastore when making complex changes?

- [ ] It automatically converts XML payloads into JSON
- [x] It lets you stage and validate edits before committing them to the active running configuration
- [ ] It bypasses user authentication on the router

A candidate datastore acts as a safe staging area so changes can be checked and applied together rather than line by line on the live configuration.
