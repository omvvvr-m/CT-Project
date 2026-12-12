import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from commands import execute_command


def run_tests():
    for cmd in ["TIME", "HOSTNAME", "SERVER_INFO", "LIST_FILES", "time"]:
        ok, response = execute_command(cmd)
        print(f"[TEST {cmd}] -> ok={ok} | response={response}")
        assert ok is True

    for bad_cmd in ["RM -RF /", "DIR", "WHOAMI", ""]:
        ok, response = execute_command(bad_cmd)
        print(f"[TEST BAD '{bad_cmd}'] -> ok={ok} | response={response}")
        assert ok is False
        assert response.startswith("ERROR|")

    print("\nAll command tests passed!")


if __name__ == "__main__":
    run_tests()