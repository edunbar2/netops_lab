# Spot the AI/ML operations feature

This lab has nothing to configure. On `AUTO_WS`, read `/root/ccna/api/rest_task.txt` and answer these questions about what the monitoring tool does.

### According to `/root/ccna/api/rest_task.txt`, what does the platform do?

- [ ] It copies a static route from one router to another
- [x] It learns normal interface utilization and flags unusual traffic spikes
- [ ] It blocks every device that uses a dynamic IP address
- [ ] It turns off unused switch ports on a fixed schedule

The note says the platform learns normal interface utilization and flags unusual traffic spikes. That describes a tool that learns from network data instead of following a hand-typed rule.

### Which operations concept fits the platform described in the note?

- [ ] Static route selection
- [ ] Manual interface shutdown
- [x] Anomaly detection
- [ ] Default gateway assignment

Anomaly detection is an AI/ML-assisted operations feature. It learns a baseline of normal behavior and points out sudden changes that do not match it.

### Why is the note’s proposed label “static route selection” wrong?

- [ ] Static routes only work on wireless networks
- [ ] Static routes automatically learn from traffic spikes
- [ ] Static routes can only be read with a REST API
- [x] A static route is a fixed rule typed by a person, not a model that learns normal behavior

A static route always sends traffic the same way until an engineer changes it. It does not study past traffic or adjust what counts as normal.
