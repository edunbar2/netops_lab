# RHEL9 Guided Build: rsyslog Remote Forwarding and Queue Hardening

## Start the collector

On COLLECTOR, start a TCP listener on port 514 that writes to a file. `-l` listens, `-k` keeps listening after each connection closes, `-p 514` picks port 514, `-e` hands each connection to a small command, and `&` runs it in the background so your prompt returns (press Enter if job text covers it). `netstat -ltn` lists listening (`-l`) TCP (`-t`) ports by number (`-n`).

On COLLECTOR:

```
nc -lk -p 514 -e sh -c 'cat >> /tmp/lab-syslog.log' &
netstat -ltn
```

### What you should see

COLLECTOR listens on port 514.

## Record the starting state

Send a test syslog message (`-p local0.notice` sets facility `local0` and severity `notice`) and check where it goes.

On RHEL9_SRV:

```
logger -p local0.notice before-forwarding
sudo tail -n 5 /var/log/messages
```

On COLLECTOR:

```
tail /tmp/lab-syslog.log
```

### What you should see

The message is in the local log only. On COLLECTOR, “No such file or directory” is normal at this point.

## Write the forwarding rule

Create the configuration file with the two selectors and an omfwd action over TCP. Put the queue and retry settings in the same action, because they apply to that action only.

On RHEL9_SRV:

```
cat /etc/rsyslog.d/50-lab-forward.conf
```

### How it works

- `local0.notice;authpriv.warning` selects `local0` messages at `notice` or higher severity, and `authpriv` messages at `warning` or higher.
- `action(type="omfwd" ...)` uses rsyslog’s forwarding module to send over TCP to `10.150.50.50:514`.
- `queue.type="LinkedList"` paired with `queue.filename="lab_forward"` creates a disk-assisted queue: messages stay in memory first, and overflow or shutdown backlogs spill to files starting with `lab_forward` in `/var/lib/rsyslog`.
- `queue.maxDiskSpace="100m"` caps disk use at 100 MB, and `queue.saveOnShutdown="on"` saves queued messages when `rsyslog` stops.
- `action.resumeRetryCount="-1"` retries forever, every `10` seconds (`action.resumeInterval="10"`).
- `sudo tee ... >/dev/null <<'EOF'` writes the block into a root-owned file (shell `>` redirection does not inherit `sudo`).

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

Never restart rsyslog with an unchecked file. `-N1` checks the syntax without restarting the running service.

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

The check is clean and `forwarding-works` arrives on `COLLECTOR`.

## Simulate an outage

Stop the listener on COLLECTOR (`%1` means background job 1 from this same console session; if it says there is no such job, check `jobs` or use `pkill nc`) and send ten numbered messages from the server. The first one or two can be lost, because plain TCP syslog notices a closed connection only on a later write.

On COLLECTOR:

```
kill %1
```

On RHEL9_SRV:

```
for i in $(seq 1 10); do logger -p local0.notice outage-$i; sleep 1; done
sudo journalctl -u rsyslog -n 20 --no-pager
```

### What you should see

rsyslog reports that the action is suspended.

## See the queue on disk

A small queue stays in memory until rsyslog stops. Restart rsyslog during the outage, and look for the saved queue.

On RHEL9_SRV:

```
sudo systemctl restart rsyslog
sudo ls -l /var/lib/rsyslog
```

### What you should see

Files that start with lab_forward exist.

## Restore the collector

Start the listener again with the first box. Wait about 30 seconds for the retry, and then send the second box.

On COLLECTOR:

```
nc -lk -p 514 -e sh -c 'cat >> /tmp/lab-syslog.log' &
```

On COLLECTOR:

```
grep outage /tmp/lab-syslog.log
```

### What you should see

The queued messages arrive, except the first one or two.
