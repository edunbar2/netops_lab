# “We had an outage, but the log server missed it”

## Read the logging settings

Check EDGE’s logging status and search its running configuration for all `logging` lines.

On EDGE:

```
show logging
show running-config | include logging
```

### How it works

(`show logging` is explained in “The log server shows nothing from this router”, and `| include` in “Which router is this switch connected to?”.)

- Every syslog message has a **severity level** from `0` (most urgent) to `7` (least urgent):
  - `0` emergency, `1` alert, `2` critical, `3` error, `4` warning, `5` notification, `6` informational, `7` debugging.
- In a Cisco log line such as `%LINK-3-UPDOWN`, the middle number (`3`) is the severity, and the word before it (`LINK`) is the **facility** (the part of the router that sent the message).
- A **logging trap level** chooses which messages go to the syslog server: the router sends the chosen level **and every lower (more urgent) number**.

### What you should see

From `show logging`, keeping only the key lines (leaving out the long `Log Buffer` list and inactive sections):

```text
    Trap logging: level critical, 146 message lines logged
        Logging to 192.168.51.200  (udp port 514, audit disabled,
              link up),
              1 message lines logged,
```

From `show running-config | include logging`:

```text
no logging btrace
logging trap critical
logging host 192.168.51.200
 logging synchronous
 logging synchronous
```

- `logging host 192.168.51.200` is already right.
- `logging trap critical` limits remote logs to level `2` (`critical`) and more urgent (`0` and `1`). That drops levels `3` through `7`, including link changes (`%LINK-3-UPDOWN`) and config changes (`%SYS-5-CONFIG_I`).

### Why this matters

EDGE has sent only `1` message line to the log server, because `critical` filters out almost every everyday fault and change event.

## Listen on the log server

Start a temporary UDP port `514` listener on COLLECTOR for `60` seconds so you can catch messages after changing EDGE.

On COLLECTOR:

```
timeout 60 nc -u -l -p 514 > /tmp/syslog.txt &
```

### What you should see

The command returns to your prompt right away while `nc` listens in the background for `60` seconds. (`timeout`, `nc`, and `&` are explained in “The log server shows nothing from this router”.)

### Why this matters

Listening first lets you prove that a level-`5` message now reaches COLLECTOR.

## Send everything except debugging

Lower the trap threshold to `informational` (level `6`), which sends levels `0` through `6` and leaves out only `7` (`debugging`). After `end`, wait about 65 seconds for the listener to finish.

On EDGE:

```
configure terminal
logging trap informational
end
<!-- wait 65 -->
```

### How it works

(Configuration levels and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `logging trap informational` replaces `logging trap critical` so the router sends levels `0` through `6` to `192.168.51.200`.

### What you should see

```text
EDGE#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
EDGE(config)#logging trap informational
EDGE(config)#end
```

The `%SYS-5-CONFIG_I` notice appears afterward (severity `5`, which `critical` used to drop). Wait about 65 seconds before checking COLLECTOR.

### Why this matters

Setting `informational` captures warnings, errors, link changes, and configuration changes without flooding the log server with debugging noise.

## Prove that it's fixed

Print the captured log file on COLLECTOR, then check `show logging` on EDGE.

On COLLECTOR:

```
cat /tmp/syslog.txt
```

On EDGE:

```
show logging
```

### What you should see

From `cat /tmp/syslog.txt`:

```text
<189>147: *Dec 29 12:29:36.324: %SYS-5-CONFIG_I: Configured from console by console[1]+  Terminated                 timeout 60 nc -u -l -p 514 1>/tmp/syslog.txt
```

- In syslog packets, the number inside `< >` combines the **facility** and **severity** using `facility * 8 + severity`.
- Here, `<189>` is facility `23` (`local7`, the router’s default syslog facility) times `8` (`184`) plus severity `5` (`notification`), which matches `%SYS-5-CONFIG_I`.
- Before your change, severity `5` messages were dropped. Now one has arrived on COLLECTOR. (The `[1]+ Terminated` part is just the shell ending `timeout 60 nc`.)

From EDGE’s `show logging`, keeping only the key lines:

```text
    Trap logging: level informational, 147 message lines logged
        Logging to 192.168.51.200  (udp port 514, audit disabled,
              link up),
              2 message lines logged,
```

`Trap logging` now says `level informational`, and the counter to `192.168.51.200` rose from `1` to `2`.

### Why this matters

Both EDGE’s counter and COLLECTOR’s captured `<189>` message prove non-debugging logs are now delivered to the log server.
