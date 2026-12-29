# Check the CorpWiFi security settings

This lab has no Wi-Fi and nothing to configure. On `ANALYST_WS`, read `/root/ccna/api/wireless_notes.txt` (and `/root/ccna/api/security_notes.txt`) to compare the `CorpWiFi` requirement with the proposed config.

### According to `/root/ccna/api/wireless_notes.txt`, what does `CorpWiFi` require?

- [ ] Open Wi-Fi with no password
- [ ] `WEP` encryption only
- [x] `WPA2-PSK` with `AES`
- [ ] `WPA/WEP` mixed mode

The note states: `CorpWiFi requirement: WPA2-PSK with AES.` `AES` is the strong encryption method paired with `WPA2-PSK`.

### Which two problems are in the proposed `CorpWiFi` configuration?

- [x] It uses `WPA/WEP` mixed mode and a different PSK
- [ ] It disables SSH and leaves unused ports open
- [ ] It uses `AES` encryption and the right PSK
- [ ] It blocks internet access and allows `192.168.0.0/16`

The proposal fails in two ways: it chooses the older, weaker `WPA/WEP mixed mode` instead of `WPA2-PSK with AES`, and it uses a different pre-shared key (`PSK`).

### What happens if a laptop uses `WPA2-PSK` with `AES`, but types a different PSK than the Wi-Fi network?

- [ ] It joins normally with slower speed
- [ ] It joins as a guest with internet-only access
- [ ] It switches the network to `WEP` automatically
- [x] It cannot join the network

Both the access point and the client must use the exact same security mode and pre-shared key. If the PSK does not match, the client is rejected.
