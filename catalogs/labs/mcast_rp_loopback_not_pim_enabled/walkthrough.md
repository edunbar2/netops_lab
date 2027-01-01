# “The live video never starts on any screen”

## See what R1_RP has on its RP loopback

Check the running configuration of `Loopback0` on `R1_RP`, and confirm which address is configured as the static Rendezvous Point (RP).

On R1_RP:

```
show running-config interface Loopback0
show ip pim rp mapping
```

### What you should see

(`show ip pim rp mapping` is explained in “Nobody can watch the live video”.)

From `show running-config interface Loopback0` (header lines omitted):

```text
interface Loopback0
 description RP loopback
 ip address 10.120.1.1 255.255.255.255
end
```

From `show ip pim rp mapping`:

```text
PIM Group-to-RP Mappings

Group(s): 224.0.0.0/4, Static
    RP: 10.120.1.1 (?)
```

The static RP for all multicast groups (`224.0.0.0/4`) is `10.120.1.1`, which is `R1_RP`’s `Loopback0`, yet `Loopback0` does not have `ip pim sparse-mode`.

### Why this matters

Even a loopback interface used only as the RP address will not take part in PIM until `ip pim sparse-mode` is enabled on it.

## Enable PIM on the RP loopback

Turn on PIM Sparse Mode on `Loopback0`, then wait about 70 seconds before checking.

On R1_RP:

```
configure terminal
interface Loopback0
ip pim sparse-mode
end
<!-- wait 70 -->
```

### What you should see

(`ip pim sparse-mode` and `%PIM-5-DRCHG` are explained in “The video from head office never reaches our site”.)

The prompt returns to `R1_RP#`. Two log messages appear on their own (shown in the next step). Wait about 70 seconds before checking.

### Why this matters

Enabling PIM on `Loopback0` brings the RP address into PIM Sparse Mode without changing its IP address or touching any other interface.

## Prove that it’s fixed

Check `Loopback0`’s configuration on `R1_RP` again. (This lab does not send live multicast traffic, so the log message and updated interface configuration confirm the fix.)

On R1_RP:

```
show running-config interface Loopback0
```

### What you should see

These log messages appeared on their own right after the change (your timestamps will differ):

```text
*Dec 31 08:40:51.447: %SYS-5-CONFIG_I: Configured from console by console
*Dec 31 08:40:51.944: %PIM-5-DRCHG: DR change from neighbor 0.0.0.0 to 10.120.1.1 on interface Loopback0
```

From `show running-config interface Loopback0` (header lines omitted):

```text
interface Loopback0
 description RP loopback
 ip address 10.120.1.1 255.255.255.255
 ip pim sparse-mode
end
```

`R1_RP` elected itself (`10.120.1.1`) as the Designated Router on `Loopback0`, and `ip pim sparse-mode` is now present on the interface.

### Why this matters

With PIM enabled on `Loopback0`, `R1_RP` can run RP duties for `10.120.1.1` across `224.0.0.0/4`.
