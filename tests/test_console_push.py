"""Push configs to scripted consoles that answer like real devices."""

import asyncio
import re
import socketserver
import tempfile
import threading
import time
import unittest
from collections import deque
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock
from unittest.mock import AsyncMock, Mock

from support.fake_gns3 import HOST, TELNET_NEGOTIATION

from netops_labs.consoles import cisco, nxos
from netops_labs.consoles.cisco import push_cisco_configs
from netops_labs.consoles.commands import SECONDS_FOR_A_COMMAND, CommandError, LabConsoles, NoAnswer
from netops_labs.consoles.endpoints import (
    choose_linux_login,
    endpoint_push_driver,
    push_endpoint_configs,
    run_shell_line,
    shell_is_ready,
    vpcs_problem,
)
from netops_labs.consoles.rejections import find_rejected_commands
from netops_labs.consoles.telnet import TelnetPushError, run_on_console

RHEL9 = {"default_username": "cloud-user", "default_password": "redhat"}
REJECTION = "               ^\r\n% Invalid input detected at '^' marker.\r\n\r\n"


class _NXOSConsole:
    """Scripted reader/writer: CR and LF are separate Enters, and busy input is lost."""

    def __init__(self, steps):
        self.steps = steps
        self.pending = deque()
        self.typed = []

    def write(self, data):
        for line in re.split(r"[\r\n]", data)[:-1]:
            self.typed.append(line)
            if self.pending:
                if line:
                    raise AssertionError(f"Sent {line!r} before reading the previous prompt")
                continue
            output, prompt = self.steps[line]
            if line == "bad command":
                # A redraw of the old prompt arrives before the echo.
                self.pending.extend(("\r\nNX1(config)#", ""))
            self.pending.extend((f"{line}\r\n{output}", prompt))

    async def read(self, size):
        return self.pending.popleft() if self.pending else ""

    async def drain(self):
        pass

    def close(self):
        self.pending.clear()


class NXOSLabConsolesTests(unittest.TestCase):
    def setUp(self):
        self.console = _NXOSConsole({
            "": ("", "NX1#"),
            "terminal length 0": ("", "NX1#"),
            "terminal width 511": ("% Invalid command at '^' marker.\r\n", "NX1#"),
            "show feature": ("vpc                   1          enabled\r\n", "NX1#"),
            "configure terminal": ("", "NX1(config)#"),
            "interface Ethernet1/1": ("", "NX1(config-if)#"),
            "no shutdown": ("", "NX1(config-if)#"),
            "end": ("", "NX1#"),
            "bad command": ("  ^\r\n% Invalid command at '^' marker.\r\n", "NX1(config)#"),
            "show bad": ("  ^\r\n% Invalid command at '^' marker.\r\n", "NX1#"),
            "show": ("% Incomplete command at '^' marker.\r\n", "NX1#"),
        })
        self.lab = LabConsoles(
            {"nodes": {"NX1": {"device_os": "nxos", "push_config": True}}},
            {"NX1": {"console": 5000}}, {}, "http://gns3.example", "gns3",
        )
        connect = mock.patch.object(cisco.telnetlib3, "open_connection", new_callable=AsyncMock)
        connect.start().return_value = (self.console, self.console)
        self.addCleanup(connect.stop)

    def test_ask_returns_show_output_and_allows_cold_boot(self):
        with mock.patch("netops_labs.consoles.commands.run_on_console", wraps=run_on_console) as run:
            self.assertEqual(self.lab.ask("NX1", "show feature"), "vpc                   1          enabled")
        self.assertEqual(self.console.typed, ["", "terminal length 0", "show feature"])
        self.assertGreaterEqual(run.call_args.args[1], nxos.SECONDS_TO_LOG_IN + SECONDS_FOR_A_COMMAND)

    def test_enter_types_each_solution_line_once(self):
        commands = ["configure terminal", "interface Ethernet1/1", "no shutdown", "end"]
        self.lab.enter("NX1", commands)
        self.assertEqual(self.console.typed, ["", "terminal length 0", *commands])

    def test_enter_continues_when_vpc_syslog_follows_the_prompt(self):
        # Prompt and STP messages can arrive in one read, with no prompt redraw.
        # These shapes were seen in the NX2 and sibling NX1 initial-push logs.
        self.console.steps["interface port-channel10"] = ("", "NX1(config-if)#")
        for prelude, line, response in (
            ([], "vpc domain 10", (
                "NX1(config-vpc-domain)# 2026 Dec 30 13:57:34 NX1 %$ VDC-1 %$ "
                "%STP-2-VPC_PEERSWITCH_CONFIG_DISABLED: vPC peer-switch configuration is disabled. "
                'Please make sure to change spanning tree "bridge" priority as per the recommended guidelines.\r\r\n'
            )),
            (["interface port-channel10"], "vpc peer-link", (
                "NX1(config-if)# 2026 Dec 30 14:10:36 NX1 %$ VDC-1 %$ "
                "%STP-2-BRIDGE_ASSURANCE_WARNING: Bridge Assurance MUST be enabled at the remotely connected interface\r\r\n"
                "2026 Dec 30 14:10:36 NX1 %$ VDC-1 %$ stp: Please note that spanning tree port type is "
                'changed to "network" port type on vPC peer-link. This will enable spanning tree Bridge '
                "Assurance on vPC peer-link provided the STP Bridge Assurance (which is enabled by default) "
                "is not disabled. \r\r\n"
            )),
        ):
            with self.subTest(line=line), mock.patch("netops_labs.consoles.commands.SECONDS_FOR_A_COMMAND", 1):
                self.console.typed.clear()
                self.console.steps[line] = ("", response)
                commands = ["configure terminal", *prelude, line, "end"]
                transcript = self.lab.enter("NX1", commands)
                self.assertEqual(self.console.typed, ["", "terminal length 0", *commands])
                self.assertIn(line + "\nNX1(config-", transcript)
                self.assertNotIn("%$ VDC-1", transcript)

    def test_enter_does_not_continue_past_a_confirmation_question(self):
        self.console.steps["feature vpc"] = ("", "NX1(config)#\r\nDo you want to continue? [y/n]")
        with mock.patch("netops_labs.consoles.commands.SECONDS_FOR_A_COMMAND", 1):
            with self.assertRaisesRegex(NoAnswer, r"NX1 command 2/3 .*echo matched, no final prompt"):
                self.lab.enter("NX1", ["configure terminal", "feature vpc", "end"])
        self.assertEqual(self.console.typed, ["", "terminal length 0", "configure terminal", "feature vpc"])

    def test_enter_names_the_refused_line(self):
        with self.assertRaisesRegex(CommandError, r"NX1 rejected `bad command`: % Invalid command"):
            self.lab.enter("NX1", ["configure terminal", "bad command", "end"])

    def test_preserves_push_config_opt_out(self):
        self.lab.topology["nodes"]["NX1"]["push_config"] = False
        with self.assertRaisesRegex(CommandError, "can't be checked yet"):
            self.lab.ask("NX1", "show feature")
        self.assertEqual(self.console.typed, [])

    def test_ask_raises_command_error_on_refusal(self):
        for command, message in (("show bad", "Invalid"), ("show", "Incomplete")):
            with self.subTest(command=command), self.assertRaisesRegex(
                CommandError, rf"did not understand `{command}`:[\s\S]*% {message} command",
            ):
                self.lab.ask("NX1", command)


class ScriptedConsole(socketserver.ThreadingTCPServer):
    """Passes each line typed to `answer`, which returns the text to show."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, greeting, answer):
        super().__init__((HOST, 0), _ScriptedHandler)
        self.greeting = greeting
        self.answer = answer
        self.typed = []
        self.sudo_discards_input = False
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def __exit__(self, *args):
        self.shutdown()
        super().__exit__(*args)

    @property
    def node(self):
        return {"console": self.server_address[1], "console_host": HOST}


class _ScriptedHandler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            self.wfile.write(self.server.greeting.encode())
            unfinished = b""
            while data := self.request.recv(4096):
                # Linux presses Enter for a carriage return and for a line feed, so "\r\n" is Enter twice.
                *lines, unfinished = re.split(rb"[\r\n]", TELNET_NEGOTIATION.sub(b"", unfinished + data))
                for raw in lines:
                    line = raw.strip(b"\x00").decode()
                    self.server.typed.append(line)
                    ran_sudo = line.startswith("sudo ") and self.server.sudo_discards_input
                    if ran_sudo:
                        time.sleep(0.3)
                        self._discard_input()
                    self.wfile.write(self.server.answer(line).encode())
                    if ran_sudo:
                        break
        except OSError:
            pass

    def _discard_input(self):
        self.request.setblocking(False)
        try:
            self.request.recv(4096)
        except BlockingIOError:
            pass
        finally:
            self.request.setblocking(True)


def linux_login_console(username, password, sudo_password=None, message=""):
    """A getty: an empty line at the password prompt is a failed login, as on a real server."""
    state = {"at": "login", "user": ""}
    login = "\r\nlocalhost login: "
    shell = "\x1b[?2004h[user@localhost ~]$ "

    def answer(line):
        if state["at"] == "login":
            if not line:
                return login
            state.update(at="password", user=line)
            return f"{line}\r\nPassword: {message}"
        if state["at"] == "password":
            if (state["user"], line) != (username, password):
                state["at"] = "login"
                return f"\r\nLogin incorrect\r\n{login}"
            state["at"] = "shell"
            return f"\r\nLast login: Sat Dec 26 10:00:00 on ttyS0\r\n{shell}"
        if state["at"] == "sudo":
            time.sleep(1.5)  # Checking a password takes a moment.
            state["at"] = "shell"
            return f"\r\n{shell}"
        if line == "sudo true" and sudo_password:
            state["at"] = "sudo"
            return f"{line}\r\n[sudo] password for {username}: "
        return f"{line}\r\n{shell}"

    return ScriptedConsole(login, answer)


class LinuxEndpointTests(unittest.TestCase):
    node_def = {"template": "rhel9", "device_os": "linux", "push_config": False}

    def push(self, console, username="root", password="", script="sudo nmcli con up LAB\n"):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            problems = push_endpoint_configs(
                "LAB",
                {"nodes": {"SRV": self.node_def}},
                {"SRV": console.node},
                {"SRV": script},
                Path(folder),
                5,
                "http://gns3.example",
                "alpine",
                {"rhel9": RHEL9},
                linux_username=username,
                linux_password=password,
                linux_login_timeout=10,
            )
            self.log = Path(folder, "LAB", "endpoint_push_logs", "SRV_endpoint_push.log").read_text(encoding="utf-8")
            return problems

    def test_a_lab_pc_without_its_address_is_a_problem(self):
        self.node_def = {"template": "alpine", "device_os": "linux", "vars": {"ip": "10.0.0.5/24"}}
        address = "inet 10.0.0.5/24 scope global eth0"
        for shown, expected in (
            (address, 0),
            (f"2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP>\r\n{address}", 0),
            ("2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP>", 1),
            (f"661: eth0: <BROADCAST,MULTICAST> state DOWN\r\n{address}", 1),
        ):
            def answer(line, shown=shown):
                return f"{line}\r\n{shown if line == 'ip addr show eth0' else ''}\r\n/ # "

            with self.subTest(shown), ScriptedConsole("/ # ", answer) as console:
                problems = self.push(console, script="echo inet 10.0.0.5/\n")
            self.assertEqual(len(problems), expected, problems)

    def test_a_vpcs_computer_without_its_address_is_a_problem(self):
        node = {"vars": {"ip": "10.0.0.5/24", "gateway": "10.0.0.1"}}
        for shown, wrong in (("10.0.0.5/24", False), ("0.0.0.0/0", True)):
            with self.subTest(shown):
                self.assertEqual(bool(vpcs_problem(node, f"===== PC1: show ip =====\nIP/MASK     : {shown}\n")), wrong)
        dhcp = {"vars": {"ip": "dhcp"}}
        self.assertEqual(vpcs_problem(dhcp, "===== PC1: show ip =====\nIP/MASK     : 0.0.0.0/0\n"), "")

    def test_logs_in_with_the_templates_own_login(self):
        with linux_login_console("cloud-user", "redhat") as console:
            self.assertEqual(self.push(console), [])
        self.assertIn("sudo nmcli con up LAB", console.typed)

    def test_answers_the_sudo_password_before_the_script(self):
        with linux_login_console("cloud-user", "redhat", sudo_password="redhat") as console:
            self.assertEqual(self.push(console), [])
        start = console.typed.index("sudo true")
        self.assertEqual(console.typed[start : start + 3], ["sudo true", "redhat", "sudo nmcli con up LAB"])

    def test_here_documents_get_no_extra_lines(self):
        script = "cat > /tmp/app.sh <<'EOF'\n#!/bin/bash\necho hello\nEOF\nchmod +x /tmp/app.sh\n"
        with linux_login_console("cloud-user", "redhat") as console:
            self.assertEqual(self.push(console, script=script), [])
        start = console.typed.index("cat > /tmp/app.sh <<'EOF'")
        self.assertEqual(console.typed[start : start + 5], script.splitlines())

    def test_waits_for_each_command_before_typing_the_next(self):
        script = "".join(f"sudo step {number}\n" for number in range(5))
        with linux_login_console("cloud-user", "redhat") as console:
            console.sudo_discards_input = True
            self.assertEqual(self.push(console, script=script), [])
        self.assertEqual([line for line in console.typed if line.startswith("sudo step")], script.splitlines())

    def test_a_kernel_message_after_the_password_prompt_does_not_stop_the_login(self):
        with linux_login_console("cloud-user", "redhat", message="[   94.45] block vda: deprecated.\r\n") as console:
            self.assertEqual(self.push(console), [])
        self.assertIn("sudo nmcli con up LAB", console.typed)

    def test_kernel_messages_do_not_hide_the_prompt(self):
        message = "[   64.226835] block vda: deprecated.\r\n"
        for prompt in ("> ", "\x1b[?2004h[user@localhost ~]$ "):
            with self.subTest(prompt=prompt):
                self.assertTrue(shell_is_ready(f"[Service]\r\n{prompt}{message}", "[user@localhost ~]$"))
        self.assertFalse(shell_is_ready(f"[Service]\r\n{message}", "[user@localhost ~]$"))

    def test_a_command_that_never_finishes_is_reported(self):
        async def silence(_size):
            await asyncio.sleep(10)

        async def push():
            reader = Mock(read=silence, at_eof=lambda: False)
            await run_shell_line(reader, Mock(drain=AsyncMock()), "SRV", "sleep 999", "$", timeout=0.5)

        with self.assertRaisesRegex(TelnetPushError, "`sleep 999` did not finish"):
            asyncio.run(push())

    def test_is_ready_only_after_the_last_command_has_finished(self):
        def answer(line):
            if line == "ip route":
                time.sleep(2)  # Output pauses while a command runs.
                return f"{line}\r\nlast line\r\n/ # "
            return f"{line}\r\n/ # "

        with ScriptedConsole("/ # ", answer) as console:
            self.assertEqual(self.push(console), [])
        self.assertIn("last line", self.log)

    def test_refused_login_is_reported_and_nothing_is_typed(self):
        with linux_login_console("cloud-user", "changed") as console:
            problems = self.push(console)
        self.assertEqual(len(problems), 1)
        self.assertIn("login as cloud-user was refused", problems[0])
        self.assertIn("Login incorrect", self.log)
        self.assertNotIn("redhat", problems[0] + self.log)
        self.assertNotIn("sudo nmcli con up LAB", console.typed)

    def test_chosen_login_wins_over_the_template(self):
        self.assertEqual(choose_linux_login(RHEL9, "root", ""), ("cloud-user", "redhat"))
        self.assertEqual(choose_linux_login(RHEL9, None, ""), ("cloud-user", "redhat"))
        self.assertEqual(choose_linux_login(RHEL9, "root", "secret"), ("root", "secret"))
        self.assertEqual(choose_linux_login(RHEL9, "eric", ""), ("eric", ""))
        self.assertEqual(choose_linux_login({}, None, ""), ("root", ""))

    def test_hosts_marked_rhel_are_set_up(self):
        node = {"template": "host", "device_os": "rhel"}
        self.assertEqual(endpoint_push_driver(node, "alpine"), "linux-shell")
        self.assertEqual(endpoint_push_driver(node, "rhel9"), "linux-shell")
        self.assertEqual(endpoint_push_driver(node, "vpcs"), "vpcs")


def starting_router(seconds):
    """A router that is still starting: it repeats the setup question whatever is typed."""
    state = {"at": "question", "ready": time.time() + seconds}
    question = "\r\nWould you like to enter the initial configuration dialog? [yes/no]: "

    def answer(line):
        if state["at"] == "question":
            if line != "no" or time.time() < state["ready"]:
                return f"{line}\r\n% Please answer 'yes' or 'no'.{question}"
            state["at"] = "exec"
            return "\r\n\r\nPress RETURN to get started!\r\n"
        if line == "enable":
            state["at"] = "privileged"
        return f"{line}\r\nRouter{'#' if state['at'] == 'privileged' else '>'}"

    return ScriptedConsole(question, answer)


class StartingRouterTests(unittest.TestCase):
    def test_does_not_answer_the_setup_question_over_and_over(self):
        async def log_in(console):
            reader, writer = await cisco.telnetlib3.open_connection(
                host=HOST, port=console.server_address[1], connect_minwait=0.5, shell=None
            )
            try:
                return await cisco.prepare_ios_console(reader, writer, "EDGE1", timeout=40)
            finally:
                writer.close()

        with starting_router(seconds=8) as console, mock.patch.object(cisco, "DIALOG_RETRY_SECONDS", 5):
            self.assertIn("Router#", asyncio.run(log_in(console)))
            # One answer that came too early, and one retry.
            self.assertEqual(console.typed.count("no"), 2, console.typed)


CRASH = (
    "\r\nCPU exception occurred: General protection fault(13) (SIGBUS, 13, 0xD)\r\n\r\n"
    " 02:35:51 UTC Mon Dec 28 2026: Unexpected exception to CPU: vector D, PC/EIP = 0x3ACDE14 \r\n"
    "\r\nReload requested\r\n\r\n  Booting `IOSv'\r\n"
)


class RemadeKeysTests(unittest.TestCase):
    REMARKS = "% You already have RSA keys defined named EDGE_R.lab.local.\r\n% They will be replaced.\r\n"

    def test_making_rsa_keys_again_is_not_a_refusal(self):
        log = f"EDGE_R(config)#crypto key generate rsa modulus 2048\r\n{self.REMARKS}"
        self.assertEqual(find_rejected_commands(log), [])

    def test_the_same_words_after_another_command_still_count(self):
        log = f"EDGE_R(config)#ip ssh version 2\r\n{self.REMARKS}"
        self.assertEqual(len(find_rejected_commands(log)), 2)

    def test_another_complaint_about_the_keys_still_counts(self):
        log = "EDGE_R(config)#crypto key generate rsa modulus 2048\r\n% Please define a domain-name first.\r\n"
        self.assertEqual(len(find_rejected_commands(log)), 1)


class LostConfigTests(unittest.TestCase):
    """A device that crashes, restarts or loses its config is reported. The first crash was seen on an IOSvL2."""

    CONFIG = "hostname {}\nno ip domain lookup\nip domain name lab.local\nend\n"

    def push(self, **consoles):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            problems = push_cisco_configs(
                "LAB",
                {"nodes": {name: {"device_os": "ios"} for name in consoles}},
                {name: console.node if console else {} for name, console in consoles.items()},
                {name: self.CONFIG.format(name) for name in consoles},
                Path(folder),
                5,
                "http://gns3.example",
            )
            self.logs = {file.name: file.read_text(encoding="utf-8") for file in Path(folder).rglob("*.log")}
            return problems

    @staticmethod
    def switch(name="SW1", crash_at="", after_crash=""):
        state = {"prompt": f"{name}#"}

        def answer(line):
            if crash_at and line == crash_at:
                state["prompt"] = after_crash
                return f"{line}\r\n{CRASH}"
            if line == "show running-config":
                return f"{line}\r\nhostname {name}\r\nend\r\n{state['prompt']}"
            return f"{line}\r\n{state['prompt']}" if state["prompt"] else ""

        console = ScriptedConsole(f"\r\n{name}#", answer)
        console.state = state
        return console

    def test_a_crash_during_the_push_is_reported(self):
        for after_crash in ("", "Switch#"):
            with self.subTest(after_crash), self.switch("SW1", "ip domain name lab.local", after_crash) as console:
                problems = self.push(SW1=console)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("SW1: the config was not pushed completely. It crashed or restarted", problems[0])
                self.assertIn("Unexpected exception to CPU", self.logs["SW1_push.log"])
                self.assertNotIn("show running-config", console.typed)

    def test_a_crash_while_other_devices_are_configured_is_reported(self):
        with self.switch() as first, self.switch("SW2") as second:
            original = second.answer

            def answer(line):
                first.state["prompt"] = "Switch#"
                return original(line)

            second.answer = answer
            problems = self.push(SW1=first, SW2=second)
        self.assertEqual(problems, ["SW1: it calls itself Switch, so it restarted or lost its config"])

    def test_a_prompt_that_does_not_come_back_is_reported(self):
        async def silence(_size):
            await asyncio.sleep(10)

        reader = Mock(read=silence, at_eof=lambda: False)
        with self.assertRaisesRegex(TelnetPushError, "Its prompt did not come back"):
            asyncio.run(cisco.read_until_finished(reader, Mock(drain=AsyncMock()), timeout=1))

    def test_a_stuck_console_is_given_up(self):
        async def stuck_and_polite():
            await asyncio.sleep(60)

        async def stuck_and_deaf():
            time.sleep(6)  # Nothing can cancel this.

        for work in (stuck_and_polite, stuck_and_deaf):
            with self.subTest(work.__name__):
                started = time.monotonic()
                with self.assertRaisesRegex(TelnetPushError, "The console was stuck"):
                    run_on_console(work(), 0.5, grace=0.5)
                self.assertLess(time.monotonic() - started, 4)

    def test_a_console_that_takes_no_more_input_does_not_stop_the_build(self):
        original = cisco.write_line

        async def write_line(writer, line, delay=0.1):
            if line == "ip domain name lab.local":
                await asyncio.sleep(60)
            await original(writer, line, delay)

        limits = {"seconds_to_type": lambda _config: -60, "SECONDS_TO_FINISH": 0}  # Leaves the 5 seconds of push().
        with self.switch() as console, mock.patch.multiple(cisco, write_line=write_line, **limits):
            problems = self.push(SW1=console)
        self.assertEqual(
            problems, ["SW1: the config was not pushed completely. The console was stuck, so it was given up"]
        )
        self.assertIn("configure terminal", self.logs["SW1_push.log"])

    def test_a_device_without_a_console_is_reported(self):
        self.assertIn("no console port", self.push(SW1=None)[0])

    def test_what_a_configured_device_shows(self):
        def look(prompt, name="SW1"):
            with ScriptedConsole("", lambda _line: f"\r\n{prompt}") as console:
                port = console.server_address[1]
                return asyncio.run(cisco.find_lost_config(HOST, port, name, timeout=3))

        self.assertEqual(look("SW1(config)#"), "")
        self.assertEqual(look("Username: "), "")
        self.assertEqual(look("A-VERY-LONG-SWITCH-N#", "A-VERY-LONG-SWITCH-NAME"), "")
        self.assertIn(
            "crashed or restarted", look("Would you like to enter the initial configuration dialog? [yes/no]: ")
        )
        self.assertIn("no longer answers", look(""))


class RejectedCommandTests(unittest.TestCase):
    def test_push_reports_what_the_router_refused(self):
        def answer(line):
            if line == "show running-config":
                return f"{line}\r\nhostname R1\r\nend\r\nR1#"
            return f"{line}\r\n{REJECTION if line == 'bad command' else ''}R1#"

        with ScriptedConsole("\r\nR1#", answer) as console, tempfile.TemporaryDirectory() as folder:
            with redirect_stdout(StringIO()):
                problems = push_cisco_configs(
                    "LAB",
                    {"nodes": {"R1": {"device_os": "ios"}}},
                    {"R1": console.node},
                    {"R1": "hostname R1\nbad command\nend\n"},
                    Path(folder),
                    5,
                    "http://gns3.example",
                )
        self.assertEqual(problems, ["R1 rejected `bad command`: % Invalid input detected at '^' marker."])

    def test_complaints_printed_during_start_up_are_not_rejections(self):
        boot = "\r\ninterface Serial2/0\r\n" + REJECTION + "R1#"

        def answer(line):
            if line == "show running-config":
                return f"{line}\r\nhostname R1\r\nend\r\nR1#"
            return f"{line}\r\n{REJECTION if line == 'bad command' else ''}R1#"

        with ScriptedConsole(boot, answer) as console, tempfile.TemporaryDirectory() as folder:
            with redirect_stdout(StringIO()):
                problems = push_cisco_configs(
                    "LAB",
                    {"nodes": {"R1": {"device_os": "ios"}}},
                    {"R1": console.node},
                    {"R1": "hostname R1\nbad command\nend\n"},
                    Path(folder),
                    5,
                    "http://gns3.example",
                )
            log = (Path(folder) / "LAB" / "push_logs" / "R1_push.log").read_text(encoding="utf-8")
        self.assertIn("Serial2/0", log)
        self.assertEqual(problems, ["R1 rejected `bad command`: % Invalid input detected at '^' marker."])

    def test_a_new_key_that_replaces_old_keys_is_not_a_rejection(self):
        log = (
            "EDGE_R(config)#crypto key generate rsa modulus 2048\r\n"
            "% You already have RSA keys defined named EDGE_R.lab.local.\r\n"
            "% They will be replaced. Do you really want to replace them? [yes/no]: yes\r\n"
            "% Generating 2048 bit RSA keys ...\r\n[OK]\r\n"
        )
        self.assertEqual(find_rejected_commands(log), [])

    def test_log_messages_and_remarks_are_not_rejections(self):
        log = (
            "R1(config)#crypto key generate rsa modulus 2048\r\n"
            "The name for the keys will be: R1.lab.local\r\n\r\n"
            "% The key modulus size is 2048 bits\r\n% Generating 2048 bit RSA keys...\r\n[OK]\r\n"
            "%LINEPROTO-5-UPDOWN: Line protocol on Interface Ethernet0/0, changed state to up\r\n"
            "*Dec 27 10:00:00.000: %SYS-5-CONFIG_I: Configured from console by console\r\n"
            "R1(config-router)#router-id 1.1.1.1\r\n"
            '% OSPF: Reload or use "clear ip ospf process" command, for this to take effect\r\n'
            "R1(config)#interface Ethernet0/0\r\nR1(config-if)#vrf forwarding RED\r\n"
            "% VRF RED does not exist or does not have a RD.\r\n"
        )
        self.assertEqual(
            find_rejected_commands(log), [("vrf forwarding RED", "% VRF RED does not exist or does not have a RD.")]
        )


class IOSReadbackTests(unittest.TestCase):
    @staticmethod
    def console(name, response):
        def answer(line):
            if line == "show running-config":
                return f"{line}\r\n{response()}"
            return f"{line}\r\n{name}#"
        return ScriptedConsole(f"\r\n{name}#", answer)

    @staticmethod
    def running(name, body=""):
        return f"Building configuration...\r\n\r\nhostname {name}\r\n{body}end\r\n{name}#"

    def push(self, sent, consoles, node_defs=None):
        node_defs = node_defs or {name: {"device_os": "ios"} for name in consoles}
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()) as output:
            problems = push_cisco_configs(
                "LAB", {"nodes": node_defs}, {name: console.node for name, console in consoles.items()},
                sent, Path(folder), 5, "",
            )
        self.output = output.getvalue()
        return problems

    def test_expansion_reordering_and_defaults_are_not_missing(self):
        sent = (
            "hostname R1\nint gi0/0\n ip add 10.0.0.1 255.255.255.0\n description uplink\n"
            " no shutdown\n speed auto\n duplex auto\n!\nint gi0/1\n sw mo acc\n no ip address\n"
            "!\nvlan 10\n name LAB\n!\nline con 0\n login\n"
            "!\nbanner motd ~A note\ninterface GigabitEthernet0/0\n description banner text\n~\nend\n"
        )
        shown = (
            "banner motd ^CReload requested\r\nR1#\r\n"
            "interface GigabitEthernet0/0\r\n description banner text\r\n^C\r\n"
            "!\r\ninterface GigabitEthernet0/1\r\n switchport mode access\r\n!\r\n"
            "interface GigabitEthernet0/0\r\n description uplink\r\n ip address 10.0.0.1 255.255.255.0\r\n"
        )
        with self.console("R1", lambda: self.running("R1", shown)) as console:
            self.assertEqual(self.push({"R1": sent}, {"R1": console}), [])
        self.assertIn("R1: its settings match what was sent", self.output.splitlines())
        self.assertEqual(console.typed.count("show running-config"), 1)
        self.assertEqual(console.typed.count("configure terminal"), 1)
        self.assertEqual(console.typed.count("write memory"), 1)
        self.assertLess(console.typed.index("write memory"), console.typed.index("show running-config"))

    def test_missing_line_is_reported_verbatim_once_and_in_its_section(self):
        line = "  DeSc  remote uplink  "
        sent = f"hostname R1\nint gi0/0\n description old\n{line}\n!\nint gi0/1\n{line}\nend\n"
        shown = (
            "interface GigabitEthernet0/0\r\n!\r\ninterface GigabitEthernet0/1\r\n!\r\n"
            "interface GigabitEthernet0/2\r\n description remote uplink\r\n"
        )
        with self.console("R1", lambda: self.running("R1", shown)) as console:
            self.assertEqual(self.push({"R1": sent}, {"R1": console}), [
                f"R1 is missing `{line}`: it is not in its running configuration",
            ])

    def test_incomplete_running_config_reports_why_without_comparing(self):
        with self.console("R1", lambda: "Building configuration...\r\nhostname R1\r\nR1#") as console:
            problems = self.push({"R1": "hostname R1\n"}, {"R1": console})
        self.assertEqual(len(problems), 1, problems)
        self.assertRegex(problems[0], r"^R1: its running configuration could not be read\. .*incomplete")
        self.assertEqual(console.typed.count("show running-config"), cisco.READBACK_ATTEMPTS)

    def test_a_running_config_that_comes_back_cut_short_is_read_again(self):
        answers = iter(["Building configuration...\r\nhostname R1\r\nR1#", self.running("R1")])
        with self.console("R1", lambda: next(answers)) as console:
            self.assertEqual(self.push({"R1": "hostname R1\n"}, {"R1": console}), [])
        self.assertEqual(console.typed.count("show running-config"), 2)

    def test_restart_during_show_is_an_unreadable_device(self):
        with self.console("R1", lambda: CRASH) as console:
            problems = self.push({"R1": "hostname R1\n"}, {"R1": console})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("R1: its running configuration could not be read. It crashed or restarted", problems[0])

    def test_a_switch_that_answers_show_running_config_late_is_read_back(self):
        # In the 2026-12-30 server trial every IOSvL2 node (SW1, SW2, ACC1, ACC2, DIST1, DIST2,
        # ACCESS1) answered `show running-config` more than 15 seconds after it was typed, and the
        # 15 second read-back wait called those healthy switches unreadable.
        def late_answer():
            time.sleep(16)
            return self.running("SW1")

        with self.console("SW1", late_answer) as console:
            problems = self.push({"SW1": "hostname SW1\n"}, {"SW1": console})
        self.assertEqual(problems, [])
        self.assertIn("SW1: its settings match what was sent", self.output.splitlines())

    def test_the_read_back_waits_as_long_as_the_push(self):
        prepare_waits = []
        real_prepare = cisco.prepare_console

        async def record_prepare(*args, **kwargs):
            prepare_waits.append(kwargs.get("timeout"))
            return await real_prepare(*args, **kwargs)

        limits = {}
        real_run = cisco.run_on_console

        def record_run(work, seconds, grace=15):
            limits[work.cr_code.co_name] = seconds
            return real_run(work, seconds, grace)

        with self.console("R1", lambda: self.running("R1")) as console, mock.patch.object(
            cisco, "prepare_console", record_prepare
        ), mock.patch.object(cisco, "run_on_console", record_run):
            self.assertEqual(self.push({"R1": "hostname R1\n"}, {"R1": console}), [])
        # push() was given 5 seconds for a console: the read-back gets the same 5 seconds for its
        # prompt, and enough in all to wait for that prompt and both of its answers.
        self.assertEqual(prepare_waits, [5, 5])
        self.assertGreaterEqual(limits["read_ios_running_config"], 5 + (1 + cisco.READBACK_ATTEMPTS) * cisco.READBACK_SECONDS)
        # Not the 15 seconds that called seven healthy switches unreadable.
        self.assertGreaterEqual(cisco.READBACK_SECONDS, cisco.SECONDS_TO_FINISH)

    def test_read_only_console_never_answers_setup_or_authentication(self):
        for question in (
            "Would you like to terminate autoinstall? [yes]: ",
            "Password:\x1b[0m ",
        ):
            with self.subTest(question), ScriptedConsole(f"\r\n{question}", lambda _line: "") as console:
                with self.assertRaisesRegex(TelnetPushError, "authentication or initial setup"):
                    asyncio.run(cisco.read_ios_running_config(HOST, console.node["console"], "R1"))
                self.assertEqual(console.typed, [])

    def test_read_only_greeting_can_contain_restart_like_banner_text(self):
        with ScriptedConsole(
            "\r\nReload requested\r\nR1#",
            lambda line: f"{line}\r\n" + (self.running("R1") if line == "show running-config" else "R1#"),
        ) as console:
            running = asyncio.run(cisco.read_ios_running_config(HOST, console.node["console"], "R1"))
        self.assertIn("hostname R1", running)
        self.assertEqual(console.typed, ["terminal length 0", "show running-config"])

    def test_unindented_no_description_cancels_earlier_description(self):
        sent = "hostname R1\nint gi0/0\n description old\nspeed auto\nno desc\n"
        running = "hostname R1\ninterface GigabitEthernet0/0\nend\n"
        self.assertEqual(cisco.missing_settings(sent, running), [])

    def test_unindented_negotiation_keeps_interface_context(self):
        sent = "int gi0/0\nnegotiation auto\ndescription uplink\n"
        running = "interface GigabitEthernet0/0\n description other\nend\n"
        self.assertEqual(cisco.missing_settings(sent, running), ["description uplink"])

    def test_short_vrf_forwarding_can_clear_a_preceding_address(self):
        for command in ("ip vrf for BLUE", "vrf for BLUE"):
            with self.subTest(command):
                sent = f"int gi0/0\n ip address 10.0.0.1 255.255.255.0\n{command}\n"
                running = "interface GigabitEthernet0/0\n ip vrf forwarding BLUE\nend\n"
                self.assertEqual(cisco.missing_settings(sent, running), [])

    def test_faulted_starting_address_is_the_reference(self):
        sent = "hostname R1\ninterface GigabitEthernet0/0\n ip address 10.0.0.99 255.255.255.0\n"
        shown = "interface GigabitEthernet0/0\r\n ip address 10.0.0.99 255.255.255.0\r\n"
        with self.console("R1", lambda: self.running("R1", shown)) as console:
            self.assertEqual(self.push({"R1": sent}, {"R1": console}), [])
        self.assertIn("R1: its settings match what was sent", self.output.splitlines())

    def test_routing_process_network_and_router_id_are_compared(self):
        sent = (
            "hostname R1\n!\nrouter ospf 1\n router-id 1.1.1.1\n network 10.0.0.0 0.0.0.255 area 0\n"
            "!\nrouter eigrp 100\n network 10.180.0.0 0.0.255.255\n"
            "!\nrouter bgp 65010\n network 10.140.2.0 mask 255.255.255.0\nend\n"
        )
        running = (
            "hostname R1\n!\nrouter ospf 1\n router-id 1.1.1.1\n network 10.0.0.0 0.0.0.255 area 0\n"
            "!\nrouter eigrp 100\n network 10.180.0.0 0.0.255.255\n"
            "!\nrouter bgp 65010\n network 10.140.2.0 mask 255.255.255.0\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, running), [])
        without_network = running.replace(" network 10.0.0.0 0.0.0.255 area 0\n", "", 1)
        self.assertEqual(
            cisco.missing_settings(sent, without_network), [" network 10.0.0.0 0.0.0.255 area 0"]
        )
        without_router_id = running.replace(" router-id 1.1.1.1\n", "", 1)
        self.assertEqual(cisco.missing_settings(sent, without_router_id), [" router-id 1.1.1.1"])
        without_bgp_network = running.replace(" network 10.140.2.0 mask 255.255.255.0\n", "", 1)
        self.assertEqual(
            cisco.missing_settings(sent, without_bgp_network), [" network 10.140.2.0 mask 255.255.255.0"]
        )
        without_wildcard = running.replace(" network 10.180.0.0 0.0.255.255\n", "", 1)
        self.assertEqual(
            cisco.missing_settings(sent, without_wildcard), [" network 10.180.0.0 0.0.255.255"]
        )

    def test_a_classful_bgp_network_mask_matches_the_line_shown_without_it(self):
        for address, mask in (
            ("10.0.0.0", "255.0.0.0"),
            ("172.16.0.0", "255.255.0.0"),
            ("198.51.100.0", "255.255.255.0"),
        ):
            with_mask = f"hostname R1\nrouter bgp 65010\n network {address} mask {mask}\nend\n"
            without_mask = f"hostname R1\nrouter bgp 65010\n network {address}\nend\n"
            with self.subTest(address=address, sent="with mask"):
                self.assertEqual(cisco.missing_settings(with_mask, without_mask), [])
            with self.subTest(address=address, sent="without mask"):
                self.assertEqual(cisco.missing_settings(without_mask, with_mask), [])

    def test_a_bgp_network_with_a_different_mask_is_still_reported(self):
        sent = "hostname R1\nrouter bgp 65010\n network 10.0.0.0 mask 255.255.0.0\nend\n"
        shown = "hostname R1\nrouter bgp 65010\n network 10.0.0.0\nend\n"
        self.assertEqual(
            cisco.missing_settings(sent, shown), [" network 10.0.0.0 mask 255.255.0.0"]
        )

    def test_a_classful_eigrp_wildcard_matches_the_line_shown_without_it(self):
        for address, wildcard in (
            ("10.0.0.0", "0.255.255.255"),
            ("172.16.0.0", "0.0.255.255"),
            ("192.168.1.0", "0.0.0.255"),
        ):
            with_wildcard = f"hostname R1\nrouter eigrp 100\n network {address} {wildcard}\nend\n"
            without_wildcard = f"hostname R1\nrouter eigrp 100\n network {address}\nend\n"
            with self.subTest(address=address, sent="with wildcard"):
                self.assertEqual(cisco.missing_settings(with_wildcard, without_wildcard), [])
            with self.subTest(address=address, sent="without wildcard"):
                self.assertEqual(cisco.missing_settings(without_wildcard, with_wildcard), [])

    def test_an_eigrp_network_with_a_different_wildcard_is_still_reported(self):
        sent = "hostname R1\nrouter eigrp 100\n network 10.0.0.0 0.0.255.255\nend\n"
        shown = "hostname R1\nrouter eigrp 100\n network 10.0.0.0\nend\n"
        self.assertEqual(
            cisco.missing_settings(sent, shown), [" network 10.0.0.0 0.0.255.255"]
        )

    def test_a_log_line_after_end_and_the_prompt_keeps_the_configuration_readable(self):
        pki = (
            "*Dec 31 14:15:22.317: %PKI-2-NON_AUTHORITATIVE_CLOCK: PKI functions can not be initialized "
            "until an authoritative time source, like NTP, can be obtained."
        )
        shown = f"Building configuration...\r\n\r\nhostname CORE1\r\nend\r\nCORE1#\r\n{pki}\r\nCORE1#"
        with self.console("CORE1", lambda: shown) as console:
            running = asyncio.run(cisco.read_ios_running_config(HOST, console.node["console"], "CORE1"))
        self.assertIn("hostname CORE1", running)
        self.assertNotIn("%PKI-2-NON_AUTHORITATIVE_CLOCK", running)
        self.assertEqual(cisco.missing_settings("hostname CORE1\nend\n", running), [])

    def test_a_log_line_in_the_middle_of_the_running_config_hides_no_setting(self):
        sent = "hostname R1\nint gi0/0\n description uplink\n ip address 10.0.0.1 255.255.255.0\nend\n"
        shown = (
            "hostname R1\r\ninterface GigabitEthernet0/0\r\n"
            "*Dec 31 14:15:22.317: %LINK-3-UPDOWN: Interface GigabitEthernet0/1, changed state to up\r\n"
            " description uplink\r\n ip address 10.0.0.1 255.255.255.0\r\n!\r\nend\r\n"
        )
        self.assertEqual(cisco.missing_settings(sent, shown), [])

    def test_a_cut_off_configuration_is_still_rejected(self):
        cut_off = (
            "Building configuration...\r\n\r\nhostname R1\r\ninterface GigabitEthernet0/0\r\n"
            " description half of a line"
        )
        with self.console("R1", lambda: f"{cut_off}\r\nR1#") as console:
            with self.assertRaisesRegex(TelnetPushError, "incomplete"):
                asyncio.run(cisco.read_ios_running_config(HOST, console.node["console"], "R1"))

    def test_static_route_is_compared(self):
        sent = (
            "hostname R1\n!\ninterface GigabitEthernet0/0\n description uplink\n"
            " ip address 10.0.0.1 255.255.255.0\n!\n"
            "ip route 10.20.0.0 255.255.255.0 192.168.12.2\nend\n"
        )
        running = (
            "hostname R1\n!\ninterface GigabitEthernet0/0\n description uplink\n"
            " ip address 10.0.0.1 255.255.255.0\n!\n"
            "ip route 10.20.0.0 255.255.255.0 192.168.12.2\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, running), [])
        without_route = (
            "hostname R1\n!\ninterface GigabitEthernet0/0\n description uplink\n"
            " ip address 10.0.0.1 255.255.255.0\n!\nend\n"
        )
        self.assertEqual(
            cisco.missing_settings(sent, without_route), ["ip route 10.20.0.0 255.255.255.0 192.168.12.2"]
        )

    def test_named_acl_header_is_compared(self):
        sent = (
            "hostname R1\n!\nip access-list extended WEB_FILTER\n"
            " permit tcp any host 198.51.100.10 eq 443\n deny ip any any\n"
            "!\nip access-list standard MGMT\n permit 10.0.0.0 0.0.0.255\nend\n"
        )
        running = (
            "hostname R1\n!\nip access-list extended WEB_FILTER\n"
            " permit tcp any host 198.51.100.10 eq 443\n deny ip any any\n"
            "!\nip access-list standard MGMT\n permit 10.0.0.0 0.0.0.255\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, running), [])
        without_acl = "hostname R1\n!\nend\n"
        self.assertEqual(
            cisco.missing_settings(sent, without_acl),
            ["ip access-list extended WEB_FILTER", "ip access-list standard MGMT"],
        )

    def test_named_acl_entries_are_not_compared(self):
        # Trial 2 false alarm: IOS renders named-ACL entries with sequence numbers and port
        # names (docs/recordings/ccna_sec_extended_acl_wrong_direction_easy.txt), so entry
        # lines are not compared; a missed entry is preferred to a false alarm.
        sent = (
            "hostname EDGE\n!\nip access-list standard NAT_INSIDE\n"
            " permit 192.168.50.0 0.0.0.255\n"
            "!\nip access-list extended USER_FILTER\n"
            " deny tcp any any eq 23\n permit ip any any\nend\n"
        )
        ios_rendered = (
            "hostname EDGE\n!\nip access-list standard NAT_INSIDE\n"
            " 10 permit 192.168.50.0 0.0.0.255\n"
            "!\nip access-list extended USER_FILTER\n"
            " 10 deny tcp any any eq telnet\n 20 permit ip any any\n!\nend\n"
        )
        agreeing = (
            "hostname EDGE\n!\nip access-list standard NAT_INSIDE\n"
            " permit 192.168.50.0 0.0.0.255\n"
            "!\nip access-list extended USER_FILTER\n"
            " deny tcp any any eq 23\n permit ip any any\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, agreeing), [])
        self.assertEqual(cisco.missing_settings(sent, ios_rendered), [])
        headers_kept = (
            "hostname EDGE\n!\nip access-list standard NAT_INSIDE\n!\n"
            "ip access-list extended USER_FILTER\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, headers_kept), [])

    def test_trunk_allowed_vlan_is_compared(self):
        sent = (
            "hostname SW1\n!\ninterface GigabitEthernet0/1\n switchport mode trunk\n"
            " switchport trunk allowed vlan 10,20,30\nend\n"
        )
        running = (
            "hostname SW1\n!\ninterface GigabitEthernet0/1\n switchport mode trunk\n"
            " switchport trunk allowed vlan 10,20,30\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, running), [])
        reordered = running.replace(
            "switchport trunk allowed vlan 10,20,30", "switchport trunk allowed vlan 30,20,10"
        )
        self.assertEqual(cisco.missing_settings(sent, reordered), [])
        shortened = running.replace(
            "switchport trunk allowed vlan 10,20,30", "switchport trunk allowed vlan 10,20"
        )
        self.assertEqual(
            cisco.missing_settings(sent, shortened), [" switchport trunk allowed vlan 10,20,30"]
        )

    def test_trunk_native_vlan_is_compared(self):
        sent = (
            "hostname SW1\n!\ninterface GigabitEthernet0/1\n switchport mode trunk\n"
            " switchport trunk native vlan 99\nend\n"
        )
        running = (
            "hostname SW1\n!\ninterface GigabitEthernet0/1\n switchport mode trunk\n"
            " switchport trunk native vlan 99\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, running), [])
        changed = running.replace("switchport trunk native vlan 99", "switchport trunk native vlan 10")
        self.assertEqual(
            cisco.missing_settings(sent, changed), [" switchport trunk native vlan 99"]
        )
        default_native = (
            "hostname SW1\n!\ninterface GigabitEthernet0/1\n switchport mode trunk\n"
            " switchport trunk native vlan 1\nend\n"
        )
        running_default = (
            "hostname SW1\n!\ninterface GigabitEthernet0/1\n switchport mode trunk\nend\n"
        )
        self.assertEqual(cisco.missing_settings(default_native, running_default), [])

    def test_channel_group_is_compared(self):
        sent = "hostname SW1\n!\ninterface GigabitEthernet0/1\n channel-group 1 mode active\nend\n"
        running = (
            "hostname SW1\n!\ninterface GigabitEthernet0/1\n channel-group 1 mode active\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, running), [])
        wrong_mode = running.replace("channel-group 1 mode active", "channel-group 1 mode on")
        self.assertEqual(
            cisco.missing_settings(sent, wrong_mode), [" channel-group 1 mode active"]
        )

    def test_ip_helper_address_is_compared(self):
        sent = (
            "hostname R1\n!\ninterface GigabitEthernet0/0\n description user lan\n"
            " ip address 10.130.10.1 255.255.255.0\n ip helper-address 10.130.99.50\nend\n"
        )
        running = (
            "hostname R1\n!\ninterface GigabitEthernet0/0\n description user lan\n"
            " ip address 10.130.10.1 255.255.255.0\n ip helper-address 10.130.99.50\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, running), [])
        without_helper = running.replace(" ip helper-address 10.130.99.50\n", "", 1)
        self.assertEqual(
            cisco.missing_settings(sent, without_helper), [" ip helper-address 10.130.99.50"]
        )

    def test_standby_is_compared(self):
        sent = (
            "hostname DIST1\n!\ninterface Vlan10\n ip address 10.10.10.2 255.255.255.0\n"
            " standby 10 ip 10.10.10.1\n standby 10 priority 110\n standby 10 preempt\nend\n"
        )
        running = (
            "hostname DIST1\n!\ninterface Vlan10\n ip address 10.10.10.2 255.255.255.0\n"
            " standby 10 ip 10.10.10.1\n standby 10 priority 110\n standby 10 preempt\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, running), [])
        without_priority = running.replace(" standby 10 priority 110\n", "", 1)
        self.assertEqual(cisco.missing_settings(sent, without_priority), [" standby 10 priority 110"])
        without_preempt = running.replace(" standby 10 preempt\n", "", 1)
        self.assertEqual(cisco.missing_settings(sent, without_preempt), [" standby 10 preempt"])

    def test_standby_default_priority_is_not_compared(self):
        # Trial 2 false alarm: priority 100 is the HSRP default and IOS leaves it out of
        # running-config, so a sent `standby <n> priority 100` must not be reported missing.
        sent = (
            "hostname DIST2\n!\ninterface Vlan10\n ip address 10.130.10.2 255.255.255.0\n"
            " standby 10 ip 10.130.10.1\n standby 10 priority 100\n standby 10 preempt\nend\n"
        )
        agreeing = (
            "hostname DIST2\n!\ninterface Vlan10\n ip address 10.130.10.2 255.255.255.0\n"
            " standby 10 ip 10.130.10.1\n standby 10 priority 100\n standby 10 preempt\n!\nend\n"
        )
        ios_rendered = (
            "hostname DIST2\n!\ninterface Vlan10\n ip address 10.130.10.2 255.255.255.0\n"
            " standby 10 ip 10.130.10.1\n standby 10 preempt\n!\nend\n"
        )
        self.assertEqual(cisco.missing_settings(sent, agreeing), [])
        self.assertEqual(cisco.missing_settings(sent, ios_rendered), [])

    def test_readbacks_overlap(self):
        both_reading = threading.Barrier(2)

        def response(name):
            try:
                both_reading.wait(timeout=3)
            except threading.BrokenBarrierError:
                return f"\r\n{name}#"
            return self.running(name)

        with ExitStack() as stack:
            consoles = {
                name: stack.enter_context(self.console(name, lambda name=name: response(name)))
                for name in ("R1", "R2")
            }
            self.assertEqual(self.push({name: f"hostname {name}\n" for name in consoles}, consoles), [])
        self.assertFalse(both_reading.broken)
        for name, console in consoles.items():
            self.assertEqual(console.typed.count("show running-config"), 1, name)

    def test_asa_linux_and_opted_out_ios_are_not_read(self):
        with ExitStack() as stack:
            node_defs = {
                "ASA": {"device_os": "asa"}, "PC": {"device_os": "linux"},
                "R1": {"device_os": "ios", "push_config": False},
            }
            consoles = {
                name: stack.enter_context(self.console(name, lambda: "")) for name in node_defs
            }
            self.assertEqual(self.push({name: f"hostname {name}\n" for name in consoles}, consoles, node_defs), [])
        for console in consoles.values():
            self.assertNotIn("show running-config", console.typed)


def nexus(password=""):
    """A Nexus switch: a new one without a password, or one that was set up before."""
    state = {"at": "question" if not password else "login", "name": "switch"}

    def answer(line):
        at = state["at"]
        if at == "question":
            if line == "skip":
                state["at"] = "login"
                return "\r\nswitch login: "
            return "\r\nAbort Power On Auto Provisioning (yes/skip/no)[no]: "
        if at == "login":
            if line:
                state["at"] = "password"
                return "Password: "
            return f"\r\n{state['name']} login: "
        if at == "password":
            state["at"] = "prompt" if line == password else "login"
            return f"\r\n{state['name']}# " if line == password else f"\r\nLogin incorrect\r\n{state['name']} login: "
        if line.startswith("hostname "):
            state["name"] = line.split()[1]
        refused = "% Invalid command at '^' marker.\r\n" if line.startswith("no such") else ""
        return f"{line}\r\n{refused}{state['name']}# "

    return answer


class NexusTests(unittest.TestCase):
    def push(self, console, config):
        topology = {"nodes": {"NX1": {"device_os": "nxos", "push_config": True}}}
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            return push_cisco_configs("lab", topology, {"NX1": console.node}, {"NX1": config}, Path(folder), 5, "")

    def test_a_new_switch_is_taken_through_its_first_boot(self):
        config = "hostname NX1\nfeature vpc\nno such command\ncopy running-config startup-config\n"
        with ScriptedConsole("", nexus()) as console:
            problems = self.push(console, config)
            typed = [line for line in console.typed if line]
        self.assertNotIn("show running-config", typed)
        self.assertEqual(typed[:2], ["skip", "admin"])
        self.assertEqual(typed.count("skip"), 1)
        self.assertNotIn("write memory", typed)
        # Saved once, after leaving configuration mode.
        self.assertEqual(typed.count("copy running-config startup-config"), 1)
        self.assertLess(typed.index("end"), typed.index("copy running-config startup-config"))
        self.assertEqual(problems, ["NX1 rejected `no such command`: % Invalid command at '^' marker."])

    def test_a_switch_that_was_set_up_before_takes_the_lab_password(self):
        with ScriptedConsole("", nexus(password="admin")) as console:
            problems = self.push(console, "hostname NX1\n")
        self.assertEqual(problems, [])

    def test_a_switch_that_never_logs_in_is_a_problem(self):
        with (
            mock.patch.object(cisco, "NXOS_SECONDS_TO_LOG_IN", 3),
            mock.patch.object(cisco, "prepare_nxos_console") as prepare,
        ):
            prepare.side_effect = TelnetPushError("NX1: console did not get through first boot and log in")
            with ScriptedConsole("", lambda line: "") as console:
                problems = self.push(console, "hostname NX1\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("did not get through first boot", problems[0])


if __name__ == "__main__":
    unittest.main()
