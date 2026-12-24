"""Sends submissions through the PHP validator, with a fake API as the source."""

import json
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VALIDATOR_URL = "http://codeup-php"
submissions = {}


class FakeApi(BaseHTTPRequestHandler):
    def do_GET(self):
        kind, run_id = self.path.strip("/").split("/")
        code, test_cases = submissions[int(run_id)]
        if kind == "code":
            body = code.encode()
        else:
            body = json.dumps(
                {
                    "fileUrl": f"http://tests:8000/code/{run_id}",
                    "challenge": {
                        "testCases": [
                            {"input": input_, "expectedOutput": expected}
                            for input_, expected in test_cases
                        ]
                    },
                }
            ).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def validate(code, *test_cases):
    run_id = len(submissions) + 1
    submissions[run_id] = (code, test_cases)
    url = f"{VALIDATOR_URL}/?runId={run_id}"
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def setUpModule():
    server = ThreadingHTTPServer(("", 8000), FakeApi)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for _ in range(60):
        try:
            if validate("print('ready')", ("", "ready"))["approved"]:
                return
        except (urllib.error.URLError, ConnectionError):
            pass
        time.sleep(0.5)
    raise RuntimeError("The validator did not start")


class ValidatorTest(unittest.TestCase):
    def assert_refused(self, result, message):
        self.assertFalse(result["approved"])
        self.assertIn(message, result["error"])

    def test_approves_the_right_answer(self):
        result = validate("print(int(input()) * 2)", ("2", "4"), ("5", "10"))
        self.assertTrue(result["approved"])
        self.assertEqual(result["testCasesResults"], ["4", "10"])
        self.assertIsNone(result["error"])

    def test_refuses_the_wrong_answer(self):
        self.assertFalse(validate("print(1)", ("", "2"))["approved"])

    def test_reports_python_errors(self):
        self.assert_refused(validate("print(1 / 0)", ("", "1")), "ZeroDivisionError")

    def test_time_limit(self):
        # The expected output is already printed when the time runs out.
        code = "print('ok', flush=True)\nwhile True: pass"
        self.assert_refused(validate(code, ("", "ok")), "Tempo limite excedido.")

    def test_cpu_time_limit(self):
        # Two threads use up the CPU time before the clock reaches the limit.
        code = """
import hashlib, threading
def work():
    while True: hashlib.pbkdf2_hmac('sha256', b'a', b'b', 200000)
for _ in range(2): threading.Thread(target=work).start()
"""
        self.assert_refused(validate(code, ("", "ok")), "Tempo limite excedido.")

    def test_memory_limit(self):
        code = "data = 'x' * (1024 ** 3)\nprint('ok')"
        self.assert_refused(validate(code, ("", "ok")), "Limite de memória excedido.")

    def test_output_limit(self):
        code = "while True: print('x' * 1000)"
        self.assert_refused(validate(code, ("", "x")), "Limite de saída excedido.")

    def test_no_network(self):
        code = "import socket\nsocket.create_connection(('codeup-php', 80), 2)"
        self.assertFalse(validate(code, ("", "ok"))["approved"])
        code = "import socket\nprint([name for _, name in socket.if_nameindex()])"
        self.assertTrue(validate(code, ("", "['lo']"))["approved"])

    def test_nothing_is_left_for_the_next_submission(self):
        # Only the folder of the current execution exists.
        code = "import os\nprint(len(os.listdir('..')))"
        self.assertTrue(validate(code, ("", "1"), ("", "1"))["approved"])
        code = "open('left.txt', 'w')\nprint('ok')"
        self.assert_refused(validate(code, ("", "ok")), "PermissionError")

    def test_submissions_at_the_same_time_do_not_mix(self):
        def one(number):
            code = f"import time\ntime.sleep(0.3)\nprint({number}, input())"
            return validate(code, (f"in{number}", f"{number} in{number}"))

        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(one, range(16)))
        self.assertTrue(all(result["approved"] for result in results), results)


if __name__ == "__main__":
    unittest.main()
