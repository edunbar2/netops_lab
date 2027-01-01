# “Our calls break up when one PC is busy”

## See the policy on the user VLAN

Check whether `DIST1` has an input QoS policy on VLAN 10’s subinterface (`Ethernet0/1.10`), where `USER_PC` traffic enters the router.

On DIST1:

```
show policy-map interface Ethernet0/1.10
```

### How it works

(`show policy-map interface <interface>` and `service-policy input` are explained in “Calls sound choppy when the network is busy”, and the trust boundary in the lesson *Why some traffic goes first*.)

- If `show policy-map interface <interface>` prints nothing at all, no QoS policy is attached to that subinterface.

### What you should see

Nothing is printed after the command, and the prompt returns straight to `DIST1#`. That means `Ethernet0/1.10` has no input policy.

### Why this matters

Without an input policy on VLAN 10, `DIST1` accepts whatever DSCP mark `USER_PC` writes into its packets. A PC could mark bulk traffic as voice (`EF`) and compete with real calls.

## Apply the user policy to the user VLAN

Attach the `FROM-USERS` input policy to `Ethernet0/1.10` on `DIST1`.

On DIST1:

```
configure terminal
interface Ethernet0/1.10
service-policy input FROM-USERS
end
```

### How it works

- `FROM-USERS` sends every packet on VLAN 10 through `class-default` and resets its mark to `dscp default` (`0`).

### What you should see

The prompt moves into subinterface configuration mode (`DIST1(config-subif)#`) and returns to `DIST1#` after `end`.

### Why this matters

Because a user PC is untrusted, `DIST1` acts as the trust boundary for VLAN 10 and clears self-assigned priority marks before forwarding traffic toward the WAN.

## Prove that it’s fixed

Check `show policy-map interface Ethernet0/1.10` on `DIST1` again.

On DIST1:

```
show policy-map interface Ethernet0/1.10
```

### What you should see

```text
 Ethernet0/1.10 

  Service-policy input: FROM-USERS

    Class-map: class-default (match-any)  
      1 packets, 62 bytes
      5 minute offered rate 0000 bps, drop rate 0000 bps
      Match: any 
      QoS Set
        dscp default
          Packets marked 1
*Dec 31 17:14:52.369: %SYS-5-CONFIG_I: Configured from console by console
```

(Your packet count, byte count, and timestamp will differ.)

`Ethernet0/1.10` now shows `Service-policy input: FROM-USERS`, matching `any` in `class-default` and applying `QoS Set` / `dscp default`.

### Why this matters

With `FROM-USERS` active on VLAN 10, traffic from `USER_PC` can no longer claim voice priority past `DIST1`.
