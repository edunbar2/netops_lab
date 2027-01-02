# “A port on ACCESS1 never comes back on its own”

## See what ACCESS1 does about a port that breaks its rule

Check whether any port is currently `err-disabled`, then inspect `ACCESS1`’s automatic recovery settings.

On ACCESS1:

```
show interfaces status err-disabled
show errdisable recovery
```

### How it works

(`show interfaces status err-disabled` is explained in “My desk port died after I plugged in a small switch”, and automatic recovery after an `err-disabled` shutdown in *How a switch port protects itself*.)

- `show errdisable recovery` prints every reason a switch can put a port into `err-disabled`, along with whether automatic recovery (`Timer Status`) is `Enabled` or `Disabled` for each one.
- `Timer interval` is how long (in seconds) the switch waits before trying to bring a recovered port back up.
- `Interfaces that will be enabled at the next timeout:` lists ports currently waiting on that timer.

### What you should see

`show interfaces status err-disabled` prints nothing and returns straight to the `ACCESS1#` prompt, so no port is `err-disabled` right now.

From `show errdisable recovery`:

```text
ErrDisable Reason            Timer Status
-----------------            --------------
...
bpduguard                    Disabled
...
psecure-violation            Disabled
...
Timer interval: 300 seconds

Interfaces that will be enabled at the next timeout:
```

- Every reason in the full output—including `bpduguard` and `psecure-violation`—says `Disabled`.
- `Timer interval` is already `300 seconds`.

### Why this matters

Because automatic recovery is disabled for every cause, any port shut down by a BPDU Guard or port-security violation stays off until someone restarts it by hand.

## Look at the rules that turn a port off

Check the security settings on `Gi0/2` and search the running configuration for any `errdisable` lines.

On ACCESS1:

```
show running-config interface Gi0/2
show running-config | include errdisable
```

### What you should see

(`show running-config interface` is explained in “Since I moved desks, nothing works”, and `| include` in “Which router is this switch connected to?”.)

From `show running-config interface Gi0/2`, leaving out the header lines and `!`:

```text
interface GigabitEthernet0/2
...
 switchport port-security violation restrict
 switchport port-security
...
 spanning-tree bpduguard enable
```

`show running-config | include errdisable` prints nothing at all—no `errdisable recovery` lines are configured.

- `Gi0/2` has both `spanning-tree bpduguard enable` (which puts the port into `err-disabled` if a BPDU arrives) and `switchport port-security`. Even though `Gi0/2` uses `violation restrict`, ports using port security’s default `shutdown` mode also trigger `psecure-violation`.

### Why this matters

Confirming there are no `errdisable` lines in the running configuration shows both recovery causes are missing, not hidden behind a different interval.

## Turn the timer on for both reasons

Enable automatic recovery for `psecure-violation` and `bpduguard`.

On ACCESS1:

```
configure terminal
errdisable recovery cause psecure-violation
errdisable recovery cause bpduguard
end
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `errdisable recovery cause <reason>` turns on the recovery timer for one specific cause only, so other fault types stay off until checked.
- The switch already uses the default `300` second timer interval, so you do not need to change `errdisable recovery interval`.

### What you should see

```text
ACCESS1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
ACCESS1(config)#errdisable recovery cause psecure-violation
ACCESS1(config)#errdisable recovery cause bpduguard
ACCESS1(config)#end
```

### Why this matters

Enabling only `psecure-violation` and `bpduguard` lets `ACCESS1` recover from those two access-port rules after `300` seconds without blindly re-enabling ports shut down for unrelated faults.

## Prove that it’s fixed

Check `show errdisable recovery` and the `errdisable` lines in the running configuration, then confirm `USER_PC` still reaches its gateway.

On ACCESS1:

```
show errdisable recovery
show running-config | include errdisable
```

On USER_PC:

```
ping -c 4 10.130.10.1
```

### What you should see

From `show errdisable recovery`, keeping the changed lines and timer:

```text
ErrDisable Reason            Timer Status
-----------------            --------------
...
bpduguard                    Enabled
...
psecure-violation            Enabled
...
Timer interval: 300 seconds
```

(The other reasons remain `Disabled`.) A `%SYS-5-CONFIG_I: Configured from console by console` line may appear right after.

From `show running-config | include errdisable`:

```text
errdisable recovery cause bpduguard
errdisable recovery cause psecure-violation
```

Because `300` seconds is the default interval, IOS only displays the two `cause` lines.

From `USER_PC`:

```text
...
4 packets transmitted, 4 packets received, 0% packet loss
```

All four replies return with `0% packet loss`.

### Why this matters

Both `bpduguard` and `psecure-violation` now show `Enabled` with a `300` second recovery timer, and normal user connectivity is unaffected.
