import unittest

from suyziss_tg.commands import execute


class FakeTelegram:
    def __init__(self):
        self.calls = []

    async def send(self, *args):
        self.calls.append(("send", args))
        return type("Message", (), {"id": 41})()

    async def history(self, *args):
        self.calls.append(("history", args))
        return []

    async def dialogs(self, *args):
        self.calls.append(("dialogs", args))
        return []

    async def mark_read(self, *args):
        self.calls.append(("mark_read", args))


class CommandParsingTests(unittest.IsolatedAsyncioTestCase):
    async def test_string_command_preserves_quoted_message(self):
        tg = FakeTelegram()
        keep_running = await execute(tg, 'send @sample "hello from termux"')
        self.assertTrue(keep_running)
        self.assertEqual(
            tg.calls,
            [("send", ("@sample", "hello from termux"))],
        )

    async def test_cli_token_list_preserves_file_paths_and_text(self):
        tg = FakeTelegram()
        await execute(tg, ["send", "@sample", "hello", "world"])
        self.assertEqual(
            tg.calls,
            [("send", ("@sample", "hello world"))],
        )

    async def test_reply_command_parses_message_id(self):
        tg = FakeTelegram()
        await execute(tg, ["reply", "@sample", "12", "reply", "text"])
        self.assertEqual(
            tg.calls,
            [("send", ("@sample", "reply text", 12))],
        )

    async def test_exit_stops_interactive_loop(self):
        self.assertFalse(await execute(FakeTelegram(), "exit"))

    async def test_empty_command_is_noop(self):
        self.assertTrue(await execute(FakeTelegram(), "   "))


if __name__ == "__main__":
    unittest.main()
