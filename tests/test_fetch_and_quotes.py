import http.server
import threading
from functools import partial

from meeting_agent import fetch
from meeting_agent.quotes import check_quotes, quote_in

LOG_HTML = """<html><head><title>x</title><style>.a{}</style></head><body><pre>
<a name="l-1"></a><span class="ts">17:00:04</span> <span class="nk">&lt;gouthamr&gt;</span> #startmeeting tc<br>
<span class="ts">17:05:29</span> <span class="nk">&lt;gouthamr&gt;</span> still working on bumping the thread &amp; such<br>
</pre></body></html>"""

INDEX_HTML = """<html><body><a href="tc.2025-05-13-17.00.log.html">tc.2025-05-13-17.00.log.html</a>
<a href="tc.2025-05-06-17.00.log.html">tc.2025-05-06-17.00.log.html</a>
<a href="tc.2025-05-06-17.00.html">minutes</a><a href="../">up</a></body></html>"""


def test_html_to_text_keeps_lines():
    text, _ = fetch.html_to_text(LOG_HTML)
    assert "17:05:29 <gouthamr> still working on bumping the thread & such" in text
    assert ".a{}" not in text


def test_quotes():
    tx = "17:07:06 <gouthamr> ... i'll bump it up  this week"
    assert quote_in("I’ll bump it up this week", tx)
    assert not quote_in("I will bump it this week", tx)
    assert check_quotes([{"id": "A1", "quote": "nope"}, {"id": "A2", "quote": "bump it up"}], tx) == [{"id": "A1", "quote": "nope"}]


def test_list_links_and_load_over_http(tmp_path):
    (tmp_path / "index.html").write_text(INDEX_HTML)
    (tmp_path / "tc.2025-05-06-17.00.log.html").write_text(LOG_HTML * 3)
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    try:
        links = fetch.list_links(base + "index.html", r"\.log\.html$")
        assert [l["date"] for l in links] == ["2025-05-06", "2025-05-13"]
        text, origin = fetch.load_text(links[0]["url"])
        assert "still working on bumping" in text
        assert fetch.guess_date(text, origin) == "2025-05-06"
    finally:
        srv.shutdown()
