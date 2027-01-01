# “We lost the routes we get from our provider”

## See what the control-plane policy does to BGP

Check the control-plane policy map, the access list it matches, and the BGP neighbor summary on `ISP1`.

On ISP1:

```
show policy-map control-plane
show access-lists COPP-BLOCK-BGP
show ip bgp summary
```

### How it works

(How Control Plane Policing protects the router’s CPU with access lists, class maps, and policy maps—and that BGP uses TCP port `179`—is explained in the lesson *Protecting the router’s own processor*. `show ip bgp summary` and its columns are explained in “Our provider connection is up, but nothing goes through it”, and `show access-lists` in “We blocked that traffic, but it still gets through”.)

- `show policy-map control-plane` shows the service policy applied inbound to traffic aimed at the router’s processor (`Control Plane`), the counters for each class, and the `police:` rate limit and actions:
  - `cir` is the committed information rate in bits per second, and `bc` is the burst size in bytes.
  - `conformed` counts packets within the rate, and `exceeded` counts packets above it. Check `actions:` under **both** lines—a policy can even be configured to `drop` traffic that conforms.
- In an access list used by a class map, `permit` does **not** mean “allow the packet through.” It only means “select this packet as a member of the class.” The policy map decides whether the class is transmitted, rate-limited, or dropped.
- `eq bgp` matches TCP port `179`. Line `10` (`any any eq bgp`) matches packets headed **to** port `179`, and line `20` (`any eq bgp any`) matches packets sent **from** port `179`, catching both directions of BGP.

### What you should see

From `show policy-map control-plane`:

```text
 Control Plane 

  Service-policy input: PM-COPP

    Class-map: CM-BGP (match-any)  
      Match: access-group name COPP-BLOCK-BGP
        <N> packets, <N> bytes
        5 minute rate 0 bps
      police:
          cir 8000 bps, bc 1500 bytes
        conformed <N> packets, <N> bytes; actions:
          drop 
        exceeded 0 packets, 0 bytes; actions:
          drop 
        conformed 0000 bps, exceeded 0000 bps

    Class-map: class-default (match-any)  
      Match: any 
```

From `show access-lists COPP-BLOCK-BGP`:

```text
Extended IP access list COPP-BLOCK-BGP
    10 permit tcp any any eq bgp (non-zero matches)
    20 permit tcp any eq bgp any (non-zero matches)
```

From `show ip bgp summary`:

```text
BGP router identifier 203.0.113.1, local AS number 65000
BGP table version is 1, main routing table version 1
1 network entries using 248 bytes of memory
1 path entries using 136 bytes of memory
1/0 BGP path/bestpath attribute entries using 296 bytes of memory
0 BGP route-map cache entries using 0 bytes of memory
0 BGP filter-list cache entries using 0 bytes of memory
BGP using 680 total bytes of memory
BGP activity 1/0 prefixes, 1/0 paths, scan interval 60 secs
1 networks peaked at 17:15:00 Dec 31 2026 UTC (00:01:19.071 ago)

Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
198.51.100.2    4        65000       0       0        1    0    0 never    Active
198.51.100.6    4        65100       0       0        1    0    0 never    Active
198.51.100.10   4        65200       0       0        1    0    0 never    Active
198.51.100.14   4        65302       0       0        1    0    0 never    Idle
```

- `PM-COPP` is applied inbound on the control plane. `CM-BGP` matches `COPP-BLOCK-BGP` (a non-zero packet count) and its `actions:` line says `drop` for **both** `conformed` and `exceeded` packets. Every matched BGP packet is dropped.
- `COPP-BLOCK-BGP` shows active matches in both directions (non-zero matches in both; your counts will vary, and may tick up between commands).
- All four BGP neighbors (`198.51.100.2`, `198.51.100.6`, `198.51.100.10`, and `198.51.100.14`) are `Active` or `Idle` with `0` messages received and sent (`never` up).

### Why this matters

Every BGP neighbor on `ISP1` is stuck in `Active` or `Idle` at the same time because `PM-COPP` drops all TCP port `179` packets before they reach the BGP process.

## Stop the policy from dropping BGP

Detach `PM-COPP` from the control plane on `ISP1`, then remove the policy map, class map, and access list. After `end`, wait about 60 seconds before checking so all four BGP sessions settle and exchange routes.

On ISP1:

```
configure terminal
control-plane
no service-policy input PM-COPP
exit
no policy-map PM-COPP
no class-map match-any CM-BGP
no ip access-list extended COPP-BLOCK-BGP
end
<!-- wait 60 -->
```

### How it works

(`service-policy input` and `no policy-map` are explained in “Calls get no better treatment than anything else”, and `ip access-list extended` in “Our office users can’t open the internal web server”.)

- `control-plane` enters control-plane configuration mode (`ISP1(config-cp)#`).
- Remove the chain in dependency order: detach `service-policy input PM-COPP` first, then delete `policy-map PM-COPP`, `class-map match-any CM-BGP`, and `ip access-list extended COPP-BLOCK-BGP`. IOS refuses to delete a class map or access list that is still referenced.
- On a production router you would usually keep CoPP active and change the BGP class action so BGP is transmitted or safely rate-limited; here, removing the blocking policy restores the sessions.
- As soon as you detach `PM-COPP`, `%BGP-5-ADJCHANGE` messages appear right between your commands as neighbors come up. Just keep typing. One or more may appear while you type; the rest can appear after `end`.

### What you should see

Timestamps and the exact moment the log lines appear will vary:

```text
ISP1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
ISP1(config)#control-plane
ISP1(config-cp)#no service-policy input PM-COPP
ISP1(config-cp)#exit
*Dec 31 17:16:22.144: %BGP-5-ADJCHANGE: neighbor 198.51.100.6 Up 
*Dec 31 17:16:22.503: %BGP-5-ADJCHANGE: neighbor 198.51.100.14 Up 
*Dec 31 17:16:22.553: %BGP-5-ADJCHANGE: neighbor 198.51.100.10 Up 
ISP1(config)#no policy-map PM-COPP
ISP1(config)#no class-map match-any CM-BGP
ISP1(config)#no ip access-list extended COPP-BLOCK-BGP
*Dec 31 17:16:24.601: %BGP-5-ADJCHANGE: neighbor 198.51.100.2 Up 
ISP1(config)#end
```

One or more `%BGP-5-ADJCHANGE: neighbor ... Up` lines may appear while you type; the rest can appear after `end`, once `PM-COPP` is detached. Wait about 60 seconds before running the next command.

### Why this matters

Detaching `PM-COPP` lets TCP port `179` packets reach the router’s CPU again, and deleting the unused policy, class map, and access list leaves no broken rule behind.

## Prove that it’s fixed

Check `show ip bgp summary` on `ISP1`.

On ISP1:

```
show ip bgp summary
```

### What you should see

After waiting on `ISP1`, the `%SYS-5-CONFIG_I` message from your earlier change may appear by itself (your timestamp will differ):

```text
*Dec 31 17:16:27.067: %SYS-5-CONFIG_I: Configured from console by console
ISP1#
```

From `show ip bgp summary`:

Memory, version and activity counters vary by run; check the neighbor rows.

```text
BGP router identifier 203.0.113.1, local AS number 65000
BGP table version is 21, main routing table version 21
15 network entries using 3720 bytes of memory
20 path entries using 2720 bytes of memory
13/11 BGP path/bestpath attribute entries using 3848 bytes of memory
4 BGP AS-PATH entries using 96 bytes of memory
0 BGP route-map cache entries using 0 bytes of memory
0 BGP filter-list cache entries using 0 bytes of memory
BGP using 10384 total bytes of memory
BGP activity 15/0 prefixes, 22/2 paths, scan interval 60 secs
15 networks peaked at 17:17:18 Dec 31 2026 UTC (00:00:10.198 ago)

Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
198.51.100.2    4        65000      12      11       21    0    0 00:01:03        <n>
198.51.100.6    4        65100       8      11       12    0    0 00:01:06        <n>
198.51.100.10   4        65200       5      11       12    0    0 00:01:05        <n>
198.51.100.14   4        65302       5      11       12    0    0 00:01:05        <n>
```

Instead of `Active` or `Idle`, every neighbor now shows an `Up/Down` time of about a minute or less and a number in `State/PfxRcd`. Prefix counts vary, and one can be `0`: `8` from `198.51.100.2`, `7` from `198.51.100.6`, `2` from `198.51.100.10`, and `2` from `198.51.100.14`. (Your timers and message counts will vary.)

### Why this matters

All four BGP sessions are `Established` and exchanging routes again, proving the control-plane drop was the cause of the outage.
