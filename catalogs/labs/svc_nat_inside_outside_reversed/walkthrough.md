# “Our PCs can’t reach the test address on the internet”

## See the problem

Test whether `INSIDE_PC` can reach `198.51.100.100`, and check NAT statistics on `EDGE`.

On INSIDE_PC:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip nat statistics
```

### How it works

(NAT, `ip nat inside` and `outside`, and `show ip nat statistics` are explained in “Nobody can get online since the router was replaced”.)

- `CEF Translated packets` counts packets that `EDGE` translated in its fast forwarding path.

### What you should see

`INSIDE_PC` shows (this ping takes about 13 seconds to time out):

```text
4 packets transmitted, 0 packets received, 100% packet loss
```

And on `EDGE`:

```text
Total active translations: <n> (0 static, <n> dynamic; <n> extended)
Outside interfaces:
  Ethernet0/1
Inside interfaces: 
  Ethernet0/0
Hits: <n>  Misses: 0
CEF Translated packets: 0, CEF Punted packets: <n>
 Reserved port setting disabled provisioned no
 Dynamic overload mapping configured: 1
Expired translations: 1
Dynamic mappings:
-- Inside Source
[Id: 1] access-list 100 interface Ethernet0/0 refcount 0
nat-limit statistics:
 max entry: max allowed 0, used 0, missed 0
```

The active translation count and CEF counters vary by run, so check the lines rather than the numbers. Look closely at which interface is listed under `Outside interfaces` (`Ethernet0/1`) and which is under `Inside interfaces` (`Ethernet0/0`).

### Why this matters

You have a failing ping test and an immediate clue that the inside and outside interface roles may be swapped.

## Find the NAT roles

Check both interfaces on `EDGE` to compare their descriptions and addresses against their NAT roles.

On EDGE:

```
show running-config interface Ethernet0/0
show running-config interface Ethernet0/1
```

### What you should see

```text
interface Ethernet0/0
 description outside to ISP
 ip address 203.0.113.2 255.255.255.252
 ip nat inside
end
```

```text
interface Ethernet0/1
 description inside LAN
 ip address 10.50.50.1 255.255.255.0
 ip nat outside
end
```

`Ethernet0/0` faces the ISP (`203.0.113.2`) yet is marked `ip nat inside`, while `Ethernet0/1` faces the LAN (`10.50.50.1`) yet is marked `ip nat outside`.

### Why this matters

The NAT roles on both interfaces are reversed.

## See the NAT rule and the interface it uses

Confirm which interface the NAT overload rule expects to translate traffic onto.

On EDGE:

```
show running-config | include ip nat
```

### What you should see

```text
 ip nat inside
 ip nat outside
ip nat inside source list 100 interface Ethernet0/0 overload
```

The rule uses `Ethernet0/0` as the public-facing interface.

### Why this matters

The rule itself is fine—only the `ip nat inside` and `ip nat outside` lines on the two interfaces need to be swapped.

## Make Ethernet0/0 outside and Ethernet0/1 inside

Replace the reversed NAT role on each interface of `EDGE`.

On EDGE:

```
configure terminal
interface Ethernet0/0
no ip nat inside
ip nat outside
interface Ethernet0/1
no ip nat outside
ip nat inside
end
<!-- wait 30 -->
```

### What you should see

The prompt returns to `EDGE#`. Wait about 30 seconds before testing.

### Why this matters

Traffic from the LAN now enters on an `inside` interface (`Ethernet0/1`) and leaves through an `outside` interface (`Ethernet0/0`), matching the NAT rule.

## Prove that it’s fixed

Repeat the ping from `INSIDE_PC` and check NAT statistics on `EDGE`.

On INSIDE_PC:

```
ping -c 4 198.51.100.100
```

On EDGE:

```
show ip nat statistics
```

### What you should see

`INSIDE_PC` shows:

```text
64 bytes from 198.51.100.100: seq=0 ttl=254 time=<ms>
64 bytes from 198.51.100.100: seq=1 ttl=254 time=<ms>
64 bytes from 198.51.100.100: seq=2 ttl=254 time=<ms>
64 bytes from 198.51.100.100: seq=3 ttl=254 time=<ms>

--- 198.51.100.100 ping statistics ---
4 packets transmitted, 4 packets received, 0% packet loss
```

This message appeared by itself on `EDGE`:

```text
*Dec 31 06:40:25.893: %SYS-5-CONFIG_I: Configured from console by console (your timestamp will differ)
```

And `show ip nat statistics` now shows:

```text
Total active translations: 1 (0 static, 1 dynamic; 1 extended)
Outside interfaces:
  Ethernet0/0
Inside interfaces: 
  Ethernet0/1
Hits: <n>  Misses: 0
CEF Translated packets: 8, CEF Punted packets: <n> (cumulative; it does not rise with this fix)
 Reserved port setting disabled provisioned no
 Dynamic overload mapping configured: 1
Expired translations: <n>
Dynamic mappings:
-- Inside Source
[Id: 1] access-list 100 interface Ethernet0/0 refcount 1
nat-limit statistics:
 max entry: max allowed 0, used 0, missed 0
```

The ping succeeds with `0% packet loss`. On `EDGE`, `Outside interfaces` is now `Ethernet0/0`, `Inside interfaces` is `Ethernet0/1`, `Total active translations` is `1`, `refcount` is `1`, and `CEF Translated packets` rose to `8` (four ping requests out and four replies back).

### Why this matters

Both the user's test and the router's counters prove NAT is now translating traffic cleanly.
