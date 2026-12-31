# “My PC got an address that belongs to IT”

## See which address USER got

Addresses `192.168.50.1` through `192.168.50.20` are reserved for network equipment, not users. Check which address USER currently has on `eth0`.

On USER:

```
ip addr show eth0
```

### How it works

(`ip addr show eth0` is explained in “I can print, but no websites open”.)

- **DHCP** (Dynamic Host Configuration Protocol) hands out IP addresses and network settings automatically from a pool so you do not have to type them on every device. (The lesson “How devices get an address” explains the four DORA steps, pools, leases, and excluded addresses.)

### What you should see

From `ip addr show eth0`, showing only the `inet` line:

```text
    inet 192.168.50.2/24 scope global eth0
```

USER received `192.168.50.2/24`, which falls inside the reserved `192.168.50.1` to `192.168.50.20` range.

### Why this matters

If a PC receives an address reserved for routers or servers, two devices can end up using the same address and break each other’s connection.

## Look at what EDGE may give away

Check EDGE’s DHCP configuration and its table of active leases.

On EDGE:

```
show running-config | section dhcp
show ip dhcp binding
```

### How it works

(`| section` is explained in “The new branch can’t reach head office”.)

- `show ip dhcp binding` lists every address the router has currently leased out, plus the client ID/hardware address, expiration time, lease type, state, and interface.

### What you should see

From `show running-config | section dhcp`:

```text
ip dhcp pool USERS
 network 192.168.50.0 255.255.255.0
 default-router 192.168.50.1
 dns-server 1.1.1.1
```

There is no `ip dhcp excluded-address` line anywhere, so EDGE may hand out any address in `192.168.50.0/24` (skipping its own `.1`).

From `show ip dhcp binding`, keeping the key columns (leaving out `Lease expiration` and `Type` so the table fits):

```text
IP address      Client-ID/         State   Interface
192.168.50.2    0102.42a1.8c73.00  Active  Ethernet0/0
```

The omitted columns show `Dec 30 2026 12:35 PM` and `Automatic`. EDGE actively leased `192.168.50.2` to USER on `Ethernet0/0`.

### Why this matters

Without excluded addresses, EDGE started handing out addresses right at the bottom of the subnet (`.2`).

## Keep the reserved addresses out

Exclude `192.168.50.1` through `192.168.50.20` on EDGE, then clear the existing lease table so EDGE forgets `192.168.50.2`.

On EDGE:

```
configure terminal
ip dhcp excluded-address 192.168.50.1 192.168.50.20
end
clear ip dhcp binding *
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `ip dhcp excluded-address 192.168.50.1 192.168.50.20` tells DHCP never to lend out any address from `.1` through `.20`, inclusive. It sits at global config level (`EDGE(config)#`), outside the pool.
- `clear ip dhcp binding *` deletes all current DHCP leases on EDGE (`*` means all). Without clearing it, EDGE would remember `.2` as USER’s active lease.

### What you should see

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#ip dhcp excluded-address 192.168.50.1 192.168.50.20
EDGE(config)#end
EDGE#clear ip dhcp binding *
```

The `%SYS-5-CONFIG_I` message appears afterward, only noting that the configuration changed.

### Why this matters

EDGE will now skip `.1` through `.20` for new leases, and clearing the old binding stops it from keeping `.2` tied to USER.

## Ask for a new address

Have USER request a fresh DHCP lease on `eth0`. After the command finishes, wait about 10 seconds before checking.

On USER:

```
udhcpc -i eth0 -n -q
<!-- wait 10 -->
```

### How it works

- `udhcpc` is the small DHCP client built into this Alpine Linux PC.
- `-i eth0` tells it which network port to use.
- `-n` exits right away if no DHCP server answers, instead of retrying forever.
- `-q` quits once it gets a lease (so your prompt comes back).

### What you should see

```text
udhcpc: started, v1.37.0
udhcpc: broadcasting discover
udhcpc: broadcasting select for 192.168.50.21, server 192.168.50.1
udhcpc: lease of 192.168.50.21 obtained from 192.168.50.1, lease time 86400
```

You can see the DHCP steps happen: USER broadcasts a discover, selects `192.168.50.21` from `192.168.50.1`, and receives an `86400`-second (24-hour) lease.

### Why this matters

USER now gets the very first address above the excluded range: `192.168.50.21`.

## Prove that it's fixed

Check USER’s IP address and EDGE’s DHCP binding table.

On USER:

```
ip addr show eth0
```

On EDGE:

```
show ip dhcp binding
```

### What you should see

From USER’s `ip addr show eth0`, showing only the `inet` line:

```text
    inet 192.168.50.21/24 scope global eth0
```

From EDGE’s `show ip dhcp binding`, leaving out `Lease expiration` (`Dec 30 2026 12:36 PM`) and `Type` (`Automatic`):

```text
IP address      Client-ID/         State   Interface
192.168.50.21   0102.42a1.8c73.00  Active  Ethernet0/0
```

Both USER and EDGE agree that USER’s active lease is now `192.168.50.21`—outside the reserved range `192.168.50.1` to `192.168.50.20`.

### Why this matters

The reserved range is now protected for network gear, and users receive addresses starting at `.21`.
