# How programs talk to network devices

Reading time: 3 minutes

Typing commands into one switch works fine. Across fifty branches, it is slow and error-prone. A script can try typing into the command line (CLI) too, but that output is meant for human eyes. One extra space or a new message after an update can break it.

An **API** (application programming interface) fixes this. Think of a restaurant order counter. You do not walk into the kitchen and edit the whiteboard yourself. You use a fixed menu and hand in a neat order slip. With a web API, a program sends a structured **request** over **HTTP** (the protocol web browsers use) and gets back a structured **response**.

Each request has two main parts:

- **URL** (uniform resource locator): the address of the item you want, like `https://controller.example.com/api/v1/devices/branch-r1`.
- **Verb** (HTTP method): the action, matched to **CRUD** (create, read, update, delete):
  - `GET` reads data without changing it.
  - `POST` creates a new item (or submits data).
  - `PUT` replaces an entire item (or creates it at that address).
  - `PATCH` updates part of an existing item.
  - `DELETE` removes an item.

The response begins with a three-digit **status code**, like a stamp on the receipt. Codes in the 200s mean success (`200 OK`, `201 Created`). The 300s point to another address. The 400s mean a request problem (`401 Unauthorized` for missing or bad login details, `403 Forbidden` when permissions are missing, `404 Not Found` for a bad address). The 500s mean a server problem (`500 Internal Server Error`).

Programs often write the order slip in **JSON** (JavaScript Object Notation), a plain-text format built from **objects** in curly braces (name and value pairs), **lists** (called **arrays**) in square brackets (ordered items), and **values** (strings in straight double quotes, numbers, `true` or `false`, `null` for empty, or nested objects and lists):

```json
{
  "name": "branch-r1",
  "mgmt_ip": "192.0.2.11",
  "vlans": [10, 20],
  "online": true
}
```

Before accepting an order, the counter checks who is asking (**authentication**). Common options are **basic authentication** (username and password in Base64, a reversible text format, on every request), **tokens** (a temporary pass handed out after one sign-in, often a bearer token that anyone holding it can use, so your password stays off each request), and **API keys** (a secret string tied to an app or account).

Always use **HTTPS**, which wraps HTTP in **TLS** (Transport Layer Security) encryption. Base64 only reformats text; anyone watching the wire can decode it. HTTPS hides traffic in transit and checks the server’s identity. It does not replace permissions or stop misuse of a stolen secret.

Instead of calling every device, teams often talk to a **controller**, like a chain’s head office. It is central software managing many switches and routers at once. Your script calls the controller’s API, and the controller updates the devices underneath while they keep forwarding packets.

```networks
title: One API call across a managed network
Your script | Sends an HTTPS request | GET /api/v1/devices/branch-r1 | Auth header
Controller | controller.example.com (198.51.100.10) | Checks who called | Replies 200 OK + JSON
Managed devices | 192.0.2.0/24 | branch-r1 .11 | branch-sw1 .12
caption: Your script talks to the controller’s API; the devices still forward packets on their own.
```

## Words to know

- **API:** rules and structured messages letting programs request data or changes.
- **URL:** the address naming a resource in an API request.
- **Verb (HTTP method):** the action word, such as GET, POST, PUT, PATCH, or DELETE.
- **Status code:** a three-digit reply number showing success or failure.
- **JSON:** plain-text data built from objects, lists, and simple values.
- **Token:** a temporary secret pass returned after signing in once.
- **API key:** a secret string identifying an app or account.
- **HTTPS:** HTTP encrypted in transit with TLS, plus server identity checks.
- **Controller:** central software managing many network devices together.

## Check yourself

### Which HTTP verb changes only part of an existing item?

- [ ] GET
- [x] PATCH
- [ ] DELETE

PATCH updates only the fields you send. GET reads data without changing it, and DELETE removes an item.

### Your login is valid, but your account cannot delete VLANs. Which status code fits?

- [ ] 201 Created
- [ ] 401 Unauthorized
- [x] 403 Forbidden

403 Forbidden means the server knows you, but you lack permission. 401 means missing or bad credentials, and 201 means created.

### In JSON, what do square brackets [ ] mark?

- [ ] An object of name and value pairs
- [x] An ordered list (array) of values
- [ ] A comment ignored by programs

Square brackets hold a list, or array, of values in order. Curly braces hold an object, and standard JSON has no comments.

### Why does basic authentication still need HTTPS even with Base64?

- [ ] Base64 only works over IPv6
- [ ] Basic authentication requires a bearer token too
- [x] Base64 only reformats text and is easy to decode

Base64 is encoding, not encryption, so eavesdroppers can decode the password. HTTPS encrypts the traffic with TLS.
