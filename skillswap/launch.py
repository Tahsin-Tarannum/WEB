"""Local-only coursework server starter. Run from the project root."""
from pathlib import Path
import os
import secrets
import socket
import subprocess
import sys
import time
import webbrowser

ROOT = Path(__file__).resolve().parent.parent
CODE_FILE = ROOT / "Admin_Setup_Code.txt"


def setup_code():
    try:
        with CODE_FILE.open("x", encoding="utf-8") as handle:
            handle.write(secrets.token_urlsafe(32) + "\n")
    except FileExistsError:
        pass
    if len(CODE_FILE.read_text(encoding="utf-8").strip()) < 24:
        raise RuntimeError("Invalid Admin_Setup_Code.txt. Contact the project owner.")
    return CODE_FILE


def listening():
    try:
        with socket.create_connection(("127.0.0.1", 8000), timeout=0.3):
            return True
    except OSError:
        return False


def main():
    os.chdir(ROOT)
    if listening():
        print("Port 8000 is already in use. Close any old SkillSwap server first.")
        return 1
    setup_code()
    env = os.environ.copy()
    env.update({
        "SKILLSWAP_LOCAL_ADMIN_SETUP": "1",
        "DJANGO_DEBUG": "1",
        "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1,[::1]",
    })
    print("Preparing the local SkillSwap database...", flush=True)
    subprocess.run([sys.executable, "manage.py", "migrate", "--noinput"], cwd=ROOT, env=env, check=True)
    server = subprocess.Popen([sys.executable, "manage.py", "runserver", "127.0.0.1:8000", "--noreload"], cwd=ROOT, env=env)
    try:
        for _ in range(120):
            if server.poll() is not None:
                raise RuntimeError("The server could not start.")
            if listening():
                url = "http://127.0.0.1:8000/"
                print("Your website is ready:", url, flush=True)
                print("Keep this window open. Admin setup code: Admin_Setup_Code.txt (private file).", flush=True)
                try:
                    webbrowser.open(url)
                except Exception:
                    print("Open the address above in your browser.")
                break
            time.sleep(.25)
        else:
            raise RuntimeError("Server did not start within 30 seconds.")
        return server.wait()
    except KeyboardInterrupt:
        return 0
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print("SkillSwap error:", error)
        sys.exit(1)
