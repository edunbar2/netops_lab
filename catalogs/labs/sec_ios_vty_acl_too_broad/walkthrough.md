# Allow logins to EDGE_R only from the management network

## See the problem for yourself

Check the `MGMT_ONLY` access list and the remote login settings on `EDGE_R`.

On EDGE_R:

```
show ip access-lists MGMT_ONLY
show running-config | include access-class|transport
```

### How it works

(`show`, `| include`, `show access-lists`, and `transport input ssh` are explained in “I can print, but no websites open”, “Which router is this switch connected to?”, “I can reach the router, but not the internet”, and “I can’t log in to the router over SSH”; `|` meaning “or” inside a filter is explained in “My PC is plugged in, but nothing loads”.)

- `show ip access-lists <name>` displays only the named IPv4 access list you ask for, instead of every list on the router.
- `access-class <name> in` on VTY lines attaches a standard access list to filter **who can open a remote login session** to the router. Unlike `ip access-group`, which filters traffic passing through an interface, `access-class` guards the router’s own VTY lines.

### What you should see

From `show ip access-lists MGMT_ONLY`:

```text
Standard IP access list MGMT_ONLY
    10 permit any
```

From `show running-config | include access-class|transport`:

```text
 access-class MGMT_ONLY in
 transport input ssh
```

`transport input ssh` is already set and `MGMT_ONLY` is already attached to the VTY lines with `access-class MGMT_ONLY in`, but line `10` permits `any` source address.

### Why this matters

Even though remote logins require SSH, `permit any` lets any IP address try to log in instead of limiting access to the management subnet.

## Find the rule that admits every source

Look specifically for `permit any` in the running configuration and view `MGMT_ONLY` again to confirm the exact rule you need to remove.

On EDGE_R:

```
show running-config | include permit any
show ip access-lists MGMT_ONLY
```

### What you should see

From `show running-config | include permit any`:

```text
 10 permit any
```

From `show ip access-lists MGMT_ONLY`:

```text
Standard IP access list MGMT_ONLY
    10 permit any
```

Only one rule exists in `MGMT_ONLY`, and it is `10 permit any`.

### Why this matters

You have confirmed the fault is inside `MGMT_ONLY`, not in how the list is attached to the VTY lines.

## Limit the management list to the management subnet

Edit `MGMT_ONLY` to remove `permit any` and allow only the management subnet (`10.150.99.0/24`, where `MGMT_PC` sits at `10.150.99.100/24`).

On EDGE_R:

```
configure terminal
ip access-list standard MGMT_ONLY
no permit any
permit 10.150.99.0 0.0.0.255
end
```

### How it works

(`configure terminal`, `no`, `end`, `ip access-list standard`, wildcard masks, and the unwritten deny are explained in “I can’t reach the shared folder on the other side”, “I can reach the router, but not the internet”, and “The internet stopped working after the access list changed”.)

- `no permit any` removes the rule that allowed every source. Do not stop after that line—without a replacement `permit`, the hidden deny at the end would block all SSH logins, including from `MGMT_PC`.
- `permit 10.150.99.0 0.0.0.255` replaces it with only the management subnet (`10.150.99.0/24`).

### What you should see

```text
EDGE_R#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE_R(config)#ip access-list standard MGMT_ONLY
EDGE_R(config-std-nacl)#no permit any
EDGE_R(config-std-nacl)#permit 10.150.99.0 0.0.0.255
EDGE_R(config-std-nacl)#end
```

### Why this matters

Replacing `permit any` with the management subnet keeps `access-class MGMT_ONLY in` and SSH working for administrators while refusing every other source automatically.

## Prove that it's fixed

Inspect `MGMT_ONLY` and check all `permit` lines in the running configuration to confirm `permit any` is gone.

On EDGE_R:

```
show ip access-lists MGMT_ONLY
show running-config | include permit
```

### What you should see

From `show ip access-lists MGMT_ONLY`:

```text
Standard IP access list MGMT_ONLY
    10 permit 10.150.99.0, wildcard bits 0.0.0.255
```

Right after that output, `%SYS-5-CONFIG_I` may appear on its own (your timestamp will differ):

```text
*Dec 31 17:32:16.875: %SYS-5-CONFIG_I: Configured from console by console
```

From `show running-config | include permit`:

```text
 10 permit 10.150.99.0 0.0.0.255
 10 permit tcp 10.150.10.0 0.0.0.255 any eq 443
 20 permit tcp 10.150.10.0 0.0.0.255 any eq www
 30 permit icmp 10.150.10.0 0.0.0.255 any
```

The first line is the updated `MGMT_ONLY` entry. The next three lines belong to a different access list (`USER_EGRESS`), so leave them alone. Notice this check only inspects the access list and running configuration—it does not open a live SSH test from `MGMT_PC` or `USER_PC`.

### Why this matters

`MGMT_ONLY` now permits only `10.150.99.0/24` and drops every other source through its implicit deny, closing off broad remote login access.
