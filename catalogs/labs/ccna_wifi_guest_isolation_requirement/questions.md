# Keep guest Wi-Fi off the internal network

This lab has no Wi-Fi and nothing to configure. On `ANALYST_WS`, read `/root/ccna/api/wireless_notes.txt` and check whether the proposed guest setup meets the requirement.

### According to `/root/ccna/api/wireless_notes.txt`, what access should `GuestWiFi` give visitors?

- [ ] Full access to company servers and printers
- [x] Internet-only access
- [ ] Access only to `192.168.0.0/16`
- [ ] SSH access to every router

The note states the requirement clearly: `GuestWiFi requirement: Internet-only access.`

### Why does the proposed `GuestWiFi` config break the requirement?

- [ ] It turns off Wi-Fi completely for visitors
- [ ] It gives guests a public IPv6 address on the internet
- [x] It allows guests to reach `192.168.0.0/16` internal networks
- [ ] It asks guests to use a web browser

`192.168.0.0/16` covers private internal company networks. Letting guests reach it breaks the internet-only rule.

### How should a guest WLAN be handled on a real network?

- [ ] Put guests on the same internal network as staff laptops
- [ ] Share the internal Wi-Fi password with visitors
- [ ] Give guests unrestricted access to internal file shares
- [x] Keep guest traffic separated so it can reach the internet but not internal networks

Guest isolation puts visitor traffic in its own separate path and blocks access to private internal networks while still allowing internet access.
