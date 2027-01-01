# “The polling job gets silence from our edge router”

## See the community on EDGE1

Check which SNMP community string is configured on `EDGE1`.

On EDGE1:

```
show snmp community
```

### What you should see

```text
Community name: WRONGRO
Community Index: WRONGRO
Community SecurityName: WRONGRO
storage-type: nonvolatile	 active
```

(SNMP, community strings, `RO`, and `show snmp community` are explained in “The monitoring page says the router is down”.)

`EDGE1` is configured with `WRONGRO`, not the `LABRO` string the polling workflow expects. Unlike “Our monitoring tool asks R1 and gets no answer”, there is no `access-list:` listed on the `storage-type` line here, so no ACL is attached to this community.

### Why this matters

An SNMPv2c community string must match exactly, including letter case. When the workflow sends `LABRO` and `EDGE1` only accepts `WRONGRO`, the router silently ignores the request.

## Restore the expected community

Remove `WRONGRO` and add the expected read-only community string, `LABRO`.

On EDGE1:

```
configure terminal
no snmp-server community WRONGRO RO
snmp-server community LABRO RO
end
```

### What you should see

The prompt returns to `EDGE1#`, followed by two log lines confirming the SNMP agent restarted and the configuration changed (your timestamps will differ):

```text
*Dec 31 17:29:49.177: %SNMP-5-WARMSTART: SNMP agent on host EDGE1 is undergoing a warm start
*Dec 31 17:29:50.068: %SYS-5-CONFIG_I: Configured from console by console
```

(Configuration mode and `no` in front of a command are explained in “I can’t reach the shared folder on the other side”.)

### Why this matters

Removing `WRONGRO` with `no snmp-server community WRONGRO RO` and adding `LABRO RO` replaces the wrong community string instead of leaving both active.

## Prove that it’s fixed

Run `show snmp community` on `EDGE1` again.

On EDGE1:

```
show snmp community
```

### What you should see

```text
Community name: LABRO
Community Index: LABRO
Community SecurityName: LABRO
storage-type: nonvolatile	 active
```

`WRONGRO` is gone and `LABRO` is active.

### Why this matters

`EDGE1` now uses the exact read-only community string the assurance workflow expects.
