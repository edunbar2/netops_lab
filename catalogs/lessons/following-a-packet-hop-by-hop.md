# Following a packet hop by hop

Reading time: 3 minutes

When an office laptop cannot reach a website, guessing wastes time. A better habit is to follow one packet from the desk to the server and back. Think of a packet like a sealed letter carried by couriers through an office mailroom.

Inside the envelope sit the **Layer 3 IP addresses**: sender and destination. They stay the same end to end unless a gateway translates them. Around the letter, each courier puts an outer pouch holding **Layer 2 MAC addresses** for the current wire. At every router hop, the router strips the old pouch, checks the destination IP, and slips the letter into a new pouch addressed to the next hop’s MAC address.

Suppose `PC1` (`10.20.30.10/24`) connects to a web server at `198.51.100.10`. Because that destination is outside `10.20.30.0/24`, `PC1` addresses the frame to its **default gateway**, the local router at `10.20.30.1`.

At the edge, the router looks up `198.51.100.10`. Rather than storing every network on earth, it relies on a **default route** (`0.0.0.0/0`) pointing to the internet service provider’s (ISP’s) next-hop IP, such as `203.0.113.1`. Larger sites may also peer with their provider using BGP (Border Gateway Protocol, used to trade routes between providers and large networks) to exchange external routes dynamically. If that default route is missing, points to a nonexistent next hop, or peering fails, traffic stops right at the edge.

Next comes addressing. `10.20.30.10` is a **private address (RFC 1918)** that public internet routers will not route back to. Just as an office mailroom swaps your cubicle number for the building’s street address, **NAT** (Network Address Translation) rewrites `10.20.30.10` to a public IP like `203.0.113.2`.

Because many office hosts share one public IP, **PAT** (Port Address Translation, or NAT overload) assigns each session a unique source port so replies return to the right cubicle. Without overload, one public IP serves only one host at a time. And if the NAT matching rule omits a subnet, those packets leave untranslated with a private source IP.

```networks
title: Tracing a packet from an office PC to a remote server
Office LAN | 10.20.30.0/24 | PC1 .10 to Gateway .1 | L2 MAC rewrites each hop
Edge router | Outside 203.0.113.2 | PAT rewrites IP and port | Default route to .1
ISP and server | 203.0.113.0/30 | Server 198.51.100.10 | Replies return to 203.0.113.2
caption: Outbound routing sends the packet out, and NAT ensures replies can come back.
```

That is why you always trace both the outbound path and the return path. A packet with missing NAT or a broken return route may reach the server, yet the reply vanishes, looking like total silence from the desk.

## Words to know

- **Default gateway:** the local router address a host uses to leave its subnet.
- **Default route:** the `0.0.0.0/0` route forwarding unlisted destinations toward a next hop.
- **MAC address:** the Layer 2 hardware address rewritten at every routed hop.
- **Private address (RFC 1918):** an internal IPv4 block (`10.0.0.0/8`, `172.16.0.0/12`, or `192.168.0.0/16`) not routed on the internet.
- **NAT (Network Address Translation):** rewriting a packet’s IP address at a network boundary.
- **PAT (Port Address Translation):** NAT overload using port numbers so many hosts share one public IP.

## Check yourself

### As a packet crosses three routers without NAT, what happens to its addresses at each hop?

- [ ] Both the Layer 2 MAC addresses and Layer 3 IP addresses stay unchanged
- [x] The Layer 2 MAC addresses are rewritten at each hop, while the Layer 3 IP addresses stay the same
- [ ] The Layer 3 IP addresses change at every hop, while the Layer 2 MAC addresses stay the same

Each router strips the incoming Layer 2 header and writes new source and destination MAC addresses for the next link. Without NAT, the Layer 3 source and destination IP addresses remain end to end.

### Which job does NAT perform on a packet leaving an office LAN for a public internet server?

- [ ] It drops the packet unless the destination is in 10.0.0.0/8, 172.16.0.0/12, or 192.168.0.0/16
- [ ] It replaces the Layer 2 MAC address with a public Layer 2 hardware address
- [x] It rewrites the private RFC 1918 source IP address to a public IP address so replies can be routed back

Public internet routers will not route back to private RFC 1918 addresses. NAT translates the internal source IP at the network boundary into a routable public address.

### How does PAT (NAT overload) allow many office hosts to share one public IP address at the same time?

- [x] It assigns each session a unique source port number so returning replies map back to the right host
- [ ] It changes every host’s local IP address into a public address inside the office LAN
- [ ] It sends every host’s traffic through a separate ISP router interface

PAT uses distinct port numbers alongside the shared public IP address so the router can match each returning reply to the internal host that opened that session.

### A ping from an office PC to an internet server times out. Which paths should you check?

- [ ] Only the outbound path from the PC to the edge router
- [ ] Only the local switch port connected to the PC
- [x] Both the outbound path to the server and the return path back to the PC

A request can reach the destination and still time out if the return route is broken or NAT failed to rewrite the private source address.
