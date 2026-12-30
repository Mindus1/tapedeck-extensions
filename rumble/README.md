# Rumble for Tapedeck

Records the public live streams of [Rumble](https://rumble.com) channels, chat included, with [Tapedeck](https://github.com/Mindus1/tapedeck). It needs no account and has no settings.

**Install:** open *Settings › Extensions* in Tapedeck and install **Rumble**. Then press <kbd>Ctrl</kbd>+<kbd>K</kbd>, paste a channel's link, such as `https://rumble.com/c/…` or `https://rumble.com/user/…`, and record it.

## Good to know

- **Premium and age-restricted streams** aren't recorded. If a stream becomes Premium-only while it runs, the recording waits and goes on in the same file if the stream opens up again.
- **Several streams at once:** Tapedeck records one per channel. It stays with the one it is recording, and otherwise takes the newest.
- **A video's link** works too, from version 1.2.0: it adds the channel the video is from, which then records whatever that channel has live.
- **The chat** is saved from version 1.3.0 on, with emotes, badges and paid messages ("rants"). A Rumble channel can then also be the simulcast twin of a channel on Twitch, YouTube or Kick, whose recording saves both chats.
- **The chat**, **the link to a channel's page** (from version 1.1.0) and **the icon** (from 1.2.0) need Tapedeck 0.3.0 or newer.
- **Rumble's terms** forbid automated software without Rumble's written permission. Whether you use this extension is up to you. What you record belongs to its makers.

## How it works

The extension is one Python file without dependencies, [`program`](program), and a [`manifest.json`](manifest.json). It is meant to be read: [Write an extension](https://github.com/Mindus1/tapedeck/blob/main/docs/extensions.md) explains the messages, and this is what they look like for a real service.

**Checking.** Once per check it opens each channel's "Live" tab, one after the other with a second in between, and reads the JSON that Rumble puts into the page. If Rumble refuses, it stops asking until the next check. If a page can't be read, the channel is `unknown`, never `offline`, so a change on Rumble's side ends no recording.

**A pasted video link.** A video's link doesn't say whose video it is, so the extension asks Rumble's oEmbed address, `rumble.com/api/Media/oembed.json`, which tells other sites how to show a video. It does so only when someone pastes such a link, never as part of a check. It is the only address used that Rumble's `robots.txt` excludes for crawlers.

**The chat.** While a stream is recorded whose chat is saved, one connection stays open to the server that Rumble's own chat uses, and it is only read. Before that, one request asks where that server is and what the emotes look like. If nobody has written for ten minutes, the extension starts over, as the channel may have a new stream by then.

**Recording.** Streamlink, which comes with Tapedeck, downloads the stream in the quality you chose, or the next lower one.

## Working on it

```bash
python3 rumble/test_program.py     # against a stand-in for Rumble

(echo '{"id": 1, "check": [{"channel": "rtnews"}]}'; sleep 5) | python3 rumble/program serve

# with the "chat" of the stream that the line above shows
(echo '{"channel": "rtnews", "chat": "186945454"}'; sleep 30) | python3 rumble/program chat
```

**A new version:** once it is merged, tag it (`rumble-1.4.0`) and add it to [`catalog.json`](../catalog.json) with the program's address at that tag (`…/refs/tags/rumble-1.4.0/rumble/program`) and its SHA-256. After that merge, [Sign](../.github/workflows/sign.yml) waits under *Actions* for a maintainer's approval. Look at what it lists, approve it, and open the pull request that its summary links to. Once that is merged, too, Tapedeck offers the version.

If something doesn't work, [open an issue](https://github.com/Mindus1/tapedeck-extensions/issues). The `error` of a channel that can't be checked is in Tapedeck's log at the level *debug*.
