#!/usr/bin/env python3
"""Runs the program against a stand-in for Rumble: python3 rumble/test_program.py"""

import gzip
import http.server
import importlib.machinery
import importlib.util
import io
import json
import threading
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

HERE = Path(__file__).parent
loader = importlib.machinery.SourceFileLoader("program", str(HERE / "program"))
program = importlib.util.module_from_spec(importlib.util.spec_from_loader("program", loader))
loader.exec_module(program)


def video(number, status, **more):
    """A video as Rumble's pages describe it. Its status is 2 on air, 1 before and just after that, 0 for a recording."""
    return {
        "object_type": "video",
        "id": number,
        "permalink_id": f"v{number}",
        "title": f"Show {number}",
        "livestream_status": status,
        "live_streamed_on": "2026-12-28T17:00:05+00:00",
        "watching_now": 488,
        "is_age_restricted": False,
        "availability": None,
        "videos": [{"type": "hls", "url": f"https://rumble.com/live-hls-dvr/{number}/playlist.m3u8"}],
        **more,
    }


def page(*videos):
    items = json.dumps({"items": videos})
    grid = f'<rum-videos-grid>\n<script type="application/json">\n{items}\n</script>\n</rum-videos-grid>'
    return f"""<title>Anna &amp; Bob</title><div class="channel-header--thumb"><img
        class="channel-header--img"
        src="https://cdn.example/anna.png?a=1&amp;b=2"
        alt="Anna &amp; Bob"
    ></div><h1>Anna &amp; Bob</h1><section>{grid if videos else "No videos found"}</section>"""


class Rumble(http.server.BaseHTTPRequestHandler):
    """Answers with `pages`: a page, the address it moved to, or an error's number."""

    pages = {}
    asked = []

    def do_GET(self):
        self.asked.append(self.path)
        found = self.pages.get(self.path, 404)
        moved = isinstance(found, str) and found.startswith("/")
        self.send_response(301 if moved else found if isinstance(found, int) else 200)
        if moved:
            self.send_header("Location", found)
        body = str(found).encode()
        if "gzip" in self.headers["Accept-Encoding"]:
            self.send_header("Content-Encoding", "gzip")
            body = gzip.compress(body)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class Program(unittest.TestCase):
    """The program with the stand-in for Rumble."""

    def setUp(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Rumble)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        Rumble.asked = []
        for name, value in {"RUMBLE": f"http://127.0.0.1:{server.server_port}", "PAUSE": 0}.items():
            patch = mock.patch.object(program, name, value)
            patch.start()
            self.addCleanup(patch.stop)


class Serve(Program):
    def check(self, pages, *asked):
        """What the program says to a check: a line for each channel, and the problem in the last one."""
        Rumble.pages = pages
        with mock.patch("sys.stdout", io.StringIO()) as out:
            program.check_all({"id": 7, "check": [a if isinstance(a, dict) else {"channel": a} for a in asked]})
        lines = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual({line.pop("id") for line in lines}, {7})
        self.assertIs(lines[-1]["done"], True)
        return lines[:-1], lines[-1]["problem"]

    def one(self, *videos, **asked):
        (line,), _ = self.check({"/c/anna/livestreams": page(*videos)}, {"channel": "anna", **asked})
        return line

    def test_a_live_channel(self):
        pages = {"/c/anna/livestreams": "/c/Anna/livestreams", "/c/Anna/livestreams": page(video(3, 1), video(2, 2), video(1, 0))}
        lines, problem = self.check(pages, "anna")
        stream = {
            "id": "v2",
            "title": "Show 2",
            "viewers": 488,
            "started_at": 1798477205,
            "capture": "https://rumble.com/live-hls-dvr/2/playlist.m3u8",
            "chat": "2",
        }
        about = {"page": f"{program.RUMBLE}/c/anna", "name": "Anna & Bob", "picture": "https://cdn.example/anna.png?a=1&b=2"}
        self.assertEqual(lines, [{"channel": "anna", **about, "state": "live", "stream": stream}])
        self.assertIsNone(problem)

    def test_users_have_pages_of_their_own(self):
        pages = {"/c/anna/livestreams": page(), "/user/anna/livestreams": page(video(1, 2))}
        lines, _ = self.check(pages, "anna", "user.anna")
        self.assertEqual([(line["channel"], line["state"]) for line in lines], [("anna", "offline"), ("user.anna", "live")])
        self.assertEqual([line["page"].removeprefix(program.RUMBLE) for line in lines], ["/c/anna", "/user/anna"])

    def test_offline(self):
        self.assertEqual(self.one()["state"], "offline")
        # planned, just ended, saved, and a video that never was a stream
        self.assertEqual(self.one(video(4, 1), video(3, 1), video(2, 0), video(1, None))["state"], "offline")

    def test_a_start_rumble_does_not_tell_yet(self):
        self.assertIsNone(self.one(video(1, 2, live_streamed_on=None))["stream"]["started_at"])

    def test_streams_that_are_not_for_everyone(self):
        for reason, more in {"premium": {"availability": "premium"}, "age": {"is_age_restricted": True}}.items():
            line = self.one(video(1, 2, **more))
            self.assertEqual((line["state"], line["reason"], "stream" in line), ("held", reason, False))
            self.assertIn(reason, json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))["held"])

    def test_several_streams_at_once(self):
        premium = video(3, 2, availability="premium")
        for order in ([premium, video(1, 2), video(2, 2)], [video(2, 2), video(1, 2), premium]):
            self.assertEqual(self.one(*order)["stream"]["id"], "v2", "the newest that can be recorded")
            self.assertEqual(self.one(*order, recording={"stream": "v1", "since": 1})["stream"]["id"], "v1", "the one being recorded")
            self.assertEqual(self.one(*order, recording={"stream": "v3", "since": 1})["state"], "held", "even while it is held")
            self.assertEqual(self.one(*order, recording={"stream": "v0", "since": 1})["stream"]["id"], "v2", "that one is over")

    def test_no_channel(self):
        lines, problem = self.check({"/c/gone/livestreams": 410}, "never", "gone")
        self.assertEqual([line["state"] for line in lines], ["missing", "missing"])
        self.assertFalse(any("page" in line for line in lines))
        self.assertIsNone(problem)

    def test_a_page_it_cannot_read_is_never_offline(self):
        for broken in ("<title>Rumble</title>We are redecorating", page(video(1, 2, videos=[])), 500):
            lines, problem = self.check({"/c/anna/livestreams": broken, "/c/bob/livestreams": page()}, "anna", "bob")
            self.assertEqual([line["state"] for line in lines], ["unknown", "offline"])
            self.assertTrue(lines[0]["error"])
            self.assertNotIn("reached", lines[0])
            self.assertIsNone(problem, "the other channel is fine")
            lines, problem = self.check({"/c/anna/livestreams": broken}, "anna")
            self.assertEqual(problem, lines[0]["error"])

    def test_it_stops_asking_when_it_is_refused(self):
        for code in (403, 429):
            Rumble.asked = []
            lines, problem = self.check({"/c/bob/livestreams": code, "/c/anna/livestreams": page()}, "bob", "anna", "mia")
            self.assertEqual([line["state"] for line in lines], ["unknown"] * 3)
            self.assertEqual(Rumble.asked, ["/c/bob/livestreams"])
            self.assertIn("refuses", problem)

    def test_a_videos_link_means_the_channel_it_is_from(self):
        link = "https://rumble.com/v7kpbca-A-show...12pm.html?pri=x"
        asked = f"/api/Media/oembed.json?{urllib.parse.urlencode({'url': f'{program.RUMBLE}/v7kpbca-a-show...12pm.html'})}"
        for author, channel in {"https://rumble.com/c/RTNews": "rtnews", "https://rumble.com/user/PSBNews": "user.psbnews"}.items():
            Rumble.pages = {asked: json.dumps({"author_url": author})}
            self.assertEqual(program.resolve(link), channel)
        Rumble.pages = {}
        self.assertIsNone(program.resolve(link), "there is no such video")
        # Rumble doesn't answer, so neither does the program: "no channel" would be wrong
        Rumble.pages = {asked: 403}
        with mock.patch("sys.stdout", io.StringIO()) as out, mock.patch("sys.stderr", io.StringIO()) as log:
            program.answer_resolve({"id": 9, "resolve": link})
        self.assertEqual(out.getvalue(), "")
        self.assertIn("403", log.getvalue())

    def test_no_connection(self):
        with mock.patch.object(program, "RUMBLE", "http://127.0.0.1:1"):
            lines, _ = self.check({}, "anna")
        self.assertEqual((lines[0]["state"], lines[0]["reached"]), ("unknown", False))


class Chat(Program):
    def written(self, *lines):
        """The messages the program finds in what the chat's server sends."""
        emotes = [{"emotes": [{"name": "r+usa", "file": "https://cdn.example/usa.png"}]}, {"emotes": []}]
        about = {"user": {"chat": {"endpoint": f"{program.RUMBLE}/chat/api"}}, "data": {"items": emotes}}
        Rumble.pages = {"/service.php?name=emote.list&chat_id=7&api=7": json.dumps(about)}
        Rumble.pages["/chat/api/chat/7/stream"] = "".join(f"{line}\n\n" for line in lines)
        return list(program.written("7"))

    def part(self, kind="messages", **data):
        return f"data:{json.dumps({'type': kind, 'data': data})}"

    def message(self, text, user="1", **more):
        return {"id": "9", "time": "2026-12-28T17:00:05+00:00", "user_id": user, "text": text, "type": "regular", **more}

    def test_messages_with_who_wrote_them(self):
        mia = {"id": "1", "username": "Mia", "color": "#e58a1f", "badges": ["whale-blue", "moderator", "recurring_subscription"]}
        found = self.written(
            ":",
            self.part("init", messages=[self.message("first :r+usa: :r+other:")], users=[mia], channels=[]),
            ": -1",
            # known from before, and as the channel they write as
            self.part(messages=[self.message("second")], users=[]),
            self.part(messages=[self.message("third", channel_id=5)], users=[], channels=[{"id": "5", "username": "Mia's show"}]),
            self.part(messages=[self.message("paid", rant={"price_cents": 250, "duration": 120})]),
        )
        first = {
            "sent_at": 1798477205,
            "user": "Mia",
            "text": "first :r+usa: :r+other:",
            "color": "#e58a1f",
            "badges": ["moderator", "subscriber"],
            "emoji": {":r+usa:": "https://cdn.example/usa.png"},
            "amount": None,
        }
        self.assertEqual(found[0], first)
        rest = [("Mia", "second", None), ("Mia's show", "third", None), ("Mia", "paid", "$2.50")]
        self.assertEqual([(line["user"], line["text"], line["amount"]) for line in found[1:]], rest)

    def test_what_is_no_message_is_left_out(self):
        others = [self.part("delete_messages", message_ids=["9"]), self.part("pin_message", message=self.message("x")), "data:{}"]
        self.assertEqual(self.written(*others), [])
        self.assertEqual([line["user"] for line in self.written(self.part(messages=[self.message("who?")]))], [None])

    def test_a_chat_that_stays_quiet_ends(self):
        late = self.part(messages=[self.message("late")])
        self.assertEqual(len(self.written(": -1", late)), 1)
        with mock.patch.object(program, "QUIET", -1):
            self.assertEqual(self.written(": -1", late), [])

    def test_badges_are_ones_tapedeck_knows(self):
        self.assertLessEqual(set(program.BADGES.values()), {"broadcaster", "moderator", "vip", "subscriber", "member", "founder", "verified"})


class Resolve(unittest.TestCase):
    def test_links_and_keys(self):
        for text, channel in {
            "https://rumble.com/c/RTNews": "rtnews",
            "https://www.rumble.com/c/RTNews/livestreams?e9s=src_v1": "rtnews",
            "rumble.com/RTNews/": "rtnews",
            " rumble:RTNews ": "rtnews",
            "https://rumble.com/user/PSBNews": "user.psbnews",
            "rumble:user/PSBNews": "user.psbnews",
            "rumble:user.PSBNews": "user.psbnews",
            "https://rumble.com/c/c-669235": "c-669235",
            "https://rumble.com/category/news": None,
            "https://rumble.com/c/Jos%C3%A9": None,
            "https://rumble.com/": None,
            "rumble.com": None,
            "rumble:": None,
        }.items():
            self.assertEqual(program.resolve(text), channel, text)


class Quality(unittest.TestCase):
    def test_the_next_lower_one(self):
        self.assertEqual(program.quality("best"), ["best"])
        self.assertEqual(program.quality("worst"), ["worst"])
        self.assertEqual(program.quality("720p"), ["best,worst-unfiltered", "--stream-sorting-excludes", ">720p60"])


if __name__ == "__main__":
    unittest.main()
