# “The log messages show a sender we don’t recognize”

## See where CORE1 sends its log messages from

Check `CORE1`’s logging status and search its running configuration for `logging` lines.

On CORE1:

```
show logging
show running-config | include logging
```

### How it works

(`show logging`, `| include`, and `Logging Source-Interface` are explained in “The log server shows nothing from this router”, “Which router is this switch connected to?”, and “COLLECTOR never sees any of R1’s messages”.)

- `logging source-interface <interface>` tells the router which interface’s IP address to put as the sender address on outgoing syslog packets, instead of picking whichever exit interface the packet leaves through.
- `no logging btrace` and `logging synchronous` control unrelated logging behavior on the router and its console/VTY lines. Leave them alone.

### What you should see

From `show logging`, keeping only the key lines (leaving out the inactive discriminator lines, console/monitor/buffer lines, and the long `Log Buffer` list):

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level informational, 162 message lines logged
        Logging to 10.10.10.101  (udp port 514, audit disabled,
              link up),
              16 message lines logged, 
              0 message lines rate-limited, 
              0 message lines dropped-by-MD, 
              xml disabled, sequence number disabled
              filtering disabled
        Logging Source-Interface:       VRF Name:
        Ethernet0/1                     
```

From `show running-config | include logging`:

```text
no logging btrace
logging source-interface Ethernet0/1
logging host 10.10.10.101
 logging synchronous
 logging synchronous
```

- `CORE1` sends syslog messages to `10.10.10.101` on UDP port `514`, with `Logging Source-Interface` set to `Ethernet0/1`.

### Why this matters

Setting `logging source-interface` to a physical link (`Ethernet0/1`) ties the sender address to that one link. Next, compare `Ethernet0/1`’s IP address with `CORE1`’s loopback address.

## Compare that interface with the loopback

List `CORE1`’s interfaces and IP addresses.

On CORE1:

```
show ip interface brief
```

### What you should see

(`show ip interface brief` is explained in “I can print, but no websites open”.)

Keeping only the assigned interfaces (the unassigned Ethernet and Serial ports are left out):

```text
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            10.0.0.1        YES manual up                    up      
Ethernet0/1            10.0.0.5        YES manual up                    up      
Ethernet0/2            10.0.0.9        YES manual up                    up      
Loopback0              10.255.1.1      YES manual up                    up      
```

- `Ethernet0/1` uses the point-to-point link address `10.0.0.5`.
- `Loopback0` uses `10.255.1.1`.

### Why this matters

A loopback interface stays up as long as the router is running, so its address (`10.255.1.1`) stays consistent regardless of which physical link carries the packets. You have found the cause: `CORE1` is sending logs with `Ethernet0/1` (`10.0.0.5`) instead of `Loopback0` (`10.255.1.1`).

## Send the messages from the loopback

Remove `Ethernet0/1` as the syslog source interface and set `Loopback0` (`Lo0`) instead.

On CORE1:

```
configure terminal
no logging source-interface Ethernet0/1
logging source-interface Lo0
end
```

### How it works

(Configuration levels, `no`, and `end` are explained in “I can’t reach the shared folder on the other side”.)

- `no logging source-interface Ethernet0/1` removes the wrong source interface.
- `logging source-interface Lo0` sets `Loopback0` as the source interface (`Lo0` is short for `Loopback0`, and IOS expands it in the running configuration and `show logging`).

### What you should see

```text
CORE1#configure terminal
Enter configuration commands, one per line.  End with CNTL/Z.
CORE1(config)#no logging source-interface Ethernet0/1
CORE1(config)#logging source-interface Lo0
CORE1(config)#end
```

### Why this matters

Log messages sent to `10.10.10.101` will now carry `CORE1`’s stable loopback address (`10.255.1.1`) instead of `Ethernet0/1`’s link address (`10.0.0.5`).

## Prove that the loopback is now the sender

Check the `logging` lines in the running configuration and `show logging` on `CORE1`.

On CORE1:

```
show running-config | include logging
show logging
```

### What you should see

A `%SYS-5-CONFIG_I: Configured from console by console` line may appear right before `no logging btrace`; ignore it when reading the configuration lines.

From `show running-config | include logging`:

```text
no logging btrace
logging source-interface Loopback0
logging host 10.10.10.101
 logging synchronous
 logging synchronous
```

From `show logging`, keeping only the key lines:

```text
Syslog logging: enabled (0 messages dropped, 2 messages rate-limited, 0 flushes, 0 overruns, xml disabled, filtering disabled)
    Trap logging: level informational, 163 message lines logged
        Logging to 10.10.10.101  (udp port 514, audit disabled,
              link down),
              16 message lines logged, 
              0 message lines rate-limited, 
              0 message lines dropped-by-MD, 
              xml disabled, sequence number disabled
              filtering disabled
        Logging Source-Interface:       VRF Name:
        Loopback0                       
```

- Both commands now list `Loopback0` as the source interface, while `logging host 10.10.10.101` stays unchanged.
- Notice `Logging to 10.10.10.101` shows `link down` and still reports `16 message lines logged` right after the change (`link down` vs `link up` is noted in “Our log server only gets the most serious alerts”).

### Why this matters

`CORE1` is now configured to stamp outgoing syslog messages with `Loopback0` (`10.255.1.1`), keeping the router’s identity consistent in logs.
