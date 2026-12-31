# RHEL9 Guided Build: rsyslog Remote Forwarding and Queue Hardening

## Start the collector

In this lab, `COLLECTOR` (`10.150.50.50`) does not run a full syslog server by default. Start a TCP listener on port `514` that appends incoming logs to `/tmp/lab-syslog.log`, then confirm it is listening with `netstat -ltn`.

On COLLECTOR:

```
nc -lk -p 514 -e sh -c 'cat >> /tmp/lab-syslog.log' &
netstat -ltn
```

### How it works

- `nc -lk -p 514 -e sh -c 'cat >> /tmp/lab-syslog.log' &`: `-l` listens, `-k` keeps listening after each connection closes, `-p 514` picks port `514`, `-e` passes each connection to a command that appends (`>>`) text to `/tmp/lab-syslog.log`, and `&` runs it in the background so your prompt returns (press Enter if job text covers it).
- `netstat -ltn`: lists listening (`-l`) TCP (`-t`) ports by number (`-n`).

### What you should see

`COLLECTOR` shows port `514` in the `LISTEN` state.

## Record the starting state

Send a test syslog message from `RHEL9_SRV` and check both the local log and `COLLECTOR` to confirm nothing is forwarded yet.

On RHEL9_SRV:

```
logger -p local0.notice before-forwarding
sudo tail -n 5 /var/log/messages
```

On COLLECTOR:

```
tail /tmp/lab-syslog.log
```

### How it works

- `logger -p local0.notice` sends a test syslog message with facility `local0` (reserved for local apps) and severity `notice` (level 5; in syslog, lower numbers are more severe).
- `/var/log/messages` is where `rsyslog` stores standard system logs locally on RHEL 9.

### What you should see

`before-forwarding` appears at the end of `/var/log/messages` on `RHEL9_SRV`. On `COLLECTOR`, “No such file or directory” is normal because nothing has been forwarded yet.

## Write the forwarding rule

Create `/etc/rsyslog.d/50-lab-forward.conf` with the two selectors and an `omfwd` action over TCP to `COLLECTOR` (`10.150.50.50:514`). Put the queue and retry settings inside the same action, because they apply only to that action. Then inspect the file with `cat`.

On RHEL9_SRV:

```
cat /etc/rsyslog.d/50-lab-forward.conf
```

### How it works

- Putting the rule in `/etc/rsyslog.d/50-lab-forward.conf` keeps custom rules separate from `/etc/rsyslog.conf`; `rsyslog` loads `.conf` files there in alphabetical order.
- `local0.notice;authpriv.warning` selects `local0` messages at `notice` (level 5) or more severe (`0`–`5`), and `authpriv` messages at `warning` (level 4) or more severe (`0`–`4`).
- `action(type="omfwd" ...)` uses rsyslog’s forwarding module to send over TCP to `10.150.50.50:514`.
- `queue.type="LinkedList"` paired with `queue.filename="lab_forward"` creates a disk-assisted queue: messages stay in memory first, and overflow or shutdown backlogs spill to files starting with `lab_forward` in `/var/lib/rsyslog`.
- `queue.maxDiskSpace="100m"` caps disk use at 100 MB, and `queue.saveOnShutdown="on"` saves queued messages when `rsyslog` stops.
- `action.resumeRetryCount="-1"` retries forever, every `10` seconds (`action.resumeInterval="10"`).
- `sudo tee ... >/dev/null <<'EOF'` writes the block into a root-owned file (shell `>` redirection does not inherit `sudo`). Keep the closing `EOF` alone at the start of its own line.

### Commands to enter

The queue holds messages while the collector is away, and the retry count of -1 means that rsyslog never gives up.

On RHEL9_SRV:

```
sudo tee /etc/rsyslog.d/50-lab-forward.conf >/dev/null <<'EOF'
local0.notice;authpriv.warning action(type="omfwd" target="10.150.50.50" port="514" protocol="tcp"
  queue.type="LinkedList" queue.filename="lab_forward" queue.maxDiskSpace="100m" queue.saveOnShutdown="on"
  action.resumeRetryCount="-1" action.resumeInterval="10")
EOF
```

### What you should see

The file contains one action with all of the required settings.

## Check the syntax and restart

Always check `rsyslog`’s syntax before restarting — a typo can stop logging altogether. `-N1` validates the configuration without restarting the running service. Then restart `rsyslog`, send `forwarding-works`, and read `COLLECTOR`’s log.

On RHEL9_SRV:

```
sudo rsyslogd -N1
sudo systemctl restart rsyslog
logger -p local0.notice forwarding-works
```

On COLLECTOR:

```
tail -n 5 /tmp/lab-syslog.log
```

### What you should see

The validation run reports no errors and `forwarding-works` arrives on `COLLECTOR`.

## Simulate an outage

Stop the listener on `COLLECTOR` and send ten numbered messages (`outage-1` through `outage-10`) from `RHEL9_SRV`, one second apart. Losing the first one or two is expected, because plain TCP syslog notices a closed connection only when it tries to write to it.

On COLLECTOR:

```
kill %1
```

On RHEL9_SRV:

```
for i in $(seq 1 10); do logger -p local0.notice outage-$i; sleep 1; done
sudo journalctl -u rsyslog -n 20 --no-pager
```

### How it works

- `kill %1` stops background job `1` in this same console session. If it says there is no such job, run `jobs` to see the job number, or stop the listener with `pkill nc`.
- `for i in $(seq 1 10); do logger -p local0.notice outage-$i; sleep 1; done` sends `outage-1` through `outage-10`, pausing 1 second between messages.

### What you should see

`journalctl` shows `rsyslog` reporting that the forwarding action is suspended because `10.150.50.50:514` is unreachable.

## See the queue on disk

Because ten small messages fit in memory, the queue stays in RAM until `rsyslog` stops. Restart `rsyslog` during the outage so `queue.saveOnShutdown="on"` flushes the queue to disk, then check `/var/lib/rsyslog`.

On RHEL9_SRV:

```
sudo systemctl restart rsyslog
sudo ls -l /var/lib/rsyslog
```

### What you should see

One or more files starting with `lab_forward` exist in `/var/lib/rsyslog`.

## Restore the collector

Start the listener on `COLLECTOR` again using the first box. Wait about 30 seconds for `rsyslog`’s 10-second retry timer to reconnect and drain the queue, then run the second box. If some messages have not arrived yet, wait another 15 seconds and repeat `grep`.

On COLLECTOR:

```
nc -lk -p 514 -e sh -c 'cat >> /tmp/lab-syslog.log' &
<!-- wait 30 -->
```

On COLLECTOR:

```
grep outage /tmp/lab-syslog.log
```

### What you should see

The queued `outage-*` messages arrive in `/tmp/lab-syslog.log`, missing at most the first one or two from when the connection dropped.
