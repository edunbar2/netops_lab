# “Calls carry the right mark, yet miss their class”

## See what the VOICE class matches

Inspect the `VOICE` class map on `DIST1` to check which DSCP mark it looks for.

On DIST1:

```
show class-map VOICE
```

### How it works

(DSCP `EF` and classification are explained in the lesson *Why some traffic goes first*, and `af41 (34)` as video’s mark in “Traffic rules exist, but the WAN path ignores them”.)

- `show class-map <name>` prints one class map’s ID number, match mode (`match-any` means any listed condition matches), and its `Match` lines.

### What you should see

```text
 Class Map match-any VOICE (id 1)
   Match   dscp af41 (34)
```

`VOICE` is matching `dscp af41 (34)`, which is video’s mark, instead of `dscp ef (46)`.

### Why this matters

Because `VOICE` looks for `af41`, voice packets marked `ef` miss the `VOICE` class completely and fall through to `class-default`, so they do not get strict-priority treatment.

## Match EF instead of AF41

Remove `match dscp af41` from class map `VOICE` and add `match dscp ef`.

On DIST1:

```
configure terminal
class-map match-any VOICE
no match dscp af41
match dscp ef
end
```

### How it works

- `class-map match-any VOICE` opens class-map configuration mode (`DIST1(config-cmap)#`).
- `no match dscp af41` removes the wrong match first. Because the class uses `match-any`, leaving `af41` behind would keep matching video packets as voice.
- `match dscp ef` tells `VOICE` to match DSCP `ef` (`46`).

### What you should see

The prompt moves into `DIST1(config-cmap)#` and returns to `DIST1#` after `end`.

### Why this matters

Changing only the `match` line fixes voice classification without modifying `WAN-EDGE-OUT` or any other class map.

## Prove that it’s fixed

Check both the `VOICE` class map and the `WAN-EDGE-OUT` policy map on `DIST1`.

On DIST1:

```
show class-map VOICE
show policy-map WAN-EDGE-OUT
```

### What you should see

From `show class-map VOICE`:

```text
 Class Map match-any VOICE (id 1)
   Match   dscp ef (46)
```

This message appeared by itself right after `show class-map VOICE` (your timestamp will differ):

```text
*Dec 31 17:30:27.604: %SYS-5-CONFIG_I: Configured from console by console
```

From `show policy-map WAN-EDGE-OUT`:

```text
  Policy Map WAN-EDGE-OUT
    Class VOICE
      priority 20 (%)
    Class VIDEO
      bandwidth 25 (%)
    Class CRITICAL-DATA
      bandwidth 20 (%)
    Class class-default
      fair-queue
```

`VOICE` now matches `dscp ef (46)`, and `show policy-map WAN-EDGE-OUT` confirms it still holds `priority 20 (%)` while the other classes (`VIDEO`, `CRITICAL-DATA`, and `class-default`) remain unchanged.

### Why this matters

Voice traffic carrying `EF` now enters the `VOICE` class and receives strict-priority queuing on the WAN link.
