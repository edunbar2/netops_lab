# “When our main provider link goes down, nothing takes over”

## See the static default route and its track

Check which track objects and tracked routes are configured on `COMPA_EDGE1`, look up the default route, and inspect both track `1` and track `2`.

On COMPA_EDGE1:

```
show running-config | include track
show ip route 0.0.0.0
show track 1
show track 2
```

### How it works

(How IP SLA, track objects, and tracked routes fit together is explained in the lesson *How a router tests a path*. `show track` for IP SLA reachability is explained in “The route we added never shows up”, and `% Network not in table` from `show ip route 0.0.0.0` in “Nothing in the office can get out to the internet”.)

- `show running-config | include track` shows both the `track` definition and any `ip route ... track` line in one place, making it easy to compare the numbers.
- If a route references a track number that does not exist, `show track <num>` prints nothing, and IOS accepts the route command without warning.

### What you should see

From `show running-config | include track`:

```text
track 1 ip sla 1 reachability
ip route 0.0.0.0 0.0.0.0 198.51.100.5 track 2
```

From `show ip route 0.0.0.0`:

```text
% Network not in table
```

From `show track 1`:

```text
Track 1
  IP SLA 1 reachability
  Reachability is Up
    2 changes, last change 00:01:03
  Latest operation return code: OK
  Latest RTT (millisecs) 2
```

`show track 2` prints nothing.

- Track `1` exists, watches IP SLA `1`, and is `Up` (`OK`, `2` ms RTT)—yet it has no `Tracked by:` section because nothing references it.
- The static default route points to `track 2`, which does not exist, so `COMPA_EDGE1` does not install it and `show ip route 0.0.0.0` reports `% Network not in table`.

### Why this matters

The IP SLA probe itself is already healthy. The only broken link in the chain is the track number on the static default route.

## Fix the tracked object on the default route

Remove the default route referencing `track 2` and add it back referencing `track 1`. Wait about 70 seconds after returning to `COMPA_EDGE1#` before checking.

On COMPA_EDGE1:

```
configure terminal
no ip route 0.0.0.0 0.0.0.0 198.51.100.5 track 2
ip route 0.0.0.0 0.0.0.0 198.51.100.5 track 1
end
<!-- wait 70 -->
```

### How it works

- `no ip route 0.0.0.0 0.0.0.0 198.51.100.5 track 2` deletes the route tied to the missing object `2`.
- `ip route 0.0.0.0 0.0.0.0 198.51.100.5 track 1` installs the same default route tied to the existing `track 1`.

### What you should see

The prompt returns to `COMPA_EDGE1#`. Wait about 70 seconds before running the verification commands.

### Why this matters

Pointing the route to `track 1` ties the default route to the live IP SLA `1` reachability probe without changing the probe or the next hop.

## Prove that it’s fixed

Check the running configuration lines mentioning `track`, inspect `track 1`, and look up the default route again.

On COMPA_EDGE1:

```
show running-config | include track
show track 1
show ip route 0.0.0.0
```

### What you should see

After waiting on `COMPA_EDGE1`, this message appears by itself (your timestamp will differ):

```text
*Dec 31 15:05:31.298: %SYS-5-CONFIG_I: Configured from console by console
```

From `show running-config | include track`:

```text
track 1 ip sla 1 reachability
ip route 0.0.0.0 0.0.0.0 198.51.100.5 track 1
```

From `show track 1`:

```text
Track 1
  IP SLA 1 reachability
  Reachability is Up
    2 changes, last change 00:02:20
  Latest operation return code: OK
  Latest RTT (millisecs) 2
  Tracked by:
    Static IP Routing 0
```

From `show ip route 0.0.0.0`:

```text
Routing entry for 0.0.0.0/0, supernet
  Known via "static", distance 1, metric 0, candidate default path
  Routing Descriptor Blocks:
  * 198.51.100.5
      Route metric is 0, traffic share count is 1
```

The configuration numbers now match (`track 1`), `show track 1` lists `Tracked by: Static IP Routing 0`, and the default route (`0.0.0.0/0`) is installed via `198.51.100.5`.

### Why this matters

With the route watching the real track object, `COMPA_EDGE1` installs the primary default route while IP SLA `1` succeeds and withdraws it automatically if the probe fails.
