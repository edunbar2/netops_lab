# “Our monitoring tool asks R1 and gets no answer”

## See what R1 answers

Check the SNMP community string configured on `R1`, both in `show snmp community` and in the running configuration.

On R1:

```
show snmp community
show running-config | include snmp-server community
```

### How it works

(SNMP, community strings, `RO`, and `show snmp community` are explained in “The monitoring page says the router is down” and the lesson *How devices report what they do*.)

- An ACL number at the end of `snmp-server community ... RO 70` (shown as `access-list: 70` in `show snmp community`) restricts which hosts are allowed to use that community string.
- No router command tells you what community string the monitoring tool expects. Here you get the expected string, `LABRO`, from the ticket documentation or the lab hints (Hint 1 states that monitoring uses `LABRO`).

### What you should see

From `show snmp community`:

```text
Community name: WRONGRO
Community Index: WRONGRO
Community SecurityName: WRONGRO
storage-type: nonvolatile	 active	access-list: 70
```

From `show running-config | include snmp-server community`:

```text
snmp-server community WRONGRO RO 70
```

`R1` is configured with `WRONGRO` instead of the expected `LABRO`, and it ties that community to ACL `70`.

### Why this matters

SNMPv2c community strings must match letter for letter; when they do not, `R1` ignores the poll without returning an error.

## Compare with the ACL that allows the collector

Before changing the community, check ACL `70` to confirm it is not also blocking the collector.

On R1:

```
show access-lists 70
```

### What you should see

```text
Standard IP access list 70
    10 permit 10.70.100.0, wildcard bits 0.0.0.255
```

(`show access-lists` and wildcard masks are explained in “I can reach the router, but not the internet”.)

ACL `70` already permits `10.70.100.0/24` (the management/collector subnet).

### Why this matters

Because ACL `70` allows the collector subnet, the wrong community string is the only fault you need to fix—and you should keep `70` attached when you re-enter the community.

## Restore the expected community string

Remove `WRONGRO` and configure `LABRO` with `RO` and ACL `70`.

On R1:

```
configure terminal
no snmp-server community WRONGRO RO 70
snmp-server community LABRO RO 70
end
```

### What you should see

After `end`, two log lines confirm the SNMP agent restarted and saved the change (your timestamps will differ):

```text
*Dec 31 14:54:58.996: %SNMP-5-WARMSTART: SNMP agent on host R1 is undergoing a warm start
*Dec 31 14:54:59.917: %SYS-5-CONFIG_I: Configured from console by console
```

### Why this matters

Replacing `WRONGRO` with `LABRO RO 70` restores the expected read-only community while keeping the ACL restriction in place.

## Prove that it’s fixed

Check `show snmp community` on `R1`.

On R1:

```
show snmp community
```

### What you should see

```text
Community name: LABRO
Community Index: LABRO
Community SecurityName: LABRO
storage-type: nonvolatile	 active	access-list: 70
```

`WRONGRO` is gone, `LABRO` is active, and `access-list: 70` is still attached. This lab does not run an SNMP polling tool from `COLLECTOR`, so this check confirms `R1`’s community string now matches what monitoring expects.

### Why this matters

`R1` now matches the documented `LABRO` string while staying restricted to ACL `70`.
