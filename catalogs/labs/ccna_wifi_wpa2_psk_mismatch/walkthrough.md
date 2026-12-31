# “The Wi-Fi keeps rejecting my laptop”

## Read the WLAN notes

This lab has no Wi-Fi radio or access point to test. It asks you to read notes on `ANALYST_WS` and decide what is wrong with the planned wireless setting.

On ANALYST_WS:

```
cat /root/ccna/api/wireless_notes.txt
```

### How it works

- `cat` prints the text inside a file straight to your screen.
- A **WLAN** is a wireless local area network (a Wi-Fi network name and its settings).
- **WPA2-PSK** uses a **pre-shared key** (PSK)—a shared password typed on both the Wi-Fi network and every laptop or phone that joins. It pairs with **AES**, a strong encryption method.
- Older modes such as **WEP** and the first version of **WPA** are weak and unsafe, so mixing them in lowers security.

### What you should see

```text
CorpWiFi requirement: WPA2-PSK with AES. Proposed config: WPA/WEP mixed mode with a different PSK.
```

Compare the requirement and the proposed config:

- **Security mode:** `CorpWiFi` requires `WPA2-PSK with AES`, while the proposal uses `WPA/WEP mixed mode`.
- **Key:** the proposal uses a `different PSK` than the one clients expect.

Because both sides must agree on the security mode and the key, a laptop set up for `CorpWiFi` cannot join.

### Why this matters

When a wireless client is rejected, check the security mode and PSK first. On a real network, update the proposed config to `WPA2-PSK with AES` and the right PSK—never weaken the requirement to match old `WPA/WEP` settings.

## Check the other notes

Read the second notes file on `ANALYST_WS` to make sure nothing else affects the `CorpWiFi` requirement.

On ANALYST_WS:

```
cat /root/ccna/api/security_notes.txt
```

### What you should see

```text
Use SSH for management, disable unused ports, and apply least privilege to access control.
```

These are general security reminders for managing devices (SSH, unused ports, and least privilege). They do not mention Wi-Fi modes or pre-shared keys, so they do not change the `CorpWiFi` requirement.

### Why this matters

The two notes serve different purposes: the wireless note gives the settings to compare, and the security note gives separate advice for managing devices.
