# Make refused traffic show up in the logs

## See the problem for yourself

Inspect the `USER_EGRESS` access list on `EDGE_R`, and confirm `EDGE_R` can reach `ASAV1` (`10.150.254.2`).

On EDGE_R:

```
show ip access-lists USER_EGRESS
ping 10.150.254.2
```

### What you should see

(`show ip access-lists <name>` is explained in “Allow logins to EDGE_R only from the management network”, `ping` from a router in “I can’t reach the shared folder on the other side”, and extended access lists and the unwritten deny in “How an access list decides”.)

From `show ip access-lists USER_EGRESS`:

```text
Extended IP access list USER_EGRESS
    10 permit tcp 10.150.10.0 0.0.0.255 any eq 443
    20 permit tcp 10.150.10.0 0.0.0.255 any eq www
    30 permit icmp 10.150.10.0 0.0.0.255 any
```

From `ping 10.150.254.2`:

```text
Type escape sequence to abort.
Sending 5, 100-byte ICMP Echos to 10.150.254.2, timeout is 2 seconds:
!!!!!
Success rate is 100 percent (5/5), round-trip min/avg/max = 3/3/4 ms
```

`USER_EGRESS` permits HTTPS (`443`), HTTP (`www`), and ICMP from `10.150.10.0/24` and has no explicit `deny` line at the end. All five pings to `10.150.254.2` succeed.

### Why this matters

Unmatched packets still hit the hidden implicit deny at the end of `USER_EGRESS`, which drops them silently with no counter and no log message.

## Find the end of the list

Search the running configuration for access-list headers and any `deny` lines, and read `USER_EGRESS` again.

On EDGE_R:

```
show running-config | include ip access-list|deny
show ip access-lists USER_EGRESS
```

### How it works

(`| include` with `|` meaning “or” is explained in “My PC is plugged in, but nothing loads”.)

- Searching for `ip access-list|deny` shows every named IPv4 access list alongside any explicit `deny` line. When only header lines print, no named list has an explicit `deny` rule yet.

### What you should see

From `show running-config | include ip access-list|deny`:

```text
ip access-list standard MGMT_ONLY
ip access-list extended USER_EGRESS
```

From `show ip access-lists USER_EGRESS`:

```text
Extended IP access list USER_EGRESS
    10 permit tcp 10.150.10.0 0.0.0.255 any eq 443
    20 permit tcp 10.150.10.0 0.0.0.255 any eq www
    30 permit icmp 10.150.10.0 0.0.0.255 any
```

No explicit `deny` line appears in `USER_EGRESS` or anywhere else in the running configuration.

### Why this matters

You know `USER_EGRESS` ends at line `30`, so adding an explicit logged deny places it cleanly right after the three `permit` entries.

## Add an explicit logged deny at the end

Open `USER_EGRESS` in extended access-list configuration mode and add `deny ip any any log`.

On EDGE_R:

```
configure terminal
ip access-list extended USER_EGRESS
deny ip any any log
end
```

### How it works

(`configure terminal` and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `ip access-list extended USER_EGRESS` opens the existing extended access list for editing. The prompt changes to `EDGE_R(config-ext-nacl)#`.
- `deny ip any any log` writes out the same catch-all drop as the implicit deny, except now the router assigns it a sequence number, tracks hit counts, and generates a log message when traffic matches it.
- Because `log` inspects denied packets in software, heavy blocked traffic on a busy production router can add CPU load—use it intentionally.

### What you should see

```text
EDGE_R#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE_R(config)#ip access-list extended USER_EGRESS
EDGE_R(config-ext-nacl)#deny ip any any log
EDGE_R(config-ext-nacl)#end
```

### Why this matters

You kept the three `permit` rules unchanged while giving operations visibility into anything that falls past them.

## Prove that it's fixed

Display `USER_EGRESS` again to confirm the explicit logged deny sits at the end.

On EDGE_R:

```
show ip access-lists USER_EGRESS
```

### What you should see

```text
Extended IP access list USER_EGRESS
    10 permit tcp 10.150.10.0 0.0.0.255 any eq 443
    20 permit tcp 10.150.10.0 0.0.0.255 any eq www
    30 permit icmp 10.150.10.0 0.0.0.255 any
    40 deny ip any any log
*Dec 31 17:28:35.336: %SYS-5-CONFIG_I: Configured from console by console
```

Line `40 deny ip any any log` now appears right after the three `permit` lines. `%SYS-5-CONFIG_I` notes that the configuration changed (your timestamp will differ). This check inspects `USER_EGRESS` only; it does not send blocked traffic to produce a hit count or log message.

### Why this matters

`USER_EGRESS` no longer depends on the silent implicit deny—it now has an explicit rule with both a sequence number and logging enabled.
