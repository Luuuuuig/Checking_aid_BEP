"""The start of the review page on a PC that is busy: the page may give its first answer late."""
import json
import socket
import subprocess
import sys

from aid.tests.conftest import REPO_ROOT

# a small page of its own, launched as the review command launches its page, in an interpreter of its own: the server's thread ends with it
LAUNCHED = """
import json, os, sys, urllib.request
os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
from aid.review.__main__ import launch_options, own_hosts_without_proxy
own_hosts_without_proxy()
from aid.review.page import import_gradio
gr = import_gradio()
from gradio import networking
asked = []
networking.url_ok = lambda url: bool(asked.append(url))       # the library's own look at its page, which gave up after 3 seconds
with gr.Blocks() as page:
    gr.HTML("<p>made-up page</p>")
port = int(sys.argv[1])
page.launch(**launch_options(page, share=False), server_port=port, prevent_thread_lock=True, quiet=True)
with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/", timeout=60) as answer:
    print(json.dumps({"asked": len(asked), "status": answer.status, "made_up_page": b"made-up page" in answer.read()}), flush=True)
os._exit(0)
"""


def free_port() -> int:
    with socket.socket() as one:
        one.bind(("127.0.0.1", 0))
        return one.getsockname()[1]


def test_a_page_whose_first_answer_is_late_still_starts():
    """The page library asks its own page for an answer right after the start and gives it 3 seconds (networking.url_ok, False then). On a
    busy PC, at log-in or while a virus scanner reads the files, that is too short: the library ended the page and wrote that localhost is
    not accessible. The page now goes on and answers when it can; the launcher looks at the page itself and waits longer."""
    done = subprocess.run([sys.executable, "-B", "-c", LAUNCHED, str(free_port())], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    assert json.loads(done.stdout.strip().splitlines()[-1]) == {"asked": 0, "status": 200, "made_up_page": True}
