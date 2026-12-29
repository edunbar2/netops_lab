# Pick the right API authentication

This lab has nothing to configure. On `AUTO_WS`, read `/root/ccna/api/rest_task.txt` to see what the protected API expects and what the proposed request sends.

### According to `/root/ccna/api/rest_task.txt`, what does the protected API endpoint require?

- [ ] No authentication at all
- [x] A bearer token
- [ ] A static route to the server
- [ ] A Telnet password

The note states that the protected API endpoint requires a bearer token before it will accept the request.

### What is missing from the proposed request in the note?

- [ ] A JSON array of VLAN numbers
- [ ] A subnet mask for the API server
- [x] An `Authorization` header carrying the bearer token
- [ ] A comment inside the URL

The proposed request sends no `Authorization` header, so the API has no bearer token to check and rejects the call.

### Why should a bearer token always be sent over HTTPS?

- [x] Anyone holding the token can use it, so HTTPS keeps it hidden in transit
- [ ] Bearer tokens only work when written in plain text over HTTP
- [ ] HTTPS turns a bearer token into a static password that never expires
- [ ] HTTP cannot send any headers at all

A bearer token acts like a temporary pass: whoever presents it gets access. HTTPS encrypts the traffic with TLS so eavesdroppers on the network cannot steal the token.
