# A method for finding any fault

Reading time: 3 minutes

When a desk lamp won’t turn on, you don’t start tearing open walls or replacing the breaker box. You pause, check what actually failed, and narrow down the cause step by step. Network troubleshooting works the same way. A steady method beats guessing, especially when people are waiting to work.

First, **define the problem** clearly. A ticket saying “the network is down” gives you little to go on. Ask four quick questions before touching anything: who is affected (one desk or the whole office), what fails (one site or everything), since when, and what changed around that time? Knowing whether that lamp is the only dark fixture keeps you from searching the whole house.

Next, **gather facts** instead of guessing at fixes. Check port status, addresses, logs, and what still works. From those facts, form **one likely cause**, called a **hypothesis**, and test it. Just like changing only the bulb before rewiring the outlet, **change one thing at a time** so you know what actually helped. If a change doesn’t fix it, **undo it** before trying your next idea. Leaving failed tweaks behind hides the real fault and can add a second one.

To pick where to start, use the **Open Systems Interconnection (OSI) layers**, which stack network jobs from cables at the bottom (Layer 1) up to apps at the top (Layer 7), like tracing power from the wall socket to the bulb:

- **Bottom up:** start at Layer 1 (cables, power, and link lights) and climb upward. Good when a port or room looks completely dead.
- **Top down:** start at Layer 7 (the app, browser, or service settings) and work down. Good when basic connectivity works and only one app fails.
- **Divide and conquer:** start in the middle, usually Layer 3 (IP addressing and checks like ping (a test that sends a message and waits for a reply)). If Layer 3 works, look above it; if it fails, look below. Good for splitting a broad mystery in half quickly.

```networks
title: Three ways to walk the OSI layers
Bottom up | Start at Layer 1 | Cables and links | Climb upward | Best when a link looks dead
Divide and conquer | Start at Layer 3 | IP reachability | Look up or down | Best to split a broad fault in half
Top down | Start at Layer 7 | App and settings | Move downward | Best when only one app fails
caption: Pick the starting layer that rules out the most possibilities fastest.
```

Once a change fixes the fault, two steps close it cleanly. First, **verify with the person who reported it**, testing the exact task that failed, like flipping the lamp on for the person who asked. Second, **write down what was found** and what fixed it, so the next teammate doesn’t start in the dark.

## Words to know

- **Hypothesis:** one likely cause chosen from the facts so you can test it.
- **OSI layers:** seven layers ordering networking from cables (Layer 1) to apps (Layer 7).
- **Bottom up:** troubleshooting from Layer 1 upward toward apps.
- **Top down:** troubleshooting from Layer 7 downward toward cables.
- **Divide and conquer:** starting in the middle (often Layer 3) to rule out half the stack at once.

## Check yourself

### What should you do first when someone reports “my computer isn’t working”?

- [ ] Reboot the closest switch to clear possible errors
- [x] Define the problem by asking who is affected, what fails, since when, and what changed
- [ ] Replace the patch cable to rule out physical damage

Define the exact symptom and scope before changing anything, so you test the right problem.

### You change one setting to test a likely cause, and the fault stays broken. What should you do next?

- [x] Undo that change before testing your next likely cause
- [ ] Leave the change and apply another change on top
- [ ] Close the ticket because the test failed

Leaving failed changes behind hides the real cause and can create a new fault. Undo it so the next test stays clean.

### Users can reach other sites and ping the server, yet one web app will not load. Which approach fits best to start?

- [ ] Bottom up, starting with cables and link lights
- [x] Top down, starting at the application layer
- [ ] Random guessing across settings until the app responds

Basic reachability already works, so starting at the application layer avoids rechecking working cables and links.

### Your own ping test works after a change. What finishes the troubleshooting process?

- [ ] Mute alerts for the port and move on
- [ ] Skip writing notes so the ticket closes faster
- [x] Verify the fix with the person who reported it and write down what was found

Confirm the real task works for the person who reported it, and document the cause and fix for future reference.
