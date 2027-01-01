# “Logging in to AUTO_R1 works, but my tool can’t connect”

## See the problem for yourself

Test both SSH (port `22`) and NETCONF (port `830`) from `AUTOMATION_WS` to `AUTO_R1` (`10.90.100.1`).

On AUTOMATION_WS:

```
nc -zvv -w 3 10.90.100.1 22; echo exit=$?
nc -zvv -w 3 10.90.100.1 830; echo exit=$?
```

### How it works

(`nc -vz -w 3` is explained in “We blocked that traffic, but it still gets through”, and the difference between SSH port `22` and NETCONF port `830` is explained in “What RESTCONF and NETCONF do”.)

- Adding a second `v` (`-zvv`) prints `sent 0, rcvd 0` along with the connection result.
- `; echo exit=$?` prints the exit status of `nc`: `0` means the command succeeded (the port opened), and `1` means it failed.

### What you should see

```text
/ # nc -zvv -w 3 10.90.100.1 22; echo exit=$?
10.90.100.1 (10.90.100.1:22) open
sent 0, rcvd 0
exit=0
/ # nc -zvv -w 3 10.90.100.1 830; echo exit=$?
nc: 10.90.100.1 (10.90.100.1:830): Connection refused
sent 0, rcvd 0
exit=1
```

Port `22` is `open` (`exit=0`), while port `830` answers `Connection refused` (`exit=1`).

### Why this matters

You can reach `AUTO_R1` over SSH, so the network path is healthy. The failure is limited to TCP port `830`, which means the NETCONF service itself is not listening.

## Find where the fault is

Check whether `netconf-yang` appears in `AUTO_R1`’s running configuration.

On AUTO_R1:

```
show running-config | include hostname|netconf
```

### How it works

(`| include` and `|` meaning “or” are explained in “Which router is this switch connected to?” and “My PC is plugged in, but nothing loads”.)

Including `hostname` makes sure the router prints at least one line so you know the filter ran instead of returning empty output by mistake.

### What you should see

```text
AUTO_R1#show running-config | include hostname|netconf
hostname AUTO_R1
```

Only `hostname AUTO_R1` appears. There is no `netconf-yang` line, so NETCONF is turned off.

### Why this matters

Having normal SSH access working does not turn on NETCONF. Until `netconf-yang` is configured, the router listens on port `22` but refuses connections on port `830`.

## Make the fix

Turn on `netconf-yang` on `AUTO_R1`. Wait about 60 seconds after `end` so the service finishes starting and opens port `830`.

On AUTO_R1:

```
configure terminal
netconf-yang
end
<!-- wait 60 -->
```

### How it works

(Configuration mode and `end` are explained in “I can’t reach the shared folder on the other side”.)

`netconf-yang` enables the NETCONF/YANG process on IOS XE so it accepts sessions on TCP port `830`.

### What you should see

```text
AUTO_R1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
AUTO_R1(config)#netconf-yang
AUTO_R1(config)#end
```

The prompt returns to `AUTO_R1#`.

### Why this matters

The NETCONF service can take up to a minute to start listening on port `830`. Waiting first prevents a false negative when you test.

## Prove that it's fixed

Repeat both port checks from `AUTOMATION_WS`.

On AUTOMATION_WS:

```
nc -zvv -w 3 10.90.100.1 22; echo exit=$?
nc -zvv -w 3 10.90.100.1 830; echo exit=$?
```

### What you should see

```text
/ # nc -zvv -w 3 10.90.100.1 22; echo exit=$?
10.90.100.1 (10.90.100.1:22) open
sent 0, rcvd 0
exit=0
/ # nc -zvv -w 3 10.90.100.1 830; echo exit=$?
10.90.100.1 (10.90.100.1:830) open
sent 0, rcvd 0
exit=0
```

Both port `22` and port `830` now show `open` and `exit=0`.

### Why this matters

SSH still works, and the same port `830` test that was refused now succeeds. Turning on `netconf-yang` fixed the problem.
