# NT Guided Build: Change Window Checkpoint and Rollback

## Record the state before the change

Save the current neighbors, the OSPF cost and the route to 10.255.2.2 in your notes.

On DIST1:

```
show ip ospf neighbor
show ip ospf interface brief
show ip route 10.255.2.2
```

### What you should see

You have the before values to compare against.

## Configure the archive and change log

Set the archive path and the number of copies, enable configuration logging with syslog notification, and set the logging buffer.

On DIST1:

```
show archive
show running-config | section archive
```

### Commands to enter

The archive keeps copies of the configuration to go back to. The change log records what was typed.

On DIST1:

```
configure terminal
logging buffered 64000 informational
archive
log config
logging enable
notify syslog
exit
path flash0:DIST1-archive
maximum 5
end
```

### What you should see

show archive displays the path and a maximum of five copies.

## Take the checkpoint

Run archive config, then note the file name that show archive reports as the most recent one. Use the name from the numbered list. The "next archive file" name contains the literal text <timestamp> and does not exist yet.

On DIST1:

```
archive config
show archive
```

### What you should see

One archive file is listed and you have written down its name.

## Make the planned change

Set the OSPF cost of Gi0/1 to 100. Change nothing else in the window.

On DIST1:

```
show ip ospf interface brief
show archive log config all
```

### Commands to enter

A higher cost makes OSPF prefer the other uplink.

On DIST1:

```
configure terminal
interface GigabitEthernet0/1
ip ospf cost 100
end
```

### What you should see

The new cost is active and the change log shows your commands.

## Check the acceptance criteria

Compare the neighbors and the route with your notes.

On DIST1:

```
show ip ospf neighbor
show ip route 10.255.2.2
```

### What you should see

Two neighbors are FULL and the route uses 10.0.0.5, with metric 12. OSPF needs a few seconds after the change. If the route still shows 10.0.0.13, run `show ip route 10.255.2.2` again.

## Rehearse the rollback

Pretend that a check failed. Run configure replace with the checkpoint file name, and check that the old cost returns. Type the first command yourself, with your file name in place of <checkpoint-file>. The router lists the changes and then asks whether to go on. Answer it in the next step.

On DIST1:

```
configure replace flash0:<checkpoint-file> list
```

### What you should see

The router asks for confirmation before it changes anything:

```text
Enter Y if you are sure you want to proceed. ? [no]:
```

Type y at that prompt. It can take up to a minute, so wait for the prompt to return before you run the next command.

On DIST1:

```
y
<!-- wait 60 -->
```

Now check the cost of Gi0/1.

On DIST1:

```
<!-- shows ^Gi0/1 .* 1 +B?DR -->
show ip ospf interface brief
```

### What you should see

The cost of Gi0/1 is back to 1, as it was before the change.

## Close the change

Apply the change again, repeat the acceptance checks, and save the configuration.

On DIST1:

```
show ip route 10.255.2.2
write memory
show logging
```

### Commands to enter

The rollback removed the new cost, so enter it again before you check and save.

On DIST1:

```
configure terminal
interface GigabitEthernet0/1
ip ospf cost 100
end
```

### What you should see

The accepted change is saved and the log shows the full sequence.
