# “Web pages open, but the test from my desk gets no answer”

## See the return behavior from inside

Ping `OUTSIDE_CLIENT` (`198.51.100.100`) from `USER_PC` to confirm the failure. (`ping` and `-c` are explained in “I can print, but no websites open”.)

On USER_PC:

```
ping -c 4 198.51.100.100
```

### What you should see

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 0 packets received, 100% packet loss
```

The four pings time out with `100% packet loss` (about 13 seconds).

### Why this matters

This confirms that echo replies are not coming back to `USER_PC`, and gives you a test to repeat after the fix.

## Look at the global policy

Check `ASAV1`’s active inspection policy, its `policy-map` configuration, and its access lists.

Type these commands on `ASAV1`’s own screen in the lab. Click in the screen to type, and press Enter if it is blank. If the prompt ends in `>`, type `enable` and press Enter, then enter `admin` (the enable password in this lab) so the prompt ends in `#`. Enter one command at a time: long output stops at `<--- More --->`, and pressing Space shows the next page. The screen can’t scroll back, so read each page before you go on.

On ASAV1:

```
show service-policy
show running-config policy-map
show access-list
```

### How it works

(Stateful inspection and why a Cisco ASA needs ICMP inspection are explained in *How a firewall decides*.)

- `show service-policy` shows the policy currently active on `ASAV1`, including every protocol inspected in `global_policy` / `inspection_default` and its packet and drop counters.
- `show running-config policy-map` shows the configured policy maps, so you can see the exact `inspect` lines under `class inspection_default`.
- `show access-list` shows ASA access lists with line numbers, `extended` rules, `any4` (any IPv4 address), and hit counters (`hitcnt=...`).

### What you should see

From `show service-policy`:

```text
Global policy: 
  Service-policy: global_policy
    Class-map: inspection_default
      Inspect: ip-options _default_ip_options_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: netbios, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: rtsp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: sunrpc, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: tftp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: xdmcp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: dns preset_dns_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: ftp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: h323 h225 _default_h323_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: h323 ras _default_h323_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: rsh, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: esmtp _default_esmtp_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: sqlnet, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: sip , packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: skinny , packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
```

From `show running-config policy-map`:

```text
!
policy-map type inspect dns preset_dns_map
 parameters
  message-length maximum client auto
  message-length maximum 512
  no tcp-inspection
policy-map global_policy
 class inspection_default
  inspect ip-options 
  inspect netbios 
  inspect rtsp 
  inspect sunrpc 
  inspect tftp 
  inspect xdmcp 
  inspect dns preset_dns_map 
  inspect ftp 
  inspect h323 h225 
  inspect h323 ras 
  inspect rsh 
  inspect esmtp 
  inspect sqlnet 
  inspect sip  
  inspect skinny  
policy-map type inspect dns migrated_dns_map_2
 parameters
  message-length maximum client auto
  message-length maximum 512
  no tcp-inspection
policy-map type inspect dns migrated_dns_map_1
 parameters
  message-length maximum client auto
  message-length maximum 512
  no tcp-inspection
!
```

From `show access-list`:

```text
access-list cached ACL log flows: total 0, denied 0 (deny-flow-max 4096)
            alert-interval 300
access-list OUTSIDE_IN; 2 elements; name hash: 0xe01d8199
access-list OUTSIDE_IN line 1 extended permit tcp any4 host 10.150.30.100 eq https (hitcnt=0) 0x635f11fa 
access-list OUTSIDE_IN line 2 extended permit tcp any4 host 10.150.40.100 eq 8443 (hitcnt=0) 0xccf75493 
access-list DMZ_IN; 2 elements; name hash: 0x229557de
access-list DMZ_IN line 1 extended permit tcp host 10.150.30.100 host 10.150.40.100 eq 8443 (hitcnt=0) 0x7709900b 
access-list DMZ_IN line 2 extended deny ip any4 any4 log informational interval 300 (hitcnt=0) 0x729880c5 
```

- Read the list under `Class-map: inspection_default` in both `show service-policy` and `show running-config policy-map`: `icmp` is missing.
- `show access-list` shows only `OUTSIDE_IN` (permitting HTTPS to `DMZ_WEB` and TCP `8443` to `PARTNER_APP`) and `DMZ_IN`. Outbound traffic from `inside` (level 100) to `outside` (level 0) is allowed by default, and `OUTSIDE_IN` has no rule permitting returning ICMP echo replies.

### Why this matters

Without `inspect icmp`, `ASAV1` forwards the ping request out but does not record it in the state table, so the returning echo reply from `outside` (level 0) to `inside` (level 100) is dropped.

## Restore ICMP inspection in the global policy

Add `inspect icmp` under `class inspection_default` in `policy-map global_policy`. If `ASAV1` asks about anonymous error reporting the first time you run `configure terminal`, type `N` and press Enter. Wait about 30 seconds after returning to `ASAV1#` before checking.

On ASAV1:

```
configure terminal
policy-map global_policy
class inspection_default
inspect icmp
end
<!-- wait 30 -->
```

### How it works

`policy-map global_policy` opens the firewall’s global policy, `class inspection_default` selects the default inspection class, and `inspect icmp` tells `ASAV1` to track outbound ICMP requests in its state table so valid replies can return.

### What you should see

The prompt returns to `ASAV1#`. Wait about 30 seconds before testing.

### Why this matters

ICMP inspection lets replies to internal pings return statefully without opening an inbound `OUTSIDE_IN` rule that allows unsolicited ICMP from the outside.

## Prove that it’s fixed

Check `show service-policy` on `ASAV1`, then repeat the ping from `USER_PC`.

On ASAV1:

```
show service-policy
```

On USER_PC:

```
ping -c 4 198.51.100.100
```

### What you should see

From `show service-policy`:

```text
Global policy: 
  Service-policy: global_policy
    Class-map: inspection_default
      Inspect: ip-options _default_ip_options_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: netbios, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: rtsp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: sunrpc, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: tftp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: xdmcp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: dns preset_dns_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: ftp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: h323 h225 _default_h323_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: h323 ras _default_h323_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: rsh, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: esmtp _default_esmtp_map, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: sqlnet, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
      Inspect: sip , packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: skinny , packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
               tcp-proxy: bytes in buffer 0, bytes dropped 0
      Inspect: icmp, packet 0, lock fail 0, drop 0, reset-drop 0, 5-min-pkt-rate 0 pkts/sec, v6-fail-close 0 sctp-drop-override 0
```

From `ping -c 4 198.51.100.100` on `USER_PC`:

```text
PING 198.51.100.100 (198.51.100.100): 56 data bytes
64 bytes from 198.51.100.100: seq=0 ttl=62 time=14.549 ms
64 bytes from 198.51.100.100: seq=1 ttl=62 time=9.547 ms
64 bytes from 198.51.100.100: seq=2 ttl=62 time=12.760 ms
64 bytes from 198.51.100.100: seq=3 ttl=62 time=11.367 ms

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
round-trip min/avg/max = 9.547/12.055/14.549 ms
```

- `show service-policy` now ends with `Inspect: icmp, packet 0, ...` (its counter is still `0` because the ping has not run yet).
- All four pings from `USER_PC` receive replies (`0% packet loss`; your round-trip times will differ).

### Why this matters

`icmp` is back in `global_policy`, and the ping confirms `ASAV1` now allows valid echo replies back to `USER_PC`.
