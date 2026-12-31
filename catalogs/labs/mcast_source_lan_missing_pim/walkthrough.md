# “The studio cameras never show up on the screens”

## See the source-facing interface on R3

Check the configuration of `Ethernet0/1` (toward the source LAN), which interfaces are running PIM, the PIM neighbors, and `Ethernet0/0` (toward `R1_RP`) for comparison.

On R3_SOURCE:

```
show running-config interface Ethernet0/1
show ip pim interface
show ip pim neighbor
show running-config interface Ethernet0/0
```

### How it works

- `show ip pim interface` lists only interfaces that have PIM enabled.
- `Ver/Mode` shows the PIM version and mode (`v2/S` means PIMv2 Sparse Mode).
- `Nbr Count` is the number of PIM neighbors heard on that interface.
- `Query Intvl` is how often (in seconds) PIM sends hello messages.
- `DR Prior` and `DR` show this router’s DR priority and the elected Designated Router IP on that link.

### What you should see

In `show running-config interface Ethernet0/1` (the header lines are omitted):

```text
interface Ethernet0/1
 description source LAN
 ip address 10.120.30.1 255.255.255.0
end
```

In `show ip pim interface`:

```text
Address          Interface                Ver/   Nbr    Query  DR         DR
                                          Mode   Count  Intvl  Prior
10.120.13.2      Ethernet0/0              v2/S   1      30     1          10.120.13.2
10.120.34.1      Ethernet0/2              v2/S   1      30     1          10.120.34.2
```

In `show ip pim neighbor` (the `Mode:` legend is omitted):

```text
Neighbor          Interface                Uptime/Expires    Ver   DR
Address                                                            Prio/Mode
10.120.13.1                             Ethernet0/0              00:01:17/00:01:26 v2    1 / S P G
10.120.34.2                             Ethernet0/2              00:01:15/00:01:27 v2    1 / DR S P G
```

In `show running-config interface Ethernet0/0` (the header lines are omitted):

```text
interface Ethernet0/0
 description to R1_RP
 ip address 10.120.13.2 255.255.255.252
 ip pim sparse-mode
end
```

Both core links (`Ethernet0/0` and `Ethernet0/2`) run PIM and have neighbors, while `Ethernet0/1` (the source LAN) is missing from `show ip pim interface` and lacks `ip pim sparse-mode`. Your timers will differ.

### Why this matters

The first-hop router beside a source only accepts multicast traffic and registers it with the RP on interfaces where PIM is enabled.

## Add PIM to the source LAN

Turn on PIM Sparse Mode on `R3_SOURCE`’s `Ethernet0/1`, then wait about 70 seconds.

On R3_SOURCE:

```
configure terminal
interface Ethernet0/1
ip pim sparse-mode
end
<!-- wait 70 -->
```

### What you should see

(`ip pim sparse-mode` and `%PIM-5-DRCHG` are explained in “The video from head office never reaches our site”.)

The prompt returns to `R3_SOURCE#`. The `%SYS-5-CONFIG_I` and `%PIM-5-DRCHG` messages appear (shown in the next step).

### Why this matters

Adding PIM on `Ethernet0/1` brings the source-facing LAN into the multicast domain without touching the core links.

## Prove that it’s fixed

After waiting about 70 seconds, list the PIM interfaces on `R3_SOURCE` again. (This lab does not send multicast traffic, so this state check confirms the interface is enabled.)

On R3_SOURCE:

```
show ip pim interface
```

### What you should see

These log messages appeared on their own after the change (your timestamps will differ):

```text
*Dec 31 08:37:49.520: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 08:37:50.183: %PIM-5-DRCHG: DR change from neighbor 0.0.0.0 to 10.120.30.1 on interface Ethernet0/1
```

In `show ip pim interface`:

```text
Address          Interface                Ver/   Nbr    Query  DR         DR
                                          Mode   Count  Intvl  Prior
10.120.13.2      Ethernet0/0              v2/S   1      30     1          10.120.13.2
10.120.34.1      Ethernet0/2              v2/S   1      30     1          10.120.34.2
10.120.30.1      Ethernet0/1              v2/S   0      30     1          10.120.30.1
```

`Ethernet0/1` now appears with `v2/S` and `R3_SOURCE` itself (`10.120.30.1`) as `DR`. A `Nbr Count` of `0` is expected because only the source host (`SOURCE_A`) sits on that LAN, not another PIM router.

### Why this matters

`R3_SOURCE` now runs PIM on its source-facing LAN as well as both core links.
